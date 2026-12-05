import http.client
import json
import threading
import urllib.error
import urllib.request

import pytest

from masa import db, ui

ONERI = {"proposal": "p", "assumptions": "a", "risks": "r", "falsification": "f"}


@pytest.fixture
def adres(tmp_path, monkeypatch):
    monkeypatch.setenv("DEBATE_DB", str(tmp_path / "m.db"))
    sunucu = ui.Sunucu(("127.0.0.1", 0), ui.Isleyici)
    ui.Isleyici.port = sunucu.server_address[1]
    threading.Thread(target=sunucu.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{ui.Isleyici.port}"
    sunucu.shutdown()


def _istek(url, veri=None, tur="application/json", host=None):
    r = urllib.request.Request(url, data=None if veri is None else json.dumps(veri).encode())
    if veri is not None:
        r.add_header("Content-Type", tur)
    if host:
        r.add_header("Host", host)
    try:
        with urllib.request.urlopen(r) as y:
            return y.status, y.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def test_sayfa_ve_guvenlik_basliklari(adres):
    kod, govde = _istek(adres + "/")
    assert kod == 200 and b"/app.js" in govde
    with urllib.request.urlopen(adres + "/") as y:
        assert "default-src 'self'" in y.headers["Content-Security-Policy"]


def test_yabanci_host_ve_json_olmayan_post_reddedilir(adres):
    assert _istek(adres + "/api/debates", host="kotu.example")[0] == 403
    assert _istek(adres + "/api/debates", {"topic": "x"}, tur="text/plain")[0] == 415


def test_negatif_content_length_askida_birakmaz(adres):
    c = http.client.HTTPConnection("127.0.0.1", ui.Isleyici.port, timeout=5)
    c.putrequest("POST", "/api/debates")
    c.putheader("Content-Type", "application/json")
    c.putheader("Content-Length", "-1")
    c.endheaders()
    assert c.getresponse().status == 413


def test_port_doluysa_zaten_calisiyor_der(adres):
    with pytest.raises(SystemExit, match="already running"):
        ui.calistir(ui.Isleyici.port, ac=False)


def test_tartisma_ac_araya_gir_ve_gor(adres):
    kod, govde = _istek(adres + "/api/debates", {"topic": "konu", "step_mode": True})
    did = json.loads(govde)["id"]
    db.oneri_gonder(did, "claude", 0, ONERI)
    kod, govde = _istek(f"{adres}/api/debates/{did}/moderator", {"kind": "objection", "text": "yanlış", "reply_to": 1})
    assert kod == 200
    gorunum = json.loads(_istek(f"{adres}/api/debates/{did}")[1])
    assert gorunum["pending"]["claude"] == [2] and gorunum["step_mode"] == 1
    assert _istek(f"{adres}/api/debates/{did}/moderator", {"kind": "yanlis", "text": "x"})[0] == 400


def test_adim_modu_her_tur_sonunda_duraklatir(tmp_path):
    yol = tmp_path / "m.db"
    did = db.tartisma_ac("konu", step_mode=True, yol=yol)
    db.oneri_gonder(did, "claude", 0, ONERI, yol=yol)
    db.oneri_gonder(did, "gemini", 0, ONERI, yol=yol)
    assert db.durum(did, "claude", 0, yol=yol)["paused"]  # kör tur bitti
    db.duraklat(did, False, yol=yol)
    db.arguman_gonder(did, "claude", 0, "a", "kismen", yol=yol)
    assert not db.durum(did, "claude", 0, yol=yol)["paused"]  # tur yarıda
    db.arguman_gonder(did, "gemini", 0, "b", "kismen", yol=yol)
    assert db.durum(did, "claude", 0, yol=yol)["paused"]  # tur bitti
