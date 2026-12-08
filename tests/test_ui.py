import http.client
import json
import sqlite3
import threading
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


def _istek(url, veri=None, tur="application/json", host=None, ham=None):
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
    try:
        with OPENER.open(r) as y:
            return y.status, y.read()
    except urllib.error.HTTPError as e:
        try:
            return e.code, e.read()
        finally:
            e.close()


def test_sayfa_ve_guvenlik_basliklari(adres):
    kod, govde = _istek(adres + "/")
    assert kod == 200 and b"/app.js" in govde
    with OPENER.open(adres + "/") as y:
        assert "default-src 'self'" in y.headers["Content-Security-Policy"]
        assert y.headers["X-Content-Type-Options"] == "nosniff"
        assert y.headers["Cache-Control"] == "no-store"


def test_yabanci_host_ve_json_olmayan_post_reddedilir(adres):
    assert _istek(adres + "/api/debates", host="kotu.example")[0] == 403
    assert _istek(adres + "/api/debates", {"topic": "x"}, tur="text/plain")[0] == 415
    assert _istek(adres + "/api/debates", {"topic": "x"}, tur="application/jsonx")[0] == 415


def test_negatif_ve_buyuk_content_length_413_doner(adres):
    for uzunluk in ("-1", "64001"):
        c = http.client.HTTPConnection("127.0.0.1", _port(adres), timeout=5)
        try:
            c.putrequest("POST", "/api/debates")
            c.putheader("Content-Type", "application/json")
            c.putheader("Content-Length", uzunluk)
            c.endheaders()
            yanit = c.getresponse()
            yanit.read()
            assert yanit.status == 413
        finally:
            c.close()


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

    liste = json.loads(_istek(adres + "/api/debates")[1])
    assert len(liste) == 1 and liste[0]["id"] == did

    db.oneri_gonder(did, "claude", 0, ONERI)
    kod, _ = _istek(f"{adres}/api/debates/{did}/moderator", {"kind": "objection", "text": "yanlış", "reply_to": 1})
    assert kod == 200
    gorunum = json.loads(_istek(f"{adres}/api/debates/{did}")[1])
    assert gorunum["pending"]["claude"] == [2] and gorunum["step_mode"] == 1
    assert _istek(f"{adres}/api/debates/{did}/moderator", {"kind": "yanlis", "text": "x"})[0] == 400
    assert _istek(f"{adres}/api/debates/{did}/moderator", {"kind": "objection", "text": "x", "reply_to": True})[0] == 400

    # pause / resume
    assert _istek(f"{adres}/api/debates/{did}/pause", {})[0] == 200
    assert json.loads(_istek(f"{adres}/api/debates/{did}")[1])["paused"] == 1
    assert _istek(f"{adres}/api/debates/{did}/resume", {})[0] == 200
    assert json.loads(_istek(f"{adres}/api/debates/{did}")[1])["paused"] == 0

    # aktif tartışma silinemez, kapatıldıktan sonra silinir
    assert _istek(f"{adres}/api/debates/{did}/delete", {})[0] == 400
    assert _istek(f"{adres}/api/debates/{did}/close", {})[0] == 200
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
