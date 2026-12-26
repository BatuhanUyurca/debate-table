"""`debate ui`: yalnızca bu bilgisayardan erişilen moderatör arayüzü.

Güvenlik: yalnızca 127.0.0.1'e bağlanır. Host başlığı kontrolü DNS rebinding'i engeller.
POST yalnızca application/json kabul eder; CORS başlığı gönderilmediği için başka sitelerin
tarayıcı üzerinden istek atması engellenir.
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from typing import Any
from urllib.parse import urlsplit

from . import db

STATIK = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
}
CSP = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; frame-ancestors 'none'"


def _etag_eslesir(baslik: str | None, etag: str) -> bool:
    if not baslik:
        return False
    for parca in baslik.split(","):
        aday = parca.strip()
        if aday == "*":
            return True
        if aday.startswith("W/"):
            aday = aday[2:].strip()
        if aday == etag:
            return True
    return False


def _metin_listesi_dogrula(deger: Any, alan: str) -> list[str] | None:
    if deger is None:
        return None
    if not isinstance(deger, list) or not all(isinstance(x, str) for x in deger):
        raise ValueError(f"'{alan}' must be a list of strings.")
    return deger


class Isleyici(BaseHTTPRequestHandler):
    server: Sunucu
    timeout = 10  # yavaş veya kopuk istemci iş parçacığını sonsuza dek kilitlemesin

    def log_message(self, format: str, *args: Any) -> None:  # konsolu kirletme
        pass

    def _host_ok(self) -> bool:
        port = self.server.server_port
        return self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}")

    def _gonder(self, kod: int, govde: bytes, tur: str, *, etag: str | None = None) -> None:
        self.send_response(kod)
        self.send_header("Content-Type", tur)
        self.send_header("Content-Length", str(len(govde)))
        if etag is not None:
            self.send_header("ETag", etag)
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(govde)

    def _degismedi(self, etag: str) -> None:
        self.send_response(304)
        self.send_header("ETag", etag)
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def _json(self, kod: int, veri: Any) -> None:
        self._gonder(kod, json.dumps(veri, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def _json_etag(self, veri: Any) -> None:
        govde = json.dumps(veri, ensure_ascii=False).encode()
        etag = f'"{hashlib.sha256(govde).hexdigest()}"'
        baslik = ", ".join(self.headers.get_all("If-None-Match") or ())
        if _etag_eslesir(baslik, etag):
            return self._degismedi(etag)
        self._gonder(200, govde, "application/json; charset=utf-8", etag=etag)

    def _govdeyi_at(self, uzunluk: int) -> None:
        """Okunmamış gövdeyle kapanan bağlantı sıfırlanır ve istemci yanıtı göremez."""
        # shortcut: 16 MB üstünde bağlantı yine kopar, arayüzden o boyut beklenirse artır
        kalan = min(uzunluk, 16_000_000)
        try:
            while kalan > 0 and (parca := self.rfile.read(min(kalan, 65_536))):
                kalan -= len(parca)
        except OSError:
            pass  # yanıt zaten gönderildi

    def do_GET(self) -> None:
        if not self._host_ok():
            return self._json(403, {"error": "Invalid host"})
        self.server.istek_geldi.set()
        yol = urlsplit(self.path).path
        try:
            if yol in STATIK:
                ad, tur = STATIK[yol]
                return self._gonder(200, (files("masa") / "web" / ad).read_bytes(), tur)
            if yol == "/api/templates":
                return self._json(200, db.TARTISMA_SABLONLARI)
            if yol == "/api/debates":
                return self._json_etag(db.tartismalar())
            if m := re.fullmatch(r"/api/debates/(\d+)", yol):
                return self._json_etag(db.kullanici_gorunumu(int(m[1])))
        except db.MasaHatasi as e:
            return self._json(400, {"error": str(e)})
        except sqlite3.Error:
            return self._json(500, {"error": "Database error"})
        except OSError:
            return self._json(500, {"error": "Server error"})
        self._json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        if not self._host_ok():
            return self._json(403, {"error": "Invalid host"})
        icerik_turu = (self.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
        if icerik_turu != "application/json":
            return self._json(415, {"error": "Content-Type must be application/json"})
        try:
            uzunluk = int(self.headers.get("Content-Length") or 0)
            if uzunluk < 0:
                return self._json(400, {"error": "Invalid Content-Length"})
            if uzunluk > 64_000:
                self._json(413, {"error": "Payload too large"})
                return self._govdeyi_at(uzunluk)
            veri = json.loads(self.rfile.read(uzunluk) or b"{}")
            if not isinstance(veri, dict):
                return self._json(400, {"error": "Expected a JSON object"})
            yol = urlsplit(self.path).path
            if yol == "/api/debates":
                ham_tur = veri.get("max_rounds")
                if ham_tur is None:
                    turlar = db.VARSAYILAN_TUR
                elif isinstance(ham_tur, bool) or not isinstance(ham_tur, int):
                    raise ValueError("max_rounds must be an integer between 2 and 10.")
                else:
                    turlar = ham_tur
                ham_baglam = veri.get("context")
                if ham_baglam is None:
                    baglam = ""
                elif not isinstance(ham_baglam, str):
                    raise ValueError("'context' must be a string.")
                else:
                    baglam = ham_baglam
                ham_sablon = veri.get("template")
                if ham_sablon is None:
                    sablon = ""
                elif not isinstance(ham_sablon, str):
                    raise ValueError("'template' must be a string.")
                else:
                    sablon = ham_sablon
                dosyalar = _metin_listesi_dogrula(veri.get("context_files"), "context_files")
                kisitlar = _metin_listesi_dogrula(veri.get("constraints"), "constraints")
                koltuklar = _metin_listesi_dogrula(veri.get("seats"), "seats")
                if koltuklar is not None and len(koltuklar) != 2:
                    raise ValueError("'seats' must be a list of 2 strings.")
                ham_adim = veri.get("step_mode")
                if ham_adim is None:
                    adim_modu = False
                elif not isinstance(ham_adim, bool):
                    raise ValueError("'step_mode' must be a boolean.")
                else:
                    adim_modu = ham_adim
                did = db.tartisma_ac(
                    veri.get("topic"),
                    turlar,
                    adim_modu,
                    seats=koltuklar,
                    context=baglam,
                    context_files=dosyalar,
                    template=sablon,
                    constraints=kisitlar,
                )
                return self._json(200, {"id": did})
            m = re.fullmatch(r"/api/debates/(\d+)/(moderator|pause|resume|close|delete|decision)", yol)
            if not m:
                return self._json(404, {"error": "Not found"})
            did, eylem = int(m[1]), m[2]
            if eylem == "moderator":
                ham_yanit = veri.get("reply_to")
                if ham_yanit is None:
                    yanit_hedef = None
                elif isinstance(ham_yanit, bool) or not isinstance(ham_yanit, int):
                    raise ValueError("reply_to must be an integer.")
                else:
                    yanit_hedef = ham_yanit
                mid = db.moderator_yaz(did, veri.get("kind"), veri.get("text"), yanit_hedef)
                return self._json(200, {"id": mid})
            if eylem == "decision":
                not_metni = veri.get("note")
                if not isinstance(not_metni, str):
                    raise ValueError("'note' must be a string.")
                return self._json(200, db.karar_notu_yaz(did, not_metni))
            if eylem in ("pause", "resume"):
                db.duraklat(did, eylem == "pause")
            elif eylem == "delete":
                db.sil(did)
            else:
                db.kapat(did)
            self._json(200, {"ok": True})
        except RecursionError:
            self._json(400, {"error": "JSON payload is too deeply nested"})
        except (db.MasaHatasi, ValueError, TypeError) as e:
            self._json(400, {"error": str(e)})
        except sqlite3.Error:
            self._json(500, {"error": "Database error"})
        except OSError:
            self._json(500, {"error": "Server error"})


class Sunucu(ThreadingHTTPServer):
    # Windows'ta SO_REUSEADDR ikinci sunucunun aynı porta bağlanmasına izin verir.
    allow_reuse_address = sys.platform != "win32"

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self.istek_geldi = threading.Event()  # açık kalmış bir sekme yeniden bağlandı mı?
        super().__init__(*args, **kwargs)


def calistir(port: int = 8765, ac: bool = True) -> None:
    try:
        sunucu = Sunucu(("127.0.0.1", port), Isleyici)
    except OSError:
        raise SystemExit(
            f"Port {port} is in use: Debate Table is probably already running at http://127.0.0.1:{port}/"
        )
    adres = f"http://127.0.0.1:{sunucu.server_port}/"
    print(f"Debate Table: {adres}  (Ctrl+C to stop)", flush=True)
    zamanlayici: threading.Timer | None = None
    if ac:
        # Açık kalmış sekme 2 sn'de bir yeniden dener; 3 sn içinde gelirse yeni sekme açma.
        sunucu.istek_geldi.clear()
        zamanlayici = threading.Timer(3, lambda: sunucu.istek_geldi.is_set() or webbrowser.open(adres))
        zamanlayici.daemon = True
        zamanlayici.start()
    try:
        sunucu.serve_forever()
    except KeyboardInterrupt:
        print("Stopped. Run `debate ui` to start it again.", flush=True)
    finally:
        if zamanlayici is not None:
            zamanlayici.cancel()
        sunucu.server_close()
