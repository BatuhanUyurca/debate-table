import json
import re
import sys
import threading
import time

import pytest

from masa import cli, db, kurulum

ONERI = {"proposal": "p", "assumptions": "a", "risks": "r", "falsification": "f"}


def test_bekle_moderator_yazinca_uyanir_ve_zaman_asiminda_cikar(tmp_path, monkeypatch):
    db_path = tmp_path / "m.db"
    monkeypatch.setenv("DEBATE_DB", str(db_path))
    did = db.tartisma_ac("konu", yol=db_path)
    db.oneri_gonder(did, "claude", 0, ONERI, yol=db_path)

    # Claude önerisini verdi, sıra onda değil: bekler, zaman aşımında çıkar.
    assert cli.bekle(did, "claude", 0, en_fazla=0.2, aralik=0.05)["state"] == "timeout"

    zamanlayici = threading.Timer(
        0.2, lambda: db.moderator_yaz(did, "constraint", "kısa tut", yol=db_path)
    )
    zamanlayici.start()
    try:
        t0 = time.monotonic()
        d = cli.bekle(did, "claude", 0, en_fazla=5, aralik=0.05)
        assert d["state"] == "moderator" and time.monotonic() - t0 < 2
        assert d["constraints"][0]["text"] == "kısa tut"
    finally:
        zamanlayici.cancel()
        zamanlayici.join(timeout=5)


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


def test_bekle_olmayan_tartismada_yetim_presence_olusturmaz(tmp_path, monkeypatch, capsys):
    db_path = tmp_path / "m.db"
    monkeypatch.setenv("DEBATE_DB", str(db_path))
    assert cli.main(["wait", "999", "--identity", "claude", "--max-wait", "0.1"]) == 1
    cikti = json.loads(capsys.readouterr().out)
    assert "Debate not found: 999" in cikti["error"]

    with db._oku(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM presence").fetchone()[0] == 0


def test_bekle_bitmis_tartismada_nabiz_yazmaz(tmp_path, monkeypatch):
    db_path = tmp_path / "m.db"
    monkeypatch.setenv("DEBATE_DB", str(db_path))
    did = db.tartisma_ac("konu", yol=db_path)
    db.kapat(did, yol=db_path)
    d = cli.bekle(did, "claude", 0, en_fazla=0.1, aralik=0.02)
    assert d["state"] == "finished"
    with db._oku(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM presence").fetchone()[0] == 0


def test_cli_kapali_tartismada_pause_ingilizce_hata_verir(tmp_path, monkeypatch, capsys):
    db_path = tmp_path / "m.db"
    monkeypatch.setenv("DEBATE_DB", str(db_path))
    did = db.tartisma_ac("konu", yol=db_path)
    db.kapat(did, yol=db_path)
    assert cli.main(["pause", str(did)]) == 1
    assert "Debate already finished." in json.loads(capsys.readouterr().out)["error"]


def test_cli_version(capsys):
    import pytest

    for flag in ("--version", "-V"):
        with pytest.raises(SystemExit) as exc:
            cli.main([flag])
        assert exc.value.code == 0
        out = capsys.readouterr().out
        assert "debate-table" in out


def test_cli_list_tum_tartismalari_gosterir(tmp_path, monkeypatch, capsys):
    db_path = tmp_path / "m.db"
    monkeypatch.setenv("DEBATE_DB", str(db_path))

    assert cli.main(["list"]) == 0
    assert "No debates found." in capsys.readouterr().out

    d1 = db.tartisma_ac("ilk konu", template="architecture", yol=db_path)
    db.kapat(d1, yol=db_path)
    d2 = db.tartisma_ac("ikinci konu", template="tradeoff", yol=db_path)
    db.duraklat(d2, True, yol=db_path)

    assert cli.main(["list"]) == 0
    cikti = capsys.readouterr().out
    satirlar = cikti.strip().splitlines()
    assert len(satirlar) == 2
    assert f"#{d2}" in satirlar[0] and "(paused)" in satirlar[0] and "[tradeoff]" in satirlar[0]
    assert f"#{d1}" in satirlar[1] and "unresolved" in satirlar[1] and "[architecture]" in satirlar[1]

    assert cli.main(["list", "--json"]) == 0
    veri = json.loads(capsys.readouterr().out)
    assert [x["id"] for x in veri] == [d2, d1]


def test_cli_open_baglam_sablon_dosya_kisit_ve_wait_history(tmp_path, monkeypatch, capsys):
    db_path = tmp_path / "m.db"
    monkeypatch.setenv("DEBATE_DB", str(db_path))

    rc = cli.main(
        [
            "open",
            "API tasarımı",
            "--context",
            "Mevcut servisleri koru.",
            "--file",
            "masa/db.py",
            "--file",
            "masa/cli.py",
            "--template",
            "critique",
            "--constraint",
            "Geriye uyumlu ol",
            "--constraint",
            "Ek paket yok",
        ]
    )
    assert rc == 0
    did = json.loads(capsys.readouterr().out)["debate_id"]

    # wait çıktısı şablon, rehber, bağlam ve kısıtları içerir
    assert cli.main(["wait", str(did), "--identity", "claude", "--max-wait", "0.1"]) == 0
    w = json.loads(capsys.readouterr().out)
    assert w["debate_template"] == "critique"
    assert w["debate_template_guidance"] == db.TARTISMA_SABLONLARI["critique"]["guidance"]
    assert w["context"] == "Mevcut servisleri koru."
    assert w["context_files"] == ["masa/db.py", "masa/cli.py"]
    assert [c["text"] for c in w["constraints"]] == ["Geriye uyumlu ol", "Ek paket yok"]

    # Tartışmayı yapısal final + karar notu ile bitir
    db.oneri_gonder(did, "claude", w["next_after"], ONERI, yol=db_path)
    after_g = db.durum(did, "gemini", yol=db_path)["next_after"]
    db.oneri_gonder(did, "gemini", after_g, ONERI, yol=db_path)
    after_c = db.durum(did, "claude", yol=db_path)["next_after"]
    db.arguman_gonder(did, "claude", after_c, "arg1", "kismen", yol=db_path)
    after_g = db.durum(did, "gemini", yol=db_path)["next_after"]
    db.arguman_gonder(did, "gemini", after_g, "arg2", "katiliyorum", yol=db_path)
    after_c = db.durum(did, "claude", yol=db_path)["next_after"]
    db.final_oner(
        did,
        "claude",
        after_c,
        agreed=["A maddesi"],
        disagreements=["B maddesi"],
        user_decisions=["C kararı"],
        yol=db_path,
    )
    after_g = db.durum(did, "gemini", yol=db_path)["next_after"]
    db.final_yanitla(did, "gemini", after_g, approve=True, yol=db_path)
    db.karar_notu_yaz(did, "Moderatör nihai kararı", yol=db_path)

    # history çıktısı tüm yeni alanları içerir
    assert cli.main(["history", str(did), "--identity", "claude"]) == 0
    h = json.loads(capsys.readouterr().out)
    assert h["debate_template"] == "critique"
    assert h["debate_template_guidance"] == db.TARTISMA_SABLONLARI["critique"]["guidance"]
    assert h["context"] == "Mevcut servisleri koru."
    assert h["context_files"] == ["masa/db.py", "masa/cli.py"]
    assert h["decision_note"] == "Moderatör nihai kararı"
    finaller = [m for m in h["messages"] if m["kind"] == "final"]
    assert finaller[-1]["body"]["agreed"] == ["A maddesi"]
    assert finaller[-1]["body"]["disagreements"] == ["B maddesi"]
    assert finaller[-1]["body"]["user_decisions"] == ["C kararı"]

    # bitmiş tartışmada wait de decision_note içerir
    assert cli.main(["wait", str(did), "--identity", "claude", "--max-wait", "0.1"]) == 0
    wf = json.loads(capsys.readouterr().out)
    assert wf["state"] == "finished"
    assert wf["decision_note"] == "Moderatör nihai kararı"


def test_cli_export_md_json_adr_ve_dosya(tmp_path, monkeypatch, capsys):
    db_path = tmp_path / "m.db"
    monkeypatch.setenv("DEBATE_DB", str(db_path))
    did = db.tartisma_ac("Dışa aktarma konusu", template="architecture", yol=db_path)

    assert cli.main(["export", str(did)]) == 0
    md_out = capsys.readouterr().out
    assert f"# Debate #{did}: Dışa aktarma konusu" in md_out

    assert cli.main(["export", str(did), "--format", "json"]) == 0
    js_out = json.loads(capsys.readouterr().out)
    assert js_out["id"] == did

    hedef = tmp_path / "adr.md"
    assert cli.main(["export", str(did), "--format", "adr", "-o", str(hedef)]) == 0
    assert "Exported debate" in capsys.readouterr().out
    assert "# ADR: Dışa aktarma konusu" in hedef.read_text(encoding="utf-8")

    # Olmayan ID hata verir
    assert cli.main(["export", "999"]) == 1
    assert "Debate not found: 999" in json.loads(capsys.readouterr().out)["error"]


def test_cli_doctor_saglikli_ve_hatali(tmp_path, monkeypatch, capsys):
    db_path = tmp_path / "m.db"
    monkeypatch.setenv("DEBATE_DB", str(db_path))
    monkeypatch.setenv("DEBATE_IDENTITY", "claude")

    # Henüz oluşturulmamış DB (yazılabilir dizin) -> sağlıklı
    assert cli.main(["doctor"]) == 0
    out = capsys.readouterr().out
    assert "Status: healthy" in out
    assert "[OK] Python:" in out
    assert "[OK] DEBATE_IDENTITY: claude" in out
    assert "[OK] MCP package:" in out

    # Oluşturulmuş DB -> şema sürümü kontrol edilir
    db.tartisma_ac("doktor testi", yol=db_path)
    assert cli.main(["doctor"]) == 0
    out2 = capsys.readouterr().out
    assert f"user_version={db.SEMA_SURUMU}" in out2

    # DB yolu dizin olursa kritik hata (exit 1)
    dizin = tmp_path / "klasor_db"
    dizin.mkdir()
    monkeypatch.setenv("DEBATE_DB", str(dizin))
    assert cli.main(["doctor"]) == 1
    out3 = capsys.readouterr().out
    assert "[FAIL] Database:" in out3
    assert "Status: unhealthy" in out3


def test_cli_open_ve_akis_ozel_koltuklar(tmp_path, monkeypatch, capsys):
    db_path = tmp_path / "m.db"
    monkeypatch.setenv("DEBATE_DB", str(db_path))

    # Geçersiz --seats değerleri reddedilir
    for hatali in ("codex", "codex,codex", "user,codex", "Bad!,deepseek"):
        assert cli.main(["open", "hatalı", "--seats", hatali]) == 1
        assert json.loads(capsys.readouterr().out)["error"]

    # Geçerli özel koltuklarla açılış
    assert cli.main(["open", "özel koltuk konusu", "--seats", "codex, deepseek", "--template", "tradeoff"]) == 0
    acilis = json.loads(capsys.readouterr().out)
    did = acilis["debate_id"]
    assert acilis["seats"] == ["codex", "deepseek"]

    # Varsayılan koltuklarla ikinci tartışma
    d_varsayilan = db.tartisma_ac("varsayılan konu", yol=db_path)

    # list: özel koltukları [codex vs deepseek] olarak gösterir, varsayılanı sade bırakır
    assert cli.main(["list"]) == 0
    satirlar = capsys.readouterr().out.strip().splitlines()
    satir_varsayilan = next(s for s in satirlar if f"#{d_varsayilan}" in s)
    satir_ozel = next(s for s in satirlar if f"#{did}" in s)
    assert "[codex vs deepseek]" in satir_ozel
    assert "[tradeoff]" in satir_ozel
    assert "[claude vs gemini]" not in satir_varsayilan

    assert cli.main(["list", "--json"]) == 0
    liste_json = json.loads(capsys.readouterr().out)
    ozel_kayit = next(x for x in liste_json if x["id"] == did)
    assert ozel_kayit["seats"] == ["codex", "deepseek"]

    # wait ve history özel koltuklarla çalışır ve seats alanını döndürür
    assert cli.main(["wait", str(did), "--identity", "codex", "--max-wait", "0.1"]) == 0
    w = json.loads(capsys.readouterr().out)
    assert w["seats"] == ["codex", "deepseek"]
    assert w["state"] == "your_turn"

    monkeypatch.setenv("DEBATE_IDENTITY", "deepseek")
    assert cli.main(["history", str(did)]) == 0
    h = json.loads(capsys.readouterr().out)
    assert h["seats"] == ["codex", "deepseek"]

    # Katılımcı olmayan veya geçersiz kimlik reddedilir
    assert cli.main(["wait", str(did), "--identity", "claude", "--max-wait", "0.1"]) == 1
    hata_katilimci = json.loads(capsys.readouterr().out)["error"]
    assert "not a participant" in hata_katilimci

    assert cli.main(["wait", str(did), "--identity", "Bad!", "--max-wait", "0.1"]) == 1
    assert json.loads(capsys.readouterr().out)["error"]


def test_cli_doctor_ozel_ve_gecersiz_kimlik(tmp_path, monkeypatch, capsys):
    db_path = tmp_path / "m.db"
    monkeypatch.setenv("DEBATE_DB", str(db_path))

    monkeypatch.setenv("DEBATE_IDENTITY", "codex")
    assert cli.main(["doctor"]) == 0
    out_ok = capsys.readouterr().out
    assert "[OK] DEBATE_IDENTITY: codex" in out_ok
    assert "Status: healthy" in out_ok

    monkeypatch.setenv("DEBATE_IDENTITY", "user")
    assert cli.main(["doctor"]) == 0
    out_warn = capsys.readouterr().out
    assert "[WARN] DEBATE_IDENTITY: 'user'" in out_warn
    assert "reserved" in out_warn


def test_cli_doctor_ajan_kurulumu(tmp_path, monkeypatch, capsys):
    veri_klasoru = tmp_path / "veri"
    monkeypatch.setenv("DEBATE_DB", str(veri_klasoru / "m.db"))
    gemini = tmp_path / "ev" / ".gemini"

    def yaz(yol, veri):
        yol.parent.mkdir(parents=True, exist_ok=True)
        yol.write_text(veri if isinstance(veri, str) else json.dumps(veri), encoding="utf-8")

    def doktor():
        assert cli.main(["doctor"]) == 0  # ajan kurulumu eksikliği kritik hata değildir
        return capsys.readouterr().out

    cikti = doktor()
    assert "[INFO] Claude Code" in cikti
    assert "[INFO] Antigravity: not found" in cikti

    # Sandbox açık, yıldızlı kural geçersiz, MCP kaydı yok
    app_yolu = gemini / "config" / "config.json"

    def app_ayari(*izinler):
        return {"userSettings": {"enableTerminalSandbox": True, "globalPermissionGrants": {"allow": list(izinler)}}}

    yaz(app_yolu, app_ayari("command(debate wait*)"))
    cikti = doktor()
    assert "[WARN] Antigravity MCP: debate-table is not configured" in cikti
    assert "[WARN] Antigravity app sandbox" in cikti
    assert "command(regex:debate wait( [A-Za-z0-9 _-]*)?)" in cikti
    assert f"write_file({veri_klasoru.resolve().as_posix()})" in cikti

    # Önerilen kurallar eklenince uyarı kalkar; ayarın kendisi değişmez
    komutlar = ["command(regex:debate wait( [A-Za-z0-9 _-]*)?)", "command(regex:debate history( [A-Za-z0-9 _-]*)?)"]
    yaz(app_yolu, app_ayari(*komutlar, "mcp(debate-table/submit_proposal)", f"write_file({veri_klasoru.resolve()})"))
    cikti = doktor()
    assert "[WARN] Antigravity app permissions" in cikti
    assert "mcp(debate-table/submit_proposal)" not in cikti
    for arac in ("post_argument", "propose_final", "respond_final", "moderator_reply"):
        assert f"mcp(debate-table/{arac})" in cikti

    komutlar += [f"mcp(debate-table/{arac})" for arac in db.SABLONLAR]
    yaz(app_yolu, app_ayari(*komutlar, f"write_file({veri_klasoru.resolve()})"))
    yaz(gemini / "config" / "mcp_config.json", {"mcpServers": {"debate-table": {
        "command": sys.executable, "env": {"DEBATE_IDENTITY": "gemini"}}}})
    yaz(tmp_path / "ev" / ".claude" / "plugins" / "installed_plugins.json", {"plugins": {"debate-table@x": []}})
    cikti = doktor()
    assert "[OK] Claude Code" in cikti
    assert "[OK] Antigravity MCP: debate-table configured as gemini" in cikti
    assert "[INFO] Antigravity panel: off (open_debate_table not registered)" in cikti
    assert "[OK] Antigravity app permissions" in cikti
    assert "sandbox" not in cikti

    # Adı benzeyen başka klasörün izni yetmez
    yaz(app_yolu, app_ayari(*komutlar, f"write_file({veri_klasoru.resolve()}-yedek)"))
    assert "[WARN] Antigravity app sandbox" in doktor()

    # Bozuk ya da beklenmedik ayar dosyası doctor'ı düşürmez
    yaz(app_yolu, "{bozuk")
    yaz(gemini / "antigravity-cli" / "settings.json", {"permissions": []})
    cikti = doktor()
    assert "[WARN] Antigravity app: cannot read" in cikti
    assert "[WARN] Antigravity CLI permissions" in cikti


def test_cli_sqlite_hatasi_json_ve_cikis_1_doner(tmp_path, monkeypatch, capsys):
    import sqlite3

    monkeypatch.setenv("DEBATE_DB", str(tmp_path / "m.db"))

    def bozuk(*args, **kwargs):
        raise sqlite3.OperationalError("unable to open database file")

    monkeypatch.setattr(db, "tartismalar", bozuk)
    assert cli.main(["list"]) == 1
    assert json.loads(capsys.readouterr().out) == {"error": "unable to open database file"}


def test_cli_doctor_ajan_ek_durumlar_ve_kurallar(tmp_path, monkeypatch, capsys):
    veri_klasoru = tmp_path / "ev" / ".tartisma-masasi"
    monkeypatch.setenv("DEBATE_DB", str(veri_klasoru / "m.db"))
    ev = tmp_path / "ev"
    gemini = ev / ".gemini"

    def yaz(yol, veri):
        yol.parent.mkdir(parents=True, exist_ok=True)
        yol.write_text(veri if isinstance(veri, str) else json.dumps(veri), encoding="utf-8")

    def doktor():
        assert cli.main(["doctor"]) == 0
        return capsys.readouterr().out

    # Claude Code: eklenti yok + bozuk JSON
    eklenti_yolu = ev / ".claude" / "plugins" / "installed_plugins.json"
    yaz(eklenti_yolu, {"plugins": {"baska@local": []}})
    claude_cikti = doktor()
    assert "[WARN] Claude Code: debate-table plugin not installed" in claude_cikti
    assert "claude plugin marketplace add BatuhanUyurca/debate-table" in claude_cikti
    assert "claude plugin install debate-table@debate-table" in claude_cikti

    # Eklenti kurulu ama debate-mcp PATH'te değil: uyarı, kritik hata değil
    yaz(eklenti_yolu, {"plugins": {"debate-table@debate-table": []}})
    with monkeypatch.context() as m:
        m.setattr(kurulum.shutil, "which", lambda ad: None)
        assert "[WARN] Claude Code MCP: debate-mcp is not on PATH" in doktor()
        m.setattr(kurulum.shutil, "which", lambda ad: f"/bin/{ad}")
        assert "Claude Code MCP" not in doktor()

    yaz(eklenti_yolu, "[]")
    assert "[WARN] Claude Code: cannot read" in doktor()

    # Antigravity MCP: disabled, olmayan komut, geçersiz kimlik, bozuk JSON
    mcp_yolu = gemini / "config" / "mcp_config.json"
    yaz(mcp_yolu, {"mcpServers": {"debate-table": {"disabled": True, "command": sys.executable}}})
    assert "[WARN] Antigravity MCP: debate-table is disabled" in doktor()

    yaz(mcp_yolu, {"mcpServers": {"debate-table": {"command": "kesinlikle-olmayan-komut-xyz"}}})
    assert "[WARN] Antigravity MCP: command not found:" in doktor()

    yaz(mcp_yolu, {"mcpServers": {"debate-table": {"command": sys.executable, "env": {"DEBATE_IDENTITY": "user"}}}})
    assert "[WARN] Antigravity MCP: DEBATE_IDENTITY:" in doktor()

    yaz(mcp_yolu, "{bozuk")
    assert "[WARN] Antigravity MCP: cannot read" in doktor()

    # Antigravity CLI: geçerli izinler + sandbox (mutlak yol) + birleşik regex kuralı
    cli_yolu = gemini / "antigravity-cli" / "settings.json"
    yaz(
        cli_yolu,
        {
            "enableTerminalSandbox": True,
            "permissions": {
                "allow": [
                    "command(regex:debate (wait|history)( .*)?)",
                    "mcp(debate-table/*)",
                    f"write_file({veri_klasoru.resolve().as_posix()})",
                ]
            },
        },
    )
    cikti = doktor()
    assert "[OK] Antigravity CLI permissions: debate commands and MCP tools allowed" in cikti
    assert "Antigravity CLI sandbox" not in cikti

    # Yardımcı kural eşleştiricileri (wildcard, glob, kök dizin, non-Windows önek)
    assert kurulum._yazma_izni_var(["write_file(*)"], veri_klasoru)
    assert kurulum._yazma_izni_var(["write_file(/)"], veri_klasoru)
    assert kurulum._yazma_izni_var(["write_file(C:/)"], veri_klasoru)
    assert kurulum._yazma_izni_var([f"write_file({ev.as_posix()}/)"], veri_klasoru)
    # Sandbox'ın tanımadığı biçimler OK sayılmaz
    for yol in ("", "~", "~/.tartisma-masasi", f"{ev.as_posix()}/*", f"{veri_klasoru.as_posix()}/**"):
        assert not kurulum._yazma_izni_var([f"write_file({yol})"], veri_klasoru), yol

    assert kurulum._komut_izni_var(["command(*)"], "debate wait")
    assert kurulum._komut_izni_var(["command(regex:debate wait.*)"], "debate wait")
    assert not kurulum._komut_izni_var(["command(regex:[bozuk)"], "debate wait")
    assert not kurulum._komut_izni_var(["command(debate wait*)"], "debate wait")

    monkeypatch.setattr(kurulum.sys, "platform", "linux")
    assert kurulum._komut_izni_var(["command(debate)"], "debate wait")
    assert kurulum._komut_izni_var(["command(debate wait)"], "debate wait")
    assert not kurulum._komut_izni_var(["command(deb)"], "debate wait")


def test_cli_doctor_salt_okunur_db_sema_surumunu_dogru_raporlar(tmp_path, monkeypatch, capsys):
    import sqlite3

    db_path = tmp_path / "m.db"
    db.tartisma_ac("salt okunur testi", yol=db_path)
    monkeypatch.setenv("DEBATE_DB", str(db_path))

    gercek_connect = sqlite3.connect

    class SaltOkunurBaglanti:
        def __init__(self, conn):
            self._conn = conn

        def execute(self, sql, *args, **kwargs):
            if sql.strip().upper().startswith("BEGIN IMMEDIATE"):
                raise sqlite3.OperationalError("attempt to write a readonly database")
            return self._conn.execute(sql, *args, **kwargs)

        def close(self):
            self._conn.close()

    monkeypatch.setattr(kurulum.sqlite3, "connect", lambda *a, **kw: SaltOkunurBaglanti(gercek_connect(*a, **kw)))
    assert cli.main(["doctor"]) == 1
    out = capsys.readouterr().out
    assert "[FAIL] Database:" in out
    assert f"[OK] SQLite schema: user_version={db.SEMA_SURUMU} (current)" in out
    assert "cannot read user_version" not in out


def test_cli_help_tum_alt_komutlari_aciklar(capsys):
    with pytest.raises(SystemExit) as exc:
        cli.main(["--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    for komut in ("pause", "resume", "close"):
        assert f"  {komut} " in out or f"{komut}  " in out
    assert "Pause an active debate" in out
    assert "Resume a paused debate" in out
    assert "Close an active debate without agreement" in out


def test_cli_doctor_copilot_cli(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("DEBATE_DB", str(tmp_path / "m.db"))
    copilot_yolu = tmp_path / "ev" / ".copilot" / "mcp-config.json"

    def yaz(veri):
        copilot_yolu.parent.mkdir(parents=True, exist_ok=True)
        copilot_yolu.write_text(veri if isinstance(veri, str) else json.dumps(veri), encoding="utf-8")

    def doktor():
        assert cli.main(["doctor"]) == 0
        return capsys.readouterr().out

    # Dosya yok -> atlanır, hata vermez
    cikti = doktor()
    assert "[INFO] Copilot CLI: not found (skipped)" in cikti

    # Başka sunucu var, debate-table yok -> atlanır
    yaz({"mcpServers": {"other": {"command": sys.executable}}})
    assert "[INFO] Copilot CLI: debate-table not configured (skipped)" in doktor()

    # Bozuk JSON -> uyarı, doctor düşmez
    yaz("{bozuk")
    assert "[WARN] Copilot CLI MCP: cannot read" in doktor()
    yaz("[]")
    assert "[WARN] Copilot CLI MCP: cannot read" in doktor()

    # DEBATE_ENABLE_APP=1 ve tools joker ("*") -> uyarı + bayrak hatırlatması
    yaz({
        "mcpServers": {
            "debate-table": {
                "command": sys.executable,
                "env": {"DEBATE_IDENTITY": "copilot", "DEBATE_ENABLE_APP": "1"},
                "tools": ["*"],
            }
        }
    })
    cikti = doktor()
    assert "[OK] Copilot CLI MCP: debate-table configured as copilot" in cikti
    assert "[WARN] Copilot CLI tools: DEBATE_ENABLE_APP=1 is set without a tools allowlist" in cikti
    assert "--allow-all-mcp-server-instructions" in cikti
    assert "shell(debate:*)" in cikti
    assert "shell(debate wait:*)" in cikti

    # Varsayılan: panel kapalı -> OK, eski ayar yoksa not da yok
    yaz({
        "mcpServers": {
            "debate-table": {
                "command": sys.executable,
                "env": {"DEBATE_IDENTITY": "copilot"},
            }
        }
    })
    cikti = doktor()
    assert "[OK] Copilot CLI tools: app_* tools hidden (panel off by default)" in cikti
    assert "DEBATE_DISABLE_APP is no longer needed" not in cikti
    assert "[INFO] Copilot CLI flags:" in cikti

    # Eski DEBATE_DISABLE_APP=1 -> hata değil, yalnızca bilgi
    yaz({
        "mcpServers": {
            "debate-table": {
                "command": sys.executable,
                "env": {"DEBATE_IDENTITY": "copilot", "DEBATE_DISABLE_APP": "1"},
            }
        }
    })
    cikti = doktor()
    assert "[OK] Copilot CLI tools: app_* tools hidden (panel off by default)" in cikti
    assert "[INFO] Copilot CLI: DEBATE_DISABLE_APP is no longer needed" in cikti

    # DEBATE_ENABLE_APP=1 + tools allowlist -> OK
    yaz({
        "mcpServers": {
            "debate-table": {
                "command": sys.executable,
                "env": {"DEBATE_IDENTITY": "copilot", "DEBATE_ENABLE_APP": "1"},
                "tools": ["submit_proposal", "post_argument"],
            }
        }
    })
    assert "[OK] Copilot CLI tools: app_* tools hidden (tools allowlist)" in doktor()

    # disabled, olmayan komut, geçersiz kimlik
    yaz({"mcpServers": {"debate-table": {"disabled": True, "command": sys.executable}}})
    assert "[WARN] Copilot CLI MCP: debate-table is disabled" in doktor()

    yaz({"mcpServers": {"debate-table": {"command": "kesinlikle-olmayan-komut-xyz"}}})
    assert "[WARN] Copilot CLI MCP: command not found:" in doktor()

    yaz({"mcpServers": {"debate-table": {"command": sys.executable, "env": {"DEBATE_IDENTITY": "user"}}}})
    assert "[WARN] Copilot CLI MCP: DEBATE_IDENTITY:" in doktor()

    # Zero-flag MCP-wait modu: timeout eksik/düşük uyarısı, geçerli timeout + skill OK
    yaz({
        "mcpServers": {
            "debate-table": {
                "command": sys.executable,
                "env": {"DEBATE_IDENTITY": "copilot", "DEBATE_MCP_WAIT": "1"},
            }
        }
    })
    cikti = doktor()
    assert "[OK] Copilot CLI wait: DEBATE_MCP_WAIT=1 enabled" in cikti
    assert "[WARN] Copilot CLI timeout: timeout is not set" in cikti
    assert "[INFO] Copilot CLI flags:" in cikti

    yaz({
        "mcpServers": {
            "debate-table": {
                "command": sys.executable,
                "timeout": 180000,
                "env": {"DEBATE_IDENTITY": "copilot", "DEBATE_MCP_WAIT": "1"},
            }
        }
    })
    assert "[WARN] Copilot CLI timeout: timeout is 180000" in doktor()

    yaz({
        "mcpServers": {
            "debate-table": {
                "command": sys.executable,
                "timeout": 600000,
                "env": {"DEBATE_IDENTITY": "copilot", "DEBATE_MCP_WAIT": "1"},
            }
        }
    })
    beceri_yolu = tmp_path / "ev" / ".copilot" / "skills" / "debate-table" / "SKILL.md"
    beceri_yolu.parent.mkdir(parents=True, exist_ok=True)
    beceri_yolu.write_text("---\nname: debate-table\n---\n", encoding="utf-8")
    cikti = doktor()
    assert "[OK] Copilot CLI timeout: timeout=600000 ms" in cikti
    assert "[OK] Copilot CLI skill: zero-flag skill installed" in cikti
    assert "[INFO] Copilot CLI flags:" not in cikti


def test_cli_doctor_codex_cli(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("DEBATE_DB", str(tmp_path / "m.db"))
    codex_yolu = tmp_path / "ev" / ".codex" / "config.toml"
    komut_toml = json.dumps(sys.executable)  # Windows ters eğik çizgilerini güvenli kaçırır

    def yaz(metin: str):
        codex_yolu.parent.mkdir(parents=True, exist_ok=True)
        codex_yolu.write_text(metin, encoding="utf-8")

    def doktor():
        assert cli.main(["doctor"]) == 0
        return capsys.readouterr().out

    # Dosya yok -> atlanır
    assert "[INFO] Codex CLI: not found (skipped)" in doktor()

    # Başka sunucu var, debate-table yok -> atlanır
    yaz('[mcp_servers.other]\ncommand = "echo"\n')
    assert "[INFO] Codex CLI: debate-table not configured (skipped)" in doktor()

    # Bozuk TOML -> uyarı, doctor düşmez
    yaz("[mcp_servers.debate-table\ncommand = ")
    assert "[WARN] Codex CLI MCP: cannot read" in doktor()

    # Geçerli kurulum (panel kapalı notu)
    yaz(
        f"[mcp_servers.debate-table]\n"
        f"command = {komut_toml}\n"
        f"tool_timeout_sec = 600\n"
        f"[mcp_servers.debate-table.env]\n"
        f'DEBATE_IDENTITY = "codex"\n'
        f'DEBATE_MCP_WAIT = "1"\n'
    )
    cikti = doktor()
    assert "[OK] Codex CLI MCP: debate-table configured as codex" in cikti
    assert "[OK] Codex CLI wait: DEBATE_MCP_WAIT=1 enabled" in cikti
    assert "[OK] Codex CLI timeout: tool_timeout_sec=600" in cikti
    assert "[INFO] Codex panel: off (open_debate_table not registered)" in cikti
    assert "DEBATE_ENABLE_APP=1" in cikti

    # DEBATE_ENABLE_APP=1 açıkken panel açık; eski DEBATE_DISABLE_APP yalnızca bilgi
    yaz(
        f"[mcp_servers.debate-table]\n"
        f"command = {komut_toml}\n"
        f"tool_timeout_sec = 900\n"
        f"[mcp_servers.debate-table.env]\n"
        f'DEBATE_IDENTITY = "codex"\n'
        f'DEBATE_MCP_WAIT = "1"\n'
        f'DEBATE_ENABLE_APP = "1"\n'
        f'DEBATE_DISABLE_APP = "1"\n'
    )
    cikti = doktor()
    assert "[OK] Codex CLI timeout: tool_timeout_sec=900" in cikti
    assert "[OK] Codex panel: DEBATE_ENABLE_APP=1 is set" in cikti
    assert "[INFO] Codex panel: DEBATE_DISABLE_APP is no longer needed" in cikti

    # DEBATE_MCP_WAIT eksik ve tool_timeout_sec eksik
    yaz(
        f"[mcp_servers.debate-table]\n"
        f"command = {komut_toml}\n"
        f"[mcp_servers.debate-table.env]\n"
        f'DEBATE_IDENTITY = "codex"\n'
    )
    cikti = doktor()
    assert "[WARN] Codex CLI wait: DEBATE_MCP_WAIT=1 is not set" in cikti
    assert "[WARN] Codex CLI timeout: tool_timeout_sec is not set" in cikti

    # tool_timeout_sec < 600 veya bool
    yaz(
        f"[mcp_servers.debate-table]\n"
        f"command = {komut_toml}\n"
        f"tool_timeout_sec = 180\n"
        f"[mcp_servers.debate-table.env]\n"
        f'DEBATE_IDENTITY = "codex"\n'
        f'DEBATE_MCP_WAIT = "1"\n'
    )
    assert "[WARN] Codex CLI timeout: tool_timeout_sec=180 is below 600" in doktor()

    yaz(
        f"[mcp_servers.debate-table]\n"
        f"command = {komut_toml}\n"
        f"tool_timeout_sec = true\n"
        f"[mcp_servers.debate-table.env]\n"
        f'DEBATE_IDENTITY = "codex"\n'
        f'DEBATE_MCP_WAIT = "1"\n'
    )
    assert "[WARN] Codex CLI timeout: tool_timeout_sec=True is below 600" in doktor()

    # enabled = false, olmayan komut, geçersiz kimlik
    yaz(f"[mcp_servers.debate-table]\nenabled = false\ncommand = {komut_toml}\n")
    assert "[WARN] Codex CLI MCP: debate-table is disabled" in doktor()

    yaz('[mcp_servers.debate-table]\ncommand = "kesinlikle-olmayan-komut-xyz"\n')
    assert "[WARN] Codex CLI MCP: command not found:" in doktor()

    yaz(
        f"[mcp_servers.debate-table]\n"
        f"command = {komut_toml}\n"
        f"[mcp_servers.debate-table.env]\n"
        f'DEBATE_IDENTITY = "user"\n'
    )
    assert "[WARN] Codex CLI MCP: DEBATE_IDENTITY:" in doktor()


def test_bekle_gecersiz_max_wait_reddedilir(tmp_path, monkeypatch, capsys):
    db_path = tmp_path / "m.db"
    monkeypatch.setenv("DEBATE_DB", str(db_path))
    did = db.tartisma_ac("konu", yol=db_path)
    db.oneri_gonder(did, "claude", 0, ONERI, yol=db_path)

    for gecersiz in (float("nan"), float("inf"), float("-inf"), -1, -0.01, True, False):
        with pytest.raises(db.MasaHatasi, match="max_wait"):
            cli.bekle(did, "claude", 0, en_fazla=gecersiz, aralik=0.05)

    for arg in ("NaN", "inf", "-inf", "-1"):
        assert cli.main(["wait", str(did), "--identity", "claude", f"--max-wait={arg}"]) == 1
        hata = json.loads(capsys.readouterr().out)["error"]
        assert "max_wait" in hata

    # 0 geçerlidir: beklemeden hemen zaman aşımı döner.
    assert cli.bekle(did, "claude", 0, en_fazla=0, aralik=0.05)["state"] == "timeout"


def test_cli_setup_kayit_ekler_yedekler_ve_var_olana_dokunmaz(tmp_path, monkeypatch, capsys):
    ev = tmp_path / "ev"
    agy = ev / ".gemini" / "config" / "mcp_config.json"
    codex = ev / ".codex" / "config.toml"
    monkeypatch.setattr(kurulum, "_mcp_komutu", lambda: sys.executable)

    # Dosya yokken: oluşturulur, yedek yok, doctor sonucu temiz
    for istemci, ad in (("antigravity", "Antigravity MCP"), ("codex", "Codex CLI MCP")):
        assert cli.main(["setup", istemci]) == 0
        cikti = capsys.readouterr().out
        assert "Added debate-table to" in cikti and "Backup:" not in cikti
        assert f"[OK] {ad}: debate-table configured as" in cikti
    assert "[OK] Codex CLI wait" in cikti and "[OK] Codex CLI timeout" in cikti

    # Var olan ayarlar korunur ve eski hâli yedeklenir (BOM, CRLF, yorum, Türkçe karakter)
    agy_eski = b"\xef\xbb\xbf" + '{"mcpServers": {"diğer": {"command": "x"}}, "a": 1}'.encode()
    codex_eski = '# yorumum ş\r\nmodel = "x"\r\n[mcp_servers.other]\r\ncommand = "y"'.encode()
    agy.write_bytes(agy_eski)
    codex.write_bytes(codex_eski)
    for istemci, yol, eski in (("antigravity", agy, agy_eski), ("codex", codex, codex_eski)):
        assert cli.main(["setup", istemci]) == 0
        yedekler = list(yol.parent.glob(f"{yol.name}.bak-*"))
        assert [y.read_bytes() for y in yedekler] == [eski]
    veri = json.loads(agy.read_text(encoding="utf-8"))
    assert veri["a"] == 1 and set(veri["mcpServers"]) == {"diğer", "debate-table"}
    assert codex.read_bytes().startswith(codex_eski)
    toml = kurulum._toml_oku(codex)
    assert toml["model"] == "x" and set(toml["mcp_servers"]) == {"other", "debate-table"}
    assert toml["mcp_servers"]["debate-table"]["command"] == sys.executable
    capsys.readouterr()

    # İkinci çalıştırma ve düzenlenemeyen dosyalar: içerik aynı kalır, yeni yedek oluşmaz
    for istemci, yol, icerik, kod in (
        ("antigravity", agy, agy.read_bytes(), 0),
        ("codex", codex, codex.read_bytes(), 0),
        ("antigravity", agy, b"{bozuk", 1),
        ("antigravity", agy, b'{"mcpServers": []}', 1),
        ("codex", codex, b"[bozuk", 1),
        ("codex", codex, b'mcp_servers = { other = { command = "y" } }', 1),
        ("codex", codex, b"\xff", 1),
    ):
        yol.write_bytes(icerik)
        assert cli.main(["setup", istemci]) == kod
        assert ("left unchanged" if kod == 0 else "No file was changed") in capsys.readouterr().out
        assert yol.read_bytes() == icerik
        assert len(list(yol.parent.glob(f"{yol.name}.bak-*"))) == 1


def test_mcp_komutu_path_yoksa_kurulum_klasorune_bakar(monkeypatch):
    monkeypatch.setattr(kurulum.shutil, "which", lambda ad, path=None: path and f"{path}/{ad}")
    assert kurulum._mcp_komutu() == kurulum.os.path.abspath(f"{kurulum.Path(sys.executable).parent}/debate-mcp")
    monkeypatch.setattr(kurulum.shutil, "which", lambda ad, path=None: None)
    with pytest.raises(db.MasaHatasi, match="debate-mcp not found"):
        kurulum._mcp_komutu()


def test_cli_setup_allow_izinleri_yalnizca_bayrakla_yazar(tmp_path, monkeypatch, capsys):
    ev = tmp_path / "ev"
    monkeypatch.setattr(kurulum, "_mcp_komutu", lambda: sys.executable)
    monkeypatch.setattr(kurulum, "_claude_eklentisi", lambda: [])  # gerçek `claude` çalışmasın
    claude = ev / ".claude" / "settings.json"
    app = ev / ".gemini" / "config" / "config.json"
    agy_cli = ev / ".gemini" / "antigravity-cli" / "settings.json"
    mcp = ev / ".gemini" / "config" / "mcp_config.json"

    def yaz(yol, veri):
        yol.parent.mkdir(parents=True, exist_ok=True)
        yol.write_text(veri if isinstance(veri, str) else json.dumps(veri), encoding="utf-8")

    def kur(*arg, kod=0):
        assert cli.main(["setup", *arg]) == kod
        return capsys.readouterr().out

    # Bayraksız: yalnızca gösterir
    yaz(claude, {"model": "x", "permissions": {"allow": ["Bash(ls)"], "deny": ["Bash(rm:*)"]}})
    once = claude.read_bytes()
    assert "Bash(debate wait:*)" in kur("claude")
    assert claude.read_bytes() == once

    # Bayrakla: var olan kurallar korunur, moderatör komutlarına izin verilmez
    kur("claude", "--allow")
    veri = json.loads(claude.read_text(encoding="utf-8"))
    izinler = veri["permissions"]["allow"]
    assert veri["model"] == "x" and veri["permissions"]["deny"] == ["Bash(rm:*)"] and izinler[0] == "Bash(ls)"
    assert "mcp__plugin_debate-table_debate-table__submit_proposal" in izinler
    assert not [k for k in izinler if "*" in k and "debate wait" not in k and "debate history" not in k]
    assert [y.read_bytes() for y in claude.parent.glob("settings.json.bak-*")] == [once]
    assert "already in" in kur("claude", "--allow")
    assert json.loads(claude.read_text(encoding="utf-8")) == veri

    # Antigravity: ayar dosyası yoksa oluşturulmaz
    assert "Open Antigravity once" in kur("antigravity", "--allow")
    assert not app.exists() and not agy_cli.exists()

    # İki dosyaya da yazılır; sandbox kuralı yalnızca sandbox açıksa eklenir
    yaz(app, {"userSettings": {"enableTerminalSandbox": True}})
    yaz(agy_cli, {})
    assert "Missing allow rules in" in kur("antigravity")
    assert json.loads(agy_cli.read_text(encoding="utf-8")) == {}
    cikti = kur("antigravity", "--allow")
    assert "[OK] Antigravity app permissions" in cikti and "[OK] Antigravity CLI permissions" in cikti
    assert "write_file(" in app.read_text(encoding="utf-8")
    assert "write_file(" not in agy_cli.read_text(encoding="utf-8")

    # Dosyalardan biri bozuksa hiçbiri değişmez
    mcp.unlink()
    yaz(app, {})
    yaz(agy_cli, {"permissions": []})
    assert "No file was changed" in kur("antigravity", "--allow", kod=1)
    assert not mcp.exists() and app.read_text(encoding="utf-8") == "{}"

    # Codex: kullanıcının bir araç için seçtiği onay ayarı değişmez
    codex = ev / ".codex" / "config.toml"
    yaz(codex, '[mcp_servers.debate-table]\ncommand = "x"\n[mcp_servers.debate-table.tools.post_argument]\napproval_mode = "prompt"\n')
    once = codex.read_bytes()
    assert "submit_proposal: approve" in kur("codex")
    assert codex.read_bytes() == once
    kur("codex", "--allow")
    araclar = kurulum._toml_oku(codex)["mcp_servers"]["debate-table"]["tools"]
    assert {ad: a["approval_mode"] for ad, a in araclar.items()} == {
        ad: "prompt" if ad == "post_argument" else "approve" for ad in db.SABLONLAR
    }
    once = codex.read_bytes()
    kur("codex", "--allow")
    assert codex.read_bytes() == once


def test_cli_setup_adsiz_bulunan_istemcileri_kurar(tmp_path, monkeypatch, capsys):
    ev = tmp_path / "ev"
    komutlar = []
    kod = 0
    yollar = {}
    monkeypatch.setattr(kurulum, "_mcp_komutu", lambda: sys.executable)
    monkeypatch.setattr(kurulum.shutil, "which", lambda ad, path=None: yollar.get(ad))

    def sahte_run(arg, **kw):
        komutlar.append(arg[1:])
        # Gerçek komut gibi settings.json'a yazar; izinler bunu ezmemeli
        (ev / ".claude").mkdir(parents=True, exist_ok=True)
        (ev / ".claude" / "settings.json").write_text('{"enabledPlugins": {"debate-table@debate-table": true}}', encoding="utf-8")
        return kurulum.subprocess.CompletedProcess(arg, kod, "", "ag yok")

    monkeypatch.setattr(kurulum.subprocess, "run", sahte_run)

    # Hiç istemci yok; yalnızca ~/.gemini Antigravity sayılmaz
    (ev / ".gemini").mkdir(parents=True)
    assert cli.main(["setup", "--allow"]) == 1
    assert "No supported client found" in capsys.readouterr().out

    # Claude ve Codex var, Antigravity yok
    yollar["claude"] = "/bin/claude"
    (ev / ".codex").mkdir()
    assert cli.main(["setup", "--allow"]) == 0
    cikti = capsys.readouterr().out
    assert "== claude ==" in cikti and "== codex ==" in cikti and "== antigravity ==" not in cikti
    assert cikti.count("Debate Table Doctor") == 1
    assert komutlar == [
        ["plugin", "marketplace", "add", "BatuhanUyurca/debate-table"],
        ["plugin", "install", "debate-table@debate-table"],
    ]
    ayar = json.loads((ev / ".claude" / "settings.json").read_text(encoding="utf-8"))
    assert ayar["enabledPlugins"] and "Bash(debate wait:*)" in ayar["permissions"]["allow"]

    # Eklenti komutu başarısız: çıkış 1, ama Codex yine kurulur
    (ev / ".codex" / "config.toml").unlink()
    kod = 1
    assert cli.main(["setup", "--allow"]) == 1
    cikti = capsys.readouterr().out
    assert "FAILED: claude plugin marketplace add" in cikti and "ag yok" in cikti
    assert (ev / ".codex" / "config.toml").exists()

    # Yerel pazar yeri kaydı değiştirilmez, kurulu eklenti yeniden kurulmaz
    kod = 0
    komutlar.clear()
    eklentiler = ev / ".claude" / "plugins"
    eklentiler.mkdir()
    (eklentiler / "known_marketplaces.json").write_text('{"debate-table": {}}', encoding="utf-8")
    assert cli.main(["setup", "claude"]) == 0
    assert komutlar == [["plugin", "install", "debate-table@debate-table"]]
    (eklentiler / "installed_plugins.json").write_text('{"plugins": {"debate-table@debate-table": []}}', encoding="utf-8")
    assert cli.main(["setup", "claude"]) == 0
    assert len(komutlar) == 1


def test_cli_setup_copilot_kayit_ve_skill(tmp_path, monkeypatch, capsys):
    ev = tmp_path / "ev" / ".copilot"
    ayar = ev / "mcp-config.json"
    skill = ev / "skills" / "debate-table" / "SKILL.md"
    monkeypatch.setattr(kurulum, "_mcp_komutu", lambda: sys.executable)

    assert cli.main(["setup", "copilot", "--allow"]) == 0
    cikti = capsys.readouterr().out
    for satir in ("Copilot CLI MCP: debate-table configured as copilot", "Copilot CLI timeout", "Copilot CLI skill"):
        assert f"[OK] {satir}" in cikti
    assert "per folder" in cikti
    metin = skill.read_text(encoding="utf-8")
    assert metin.startswith("---\nname: debate-table\n") and "You are copilot" in metin
    assert "wait_for_turn" in metin and '{"ok": false' in metin

    # Kullanıcının değiştirdiği skill korunur
    skill.write_text("benim", encoding="utf-8")
    assert cli.main(["setup", "copilot"]) == 0
    assert skill.read_text(encoding="utf-8") == "benim"

    # Kabuk ile bekleyen eski kayıtta wait_for_turn yoktur, skill eklenmez
    skill.unlink()
    ayar.write_text(json.dumps({"mcpServers": {"debate-table": {"command": "x", "env": {"DEBATE_IDENTITY": "copilot"}}}}), encoding="utf-8")
    assert cli.main(["setup", "copilot"]) == 0
    assert not skill.exists()


def test_cli_setup_ve_doctor_ozel_ayar_klasorlerini_kullanir(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(kurulum, "_mcp_komutu", lambda: sys.executable)
    monkeypatch.setattr(kurulum, "_claude_eklentisi", lambda: [])  # gerçek `claude` çalışmasın
    for istemci, degisken, dosya in (
        ("claude", "CLAUDE_CONFIG_DIR", "settings.json"),
        ("codex", "CODEX_HOME", "config.toml"),
        ("copilot", "COPILOT_HOME", "mcp-config.json"),
    ):
        klasor = tmp_path / "ozel" / istemci
        monkeypatch.setenv(degisken, str(klasor))
        assert cli.main(["setup", istemci, "--allow"]) == 0
        assert (klasor / dosya).exists()
        assert not (tmp_path / "ev" / f".{istemci}").exists()
    cikti = capsys.readouterr().out
    assert "[OK] Codex CLI MCP" in cikti and "[OK] Copilot CLI MCP" in cikti


def test_onerilen_antigravity_kurali_zincirlenen_komuta_uymaz():
    kurallar = [k for k in kurulum._antigravity_eksikleri({}, (), ("permissions",)) if k.startswith("command(")]
    for komut, kural in zip(("debate wait", "debate history"), kurallar, strict=True):
        desen = kural.removeprefix("command(regex:").removesuffix(")")
        for ek in ("", " 5", " 5 --after 12 --identity gemini", " --max-wait 60"):
            assert re.fullmatch(desen, komut + ek), ek
        for ek in ("; x", " 5; x", " 5 && x", " 5 | x", " 5\nx", " $(x)", " `x`", " 5 > x"):
            assert not re.fullmatch(desen, komut + ek), ek
