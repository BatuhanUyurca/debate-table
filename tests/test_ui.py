import http.client
import json
import re
import socket
import sqlite3
import threading
import time
import urllib.error
import urllib.request

import pytest

from masa import db, ui

ONERI = {"proposal": "p", "assumptions": "a", "risks": "r", "falsification": "f"}
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


@pytest.fixture
def adres(tmp_path, monkeypatch):
    monkeypatch.setenv("DEBATE_DB", str(tmp_path / "m.db"))
    sunucu = ui.Sunucu(("127.0.0.1", 0), ui.Isleyici)
    t = threading.Thread(target=sunucu.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
    t.start()
    try:
        yield f"http://127.0.0.1:{sunucu.server_port}"
    finally:
        sunucu.shutdown()
        t.join(timeout=5)
        sunucu.server_close()


def _port(adres: str) -> int:
    return int(adres.rsplit(":", 1)[1])


def _istek_tam(url, veri=None, tur="application/json", host=None, ham=None, basliklar=None):
    if ham is not None:
        govde = ham
    elif veri is None:
        govde = None
    else:
        govde = json.dumps(veri).encode()
    r = urllib.request.Request(url, data=govde)
    if govde is not None:
        r.add_header("Content-Type", tur)
    if host:
        r.add_header("Host", host)
    for k, v in (basliklar or {}).items():
        r.add_header(k, v)
    try:
        with OPENER.open(r) as y:
            return y.status, y.read(), dict(y.headers.items())
    except urllib.error.HTTPError as e:
        try:
            return e.code, e.read(), dict(e.headers.items())
        finally:
            e.close()


def _istek(url, veri=None, tur="application/json", host=None, ham=None):
    kod, govde, _ = _istek_tam(url, veri=veri, tur=tur, host=host, ham=ham)
    return kod, govde


def test_sayfa_ve_guvenlik_basliklari(adres):
    kod, govde = _istek(adres + "/")
    assert kod == 200 and b"/app.js" in govde
    with OPENER.open(adres + "/") as y:
        csp = y.headers["Content-Security-Policy"]
        assert "default-src 'self'" in csp
        assert "frame-ancestors 'none'" in csp
        assert y.headers["X-Content-Type-Options"] == "nosniff"
        assert y.headers["Cache-Control"] == "no-store"


def test_yabanci_host_ve_json_olmayan_post_reddedilir(adres):
    assert _istek(adres + "/api/debates", host="kotu.example")[0] == 403
    assert _istek(adres + "/api/debates", {"topic": "x"}, tur="text/plain")[0] == 415
    assert _istek(adres + "/api/debates", {"topic": "x"}, tur="application/jsonx")[0] == 415


def test_negatif_ve_buyuk_content_length_reddedilir(adres):
    for uzunluk, beklenen in (("-1", 400), ("64001", 413)):
        c = http.client.HTTPConnection("127.0.0.1", _port(adres), timeout=5)
        try:
            c.putrequest("POST", "/api/debates")
            c.putheader("Content-Type", "application/json")
            c.putheader("Content-Length", uzunluk)
            c.endheaders()
            yanit = c.getresponse()
            yanit.read()
            assert yanit.status == beklenen
        finally:
            c.close()


def test_buyuk_govde_baglantiyi_koparmadan_413_doner(adres):
    kod, govde = _istek(adres + "/api/debates", ham=b"x" * 3_000_000)
    assert kod == 413 and b"Payload too large" in govde


def test_bozuk_ve_nesne_olmayan_json_400_doner(adres):
    assert _istek(adres + "/api/debates", ham=b"{bozuk")[0] == 400
    assert _istek(adres + "/api/debates", ham=b"[1, 2]")[0] == 400


def test_dizin_gecisi_404_doner(adres):
    for yol in ("/../db.py", "/..%2Fdb.py", "/masa/db.py", "/static/../../etc/passwd"):
        assert _istek(adres + yol)[0] == 404


def test_gecersiz_max_rounds_reddedilir(adres):
    for deger in (0, 1, 11, 3.7, True, False, "4"):
        kod, govde = _istek(adres + "/api/debates", {"topic": "konu", "max_rounds": deger})
        assert kod == 400, f"max_rounds={deger!r} için 400 bekleniyordu, {kod} geldi: {govde}"


def test_port_doluysa_zaten_calisiyor_der(adres):
    with pytest.raises(SystemExit, match="already running"):
        ui.calistir(_port(adres), ac=False)


def test_ephemeral_port_sifir_ve_coklu_sunucu(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("DEBATE_DB", str(tmp_path / "m.db"))
    s1 = ui.Sunucu(("127.0.0.1", 0), ui.Isleyici)
    s2 = ui.Sunucu(("127.0.0.1", 0), ui.Isleyici)
    t1 = threading.Thread(target=s1.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
    t2 = threading.Thread(target=s2.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
    t1.start()
    t2.start()
    try:
        assert s1.server_port > 0 and s2.server_port > 0 and s1.server_port != s2.server_port
        assert _istek(f"http://127.0.0.1:{s1.server_port}/api/debates")[0] == 200
        assert _istek(f"http://127.0.0.1:{s2.server_port}/api/debates")[0] == 200
    finally:
        for s, t in ((s1, t1), (s2, t2)):
            s.shutdown()
            t.join(timeout=5)
            s.server_close()

    # calistir(port=0) gerçek bağlanan portu yazdırmalı
    gercek_serve = ui.Sunucu.serve_forever

    def hemen_dur(self, *args, **kwargs):
        assert self.server_port > 0
        raise KeyboardInterrupt

    monkeypatch.setattr(ui.Sunucu, "serve_forever", hemen_dur)
    try:
        ui.calistir(0, ac=False)
    finally:
        monkeypatch.setattr(ui.Sunucu, "serve_forever", gercek_serve)
    cikti = capsys.readouterr().out
    assert "http://127.0.0.1:0/" not in cikti and "http://127.0.0.1:" in cikti


def test_tartisma_yasam_dongusu_ve_endpointler(adres):
    assert json.loads(_istek(adres + "/api/debates")[1]) == []
    kod, govde = _istek(adres + "/api/debates", {"topic": "konu", "max_rounds": 4, "step_mode": True})
    assert kod == 200
    did = json.loads(govde)["id"]

    iso_utc = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
    liste = json.loads(_istek(adres + "/api/debates")[1])
    assert len(liste) == 1 and liste[0]["id"] == did
    assert liste[0]["status"] == "blind" and liste[0]["paused"] == 0
    assert iso_utc.match(liste[0]["created_at"])

    db.oneri_gonder(did, "claude", 0, ONERI)
    kod, _ = _istek(f"{adres}/api/debates/{did}/moderator", {"kind": "objection", "text": "yanlış", "reply_to": 1})
    assert kod == 200
    gorunum = json.loads(_istek(f"{adres}/api/debates/{did}")[1])
    assert gorunum["pending"]["claude"] == [2] and gorunum["step_mode"] == 1
    assert len(gorunum["messages"]) == 2
    assert all(iso_utc.match(m["created_at"]) for m in gorunum["messages"])
    assert _istek(f"{adres}/api/debates/{did}/moderator", {"kind": "yanlis", "text": "x"})[0] == 400
    assert _istek(f"{adres}/api/debates/{did}/moderator", {"kind": "objection", "text": "x", "reply_to": True})[0] == 400

    # pause / resume
    assert _istek(f"{adres}/api/debates/{did}/pause", {})[0] == 200
    assert json.loads(_istek(adres + "/api/debates")[1])[0]["paused"] == 1
    assert json.loads(_istek(f"{adres}/api/debates/{did}")[1])["paused"] == 1
    assert _istek(f"{adres}/api/debates/{did}/resume", {})[0] == 200
    assert json.loads(_istek(adres + "/api/debates")[1])[0]["paused"] == 0
    assert json.loads(_istek(f"{adres}/api/debates/{did}")[1])["paused"] == 0

    # aktif tartışma silinemez, kapatıldıktan sonra silinir
    assert _istek(f"{adres}/api/debates/{did}/delete", {})[0] == 400
    assert _istek(f"{adres}/api/debates/{did}/close", {})[0] == 200
    kapali_liste = json.loads(_istek(adres + "/api/debates")[1])
    assert kapali_liste[0]["status"] == "unresolved" and kapali_liste[0]["paused"] == 0
    assert json.loads(_istek(f"{adres}/api/debates/{did}")[1])["status"] == "unresolved"
    assert _istek(f"{adres}/api/debates/{did}/delete", {})[0] == 200
    assert json.loads(_istek(adres + "/api/debates")[1]) == []


def test_veritabani_hatasi_500_json_doner(adres, monkeypatch):
    def bozuk_db(*args, **kwargs):
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(db, "tartismalar", bozuk_db)
    kod, govde = _istek(adres + "/api/debates")
    assert kod == 500
    assert json.loads(govde) == {"error": "Database error"}

    def bozuk_os(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(db, "tartismalar", bozuk_os)
    kod_os, govde_os = _istek(adres + "/api/debates")
    assert kod_os == 500
    assert json.loads(govde_os) == {"error": "Server error"}

    monkeypatch.setattr(db, "tartisma_ac", bozuk_os)
    kod_post, govde_post = _istek(adres + "/api/debates", {"topic": "x"})
    assert kod_post == 500
    assert json.loads(govde_post) == {"error": "Server error"}


def test_etag_ve_304_not_modified(tmp_path, monkeypatch):
    monkeypatch.setenv("DEBATE_DB", str(tmp_path / "m.db"))
    sunucu = ui.Sunucu(("127.0.0.1", 0), ui.Isleyici)
    t = threading.Thread(target=sunucu.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
    t.start()
    adres = f"http://127.0.0.1:{sunucu.server_port}"
    try:
        # 1) Liste endpoint'i ETag döner
        kod, govde, basliklar = _istek_tam(adres + "/api/debates")
        assert kod == 200 and json.loads(govde) == []
        etag1 = basliklar.get("ETag")
        assert etag1 and etag1.startswith('"') and etag1.endswith('"')

        # Eşleşen If-None-Match -> 304, boş gövde, güvenlik başlıkları ve istek_geldi set edilir
        for inm in (etag1, f"W/{etag1}", f'"baska", {etag1}', f'"baska", W/{etag1}', "*"):
            sunucu.istek_geldi.clear()
            kod, govde, b304 = _istek_tam(adres + "/api/debates", basliklar={"If-None-Match": inm})
            assert kod == 304 and govde == b""
            assert b304.get("ETag") == etag1
            assert b304.get("Cache-Control") == "no-store"
            csp304 = b304.get("Content-Security-Policy") or ""
            assert "default-src 'self'" in csp304
            assert "frame-ancestors 'none'" in csp304
            assert b304.get("X-Content-Type-Options") == "nosniff"
            assert sunucu.istek_geldi.is_set()

        # Eşleşmeyen If-None-Match -> 200
        kod, govde, b200 = _istek_tam(adres + "/api/debates", basliklar={"If-None-Match": '"yanlis"'})
        assert kod == 200 and b200.get("ETag") == etag1

        # Değişiklik sonrası ETag değişir
        kod, govde = _istek(adres + "/api/debates", {"topic": "ETag testi"})
        assert kod == 200
        did = json.loads(govde)["id"]
        kod, govde, b_yeni = _istek_tam(adres + "/api/debates", basliklar={"If-None-Match": etag1})
        assert kod == 200 and len(json.loads(govde)) == 1
        assert b_yeni.get("ETag") != etag1

        # 2) Detay endpoint'i ETag ve değişiklik sonrası yenilenme
        kod, govde, bd1 = _istek_tam(f"{adres}/api/debates/{did}")
        assert kod == 200
        detay_etag = bd1.get("ETag")
        assert detay_etag and detay_etag.startswith('"') and detay_etag.endswith('"')

        kod, govde, bd304 = _istek_tam(f"{adres}/api/debates/{did}", basliklar={"If-None-Match": detay_etag})
        assert kod == 304 and govde == b"" and bd304.get("ETag") == detay_etag

        assert _istek(f"{adres}/api/debates/{did}/moderator", {"kind": "question", "text": "Neden?"})[0] == 200
        kod, govde, bd2 = _istek_tam(f"{adres}/api/debates/{did}", basliklar={"If-None-Match": detay_etag})
        assert kod == 200 and bd2.get("ETag") != detay_etag
    finally:
        sunucu.shutdown()
        t.join(timeout=5)
        sunucu.server_close()


def test_templates_ve_baglamla_tartisma_acma(adres):
    kod, govde = _istek(adres + "/api/templates")
    assert kod == 200
    sablonlar = json.loads(govde)
    assert set(sablonlar) == set(db.TARTISMA_SABLONLARI)
    assert sablonlar["architecture"]["label_en"] == "Architecture Decision"

    kod, govde = _istek(
        adres + "/api/debates",
        {
            "topic": "Cache katmanı seçimi",
            "max_rounds": 4,
            "template": "architecture",
            "context": "Mevcut servis tek düğümde çalışıyor.",
            "context_files": ["masa/db.py", "masa/ui.py"],
            "constraints": ["Ek dış bağımlılık yok", "127.0.0.1 zorunlu"],
        },
    )
    assert kod == 200
    did = json.loads(govde)["id"]

    liste = json.loads(_istek(adres + "/api/debates")[1])
    assert liste[0]["template"] == "architecture"

    detay = json.loads(_istek(f"{adres}/api/debates/{did}")[1])
    assert detay["template"] == "architecture"
    assert detay["context"] == "Mevcut servis tek düğümde çalışıyor."
    assert detay["context_files"] == ["masa/db.py", "masa/ui.py"]
    kisitlar = [m["body"]["text"] for m in detay["messages"] if m["kind"] == "constraint"]
    assert kisitlar == ["Ek dış bağımlılık yok", "127.0.0.1 zorunlu"]


def test_tartisma_acma_gecersiz_alan_tipleri_400_doner(adres):
    gecersizler = [
        {"topic": "x", "context": 123},
        {"topic": "x", "template": 123},
        {"topic": "x", "template": "bilinmeyen"},
        {"topic": "x", "context_files": "masa/db.py"},
        {"topic": "x", "context_files": [123]},
        {"topic": "x", "context_files": ["   "]},
        {"topic": "x", "constraints": "tek kisit"},
        {"topic": "x", "constraints": [True]},
        {"topic": "x", "constraints": [""]},
        {"topic": "x", "step_mode": "false"},
        {"topic": "x", "step_mode": 1},
    ]
    for yuk in gecersizler:
        kod, govde = _istek(adres + "/api/debates", yuk)
        assert kod == 400, f"{yuk!r} için 400 bekleniyordu, {kod} geldi: {govde}"


def test_karar_notu_endpointi(adres):
    did = json.loads(_istek(adres + "/api/debates", {"topic": "Karar testi"})[1])["id"]

    # Aktif tartışmada karar notu yazılamaz
    assert _istek(f"{adres}/api/debates/{did}/decision", {"note": "Erken karar"})[0] == 400
    # Olmayan tartışmada 400
    assert _istek(f"{adres}/api/debates/9999/decision", {"note": "Yok"})[0] == 400
    # Güvenlik: yabancı Host ve JSON dışı içerik reddedilir
    assert _istek(f"{adres}/api/debates/{did}/decision", {"note": "x"}, host="kotu.example")[0] == 403
    assert _istek(f"{adres}/api/debates/{did}/decision", {"note": "x"}, tur="text/plain")[0] == 415

    # Tartışmayı kapat
    assert _istek(f"{adres}/api/debates/{did}/close", {})[0] == 200

    # Hatalı tipler -> 400
    for yuk in ({}, {"note": None}, {"note": 42}, {"note": ["a"]}):
        kod, _ = _istek(f"{adres}/api/debates/{did}/decision", yuk)
        assert kod == 400

    # Geçerli karar notu yazma + ETag değişimi
    _, _, b_once = _istek_tam(f"{adres}/api/debates/{did}")
    kod, govde = _istek(f"{adres}/api/debates/{did}/decision", {"note": "  SQLite ile devam ediyoruz.  "})
    assert kod == 200
    sonuc = json.loads(govde)
    assert sonuc["debate_id"] == did
    assert sonuc["decision_note"] == "SQLite ile devam ediyoruz."
    assert re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$", sonuc["decision_at"])

    kod, govde, b_sonra = _istek_tam(
        f"{adres}/api/debates/{did}", basliklar={"If-None-Match": b_once["ETag"]}
    )
    assert kod == 200 and b_sonra["ETag"] != b_once["ETag"]
    detay = json.loads(govde)
    assert detay["decision_note"] == "SQLite ile devam ediyoruz."
    assert detay["decision_at"] == sonuc["decision_at"]

    # Boş string notu temizler
    kod, govde = _istek(f"{adres}/api/debates/{did}/decision", {"note": "   "})
    assert kod == 200
    assert json.loads(govde) == {"debate_id": did, "decision_note": "", "decision_at": None}


def test_ozel_koltuklarla_tartisma_acma_ve_okuma(adres):
    # Varsayılan koltuklar (seats yok veya None)
    kod, govde = _istek(adres + "/api/debates", {"topic": "Varsayılan koltuklar"})
    assert kod == 200
    did_varsayilan = json.loads(govde)["id"]
    kod, govde = _istek(adres + "/api/debates", {"topic": "Null koltuklar", "seats": None})
    assert kod == 200
    did_null = json.loads(govde)["id"]

    # Özel koltuklar (başta/sonda boşluklar trim edilir)
    kod, govde = _istek(
        adres + "/api/debates",
        {"topic": "Özel koltuklar", "seats": [" codex ", "opus"]},
    )
    assert kod == 200
    did_ozel = json.loads(govde)["id"]

    kod, govde, basliklar = _istek_tam(adres + "/api/debates")
    assert kod == 200 and basliklar.get("ETag")
    liste = {d["id"]: d for d in json.loads(govde)}
    assert liste[did_varsayilan]["seats"] == ["claude", "gemini"]
    assert liste[did_null]["seats"] == ["claude", "gemini"]
    assert liste[did_ozel]["seats"] == ["codex", "opus"]

    # ETag 304 list endpoint'inde de çalışır
    kod304, govde304, _ = _istek_tam(adres + "/api/debates", basliklar={"If-None-Match": basliklar["ETag"]})
    assert kod304 == 304 and govde304 == b""

    # Detay endpoint'i seats, agents ve pending alanlarını özel koltuklarla döner
    kod, govde, b_detay = _istek_tam(f"{adres}/api/debates/{did_ozel}")
    assert kod == 200 and b_detay.get("ETag")
    detay = json.loads(govde)
    assert detay["seats"] == ["codex", "opus"]
    assert set(detay["agents"]) == {"codex", "opus"}
    assert detay["pending"] == {"codex": [], "opus": []}

    kod304, govde304, _ = _istek_tam(
        f"{adres}/api/debates/{did_ozel}", basliklar={"If-None-Match": b_detay["ETag"]}
    )
    assert kod304 == 304 and govde304 == b""

    # Özel koltuktan mesaj + moderatör itirazı sonrası ETag yenilenir
    db.oneri_gonder(did_ozel, "codex", 0, ONERI)
    assert _istek(
        f"{adres}/api/debates/{did_ozel}/moderator",
        {"kind": "objection", "text": "eksik", "reply_to": 1},
    )[0] == 200
    kod, govde, b_yeni = _istek_tam(
        f"{adres}/api/debates/{did_ozel}", basliklar={"If-None-Match": b_detay["ETag"]}
    )
    assert kod == 200 and b_yeni.get("ETag") != b_detay["ETag"]
    guncel = json.loads(govde)
    assert guncel["seats"] == ["codex", "opus"]
    assert guncel["pending"]["codex"] == [2]


def test_gecersiz_koltuklar_400_doner(adres):
    gecersizler = [
        "codex,opus",
        123,
        True,
        {"a": "codex", "b": "opus"},
        [1, 2],
        ["codex", None],
        ["codex", True],
        [],
        ["codex"],
        ["codex", "opus", "gemini"],
        ["codex", "codex"],
        ["codex", " codex "],
        ["user", "codex"],
        ["codex", "moderator"],
        ["all", "codex"],
        ["system", "codex"],
        ["Codex", "opus"],
        ["", "opus"],
        ["1abc", "opus"],
        ["bad name", "opus"],
    ]
    for seats in gecersizler:
        kod, govde = _istek(adres + "/api/debates", {"topic": "Koltuk testi", "seats": seats})
        assert kod == 400, f"seats={seats!r} için 400 bekleniyordu, {kod} geldi: {govde}"
        assert "error" in json.loads(govde)


def test_post_sorgu_dizgisi_temizlenir(adres):
    kod, govde = _istek(adres + "/api/debates?foo=bar", {"topic": "Sorgu testi"})
    assert kod == 200
    did = json.loads(govde)["id"]
    kod_kapat, govde_kapat = _istek(f"{adres}/api/debates/{did}/close?reason=test", {})
    assert kod_kapat == 200
    assert json.loads(govde_kapat) == {"ok": True}


def test_derin_ic_ice_json_400_doner(adres):
    derin = b"[" * 2000 + b"]" * 2000
    kod, govde = _istek(adres + "/api/debates", ham=derin)
    assert kod == 400
    hata = json.loads(govde)
    assert "error" in hata and hata["error"]


def test_soket_zaman_asimi_yavas_istemciyi_keser(tmp_path, monkeypatch):
    assert ui.Isleyici.timeout == 10
    monkeypatch.setenv("DEBATE_DB", str(tmp_path / "m.db"))
    monkeypatch.setattr(ui.Isleyici, "timeout", 0.2)
    sunucu = ui.Sunucu(("127.0.0.1", 0), ui.Isleyici)
    t = threading.Thread(target=sunucu.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
    t.start()
    try:
        t0 = time.monotonic()
        with socket.create_connection(("127.0.0.1", sunucu.server_port), timeout=3) as s:
            s.sendall(b"POST /api/debates HTTP/1.1\r\nHost: 127.0.0.1\r\n")
            veri = s.recv(1024)
        assert veri == b""
        assert time.monotonic() - t0 < 2.0
        # Sunucu normal isteklere yanıt vermeye devam eder.
        assert _istek(f"http://127.0.0.1:{sunucu.server_port}/api/debates")[0] == 200
    finally:
        sunucu.shutdown()
        t.join(timeout=5)
        sunucu.server_close()
