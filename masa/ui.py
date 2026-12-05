"""`debate ui`: yalnızca bu bilgisayardan erişilen moderatör arayüzü.

Güvenlik: yalnızca 127.0.0.1'e bağlanır. Host başlığı kontrolü DNS rebinding'i engeller.
POST yalnızca application/json kabul eder; CORS başlığı gönderilmediği için başka sitelerin
tarayıcı üzerinden istek atması engellenir.
"""

from __future__ import annotations

import json
import re
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from typing import Any

from . import db

STATIK = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
}
CSP = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; frame-ancestors 'none'"


class Isleyici(BaseHTTPRequestHandler):
    port = 0
    istek_geldi = threading.Event()  # açık kalmış bir sekme yeniden bağlandı mı?

    def log_message(self, format: str, *args: Any) -> None:  # konsolu kirletme
        pass

    def _host_ok(self) -> bool:
        return self.headers.get("Host") in (f"127.0.0.1:{self.port}", f"localhost:{self.port}")

    def _gonder(self, kod: int, govde: bytes, tur: str) -> None:
        self.send_response(kod)
        self.send_header("Content-Type", tur)
        self.send_header("Content-Length", str(len(govde)))
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(govde)

    def _json(self, kod: int, veri: Any) -> None:
        self._gonder(kod, json.dumps(veri, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def do_GET(self) -> None:
        if not self._host_ok():
            return self._json(403, {"error": "host"})
        self.istek_geldi.set()
        yol = self.path.split("?")[0]
        try:
            if yol in STATIK:
                ad, tur = STATIK[yol]
                return self._gonder(200, (files("masa") / "web" / ad).read_bytes(), tur)
            if yol == "/api/debates":
                return self._json(200, db.tartismalar())
            if m := re.fullmatch(r"/api/debates/(\d+)", yol):
                return self._json(200, db.kullanici_gorunumu(int(m[1])))
        except db.MasaHatasi as e:
            return self._json(400, {"error": str(e)})
        self._json(404, {"error": "yok"})

    def do_POST(self) -> None:
        if not self._host_ok():
            return self._json(403, {"error": "host"})
        if not (self.headers.get("Content-Type") or "").startswith("application/json"):
            return self._json(415, {"error": "json"})
        try:
            uzunluk = int(self.headers.get("Content-Length") or 0)
            if not 0 <= uzunluk <= 64_000:
                return self._json(413, {"error": "büyük"})
            veri = json.loads(self.rfile.read(uzunluk) or b"{}")
            if not isinstance(veri, dict):
                return self._json(400, {"error": "json nesnesi bekleniyor"})
            yol = self.path
            if yol == "/api/debates":
                did = db.tartisma_ac(
                    veri.get("topic"), int(veri.get("max_rounds") or db.VARSAYILAN_TUR),
                    bool(veri.get("step_mode")),
                )
                return self._json(200, {"id": did})
            m = re.fullmatch(r"/api/debates/(\d+)/(moderator|pause|resume|close|delete)", yol)
            if not m:
                return self._json(404, {"error": "yok"})
            did, eylem = int(m[1]), m[2]
            if eylem == "moderator":
                mid = db.moderator_yaz(
                    did, veri.get("kind"), veri.get("text"),
                    None if veri.get("reply_to") is None else int(veri["reply_to"]),
                )
                return self._json(200, {"id": mid})
            if eylem in ("pause", "resume"):
                db.duraklat(did, eylem == "pause")
            elif eylem == "delete":
                db.sil(did)
            else:
                db.kapat(did)
            self._json(200, {"ok": True})
        except (db.MasaHatasi, ValueError, TypeError) as e:
            self._json(400, {"error": str(e)})


class Sunucu(ThreadingHTTPServer):
    # Windows'ta SO_REUSEADDR ikinci sunucunun aynı porta bağlanmasına izin verir.
    allow_reuse_address = sys.platform != "win32"


def calistir(port: int = 8765, ac: bool = True) -> None:
    Isleyici.port = port
    adres = f"http://127.0.0.1:{port}/"
    try:
        sunucu = Sunucu(("127.0.0.1", port), Isleyici)
    except OSError:
        raise SystemExit(f"Port {port} is in use: Debate Table is probably already running at {adres}")
    print(f"Debate Table: {adres}  (Ctrl+C to stop)", flush=True)
    if ac:
        # Açık kalmış sekme 2 sn'de bir yeniden dener; 3 sn içinde gelirse yeni sekme açma.
        Isleyici.istek_geldi.clear()
        zamanlayici = threading.Timer(3, lambda: Isleyici.istek_geldi.is_set() or webbrowser.open(adres))
        zamanlayici.daemon = True
        zamanlayici.start()
    try:
        sunucu.serve_forever()
    except KeyboardInterrupt:
        print("Stopped. Run `debate ui` to start it again.", flush=True)
    finally:
        sunucu.server_close()
