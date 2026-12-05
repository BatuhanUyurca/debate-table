import json
import threading
import time

from masa import cli, db

ONERI = {"proposal": "p", "assumptions": "a", "risks": "r", "falsification": "f"}


def test_bekle_moderator_yazinca_uyanir_ve_zaman_asiminda_cikar(tmp_path, monkeypatch):
    monkeypatch.setenv("DEBATE_DB", str(tmp_path / "m.db"))
    did = db.tartisma_ac("konu")
    db.oneri_gonder(did, "claude", 0, ONERI)

    # Claude önerisini verdi, sıra onda değil: bekler, zaman aşımında çıkar.
    assert cli.bekle(did, "claude", 0, en_fazla=0.2, aralik=0.05)["state"] == "timeout"

    threading.Timer(0.2, lambda: db.moderator_yaz(did, "constraint", "kısa tut")).start()
    t0 = time.monotonic()
    d = cli.bekle(did, "claude", 0, en_fazla=5, aralik=0.05)
    assert d["state"] == "moderator" and time.monotonic() - t0 < 2
    assert d["constraints"][0]["text"] == "kısa tut"


def test_cli_ac_ve_araya(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("DEBATE_DB", str(tmp_path / "m.db"))
    assert cli.main(["open", "konu"]) == 0
    did = json.loads(capsys.readouterr().out)["debate_id"]
    assert cli.main(["intervene", str(did), "question", "neden?"]) == 0
    assert cli.main(["intervene", str(did), "objection", "yanlış"]) == 1  # itiraz reply_to ister


def test_cli_delete_bitmis_tartismayi_siler(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("DEBATE_DB", str(tmp_path / "m.db"))
    did = db.tartisma_ac("konu")
    assert cli.main(["delete", str(did)]) == 1  # aktif tartışma silinmez
    db.kapat(did)
    assert cli.main(["delete", str(did)]) == 0
    assert db.tartismalar() == []


def test_birden_fazla_aktif_tartisma_id_ister(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("DEBATE_DB", str(tmp_path / "m.db"))
    assert cli.main(["open", "a"]) == 0 and cli.main(["open", "b"]) == 0
    capsys.readouterr()
    assert cli.main(["intervene", "question", "x"]) == 1
    assert "Several active debates" in capsys.readouterr().out
    assert cli.main(["intervene", "1", "question", "x"]) == 0
