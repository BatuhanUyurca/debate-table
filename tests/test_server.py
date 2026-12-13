from __future__ import annotations

import asyncio
import json
import sqlite3

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from masa import db, server


@pytest.fixture(autouse=True)
def izole_db(tmp_path, monkeypatch):
    yol = tmp_path / "test.db"
    monkeypatch.setenv("DEBATE_DB", str(yol))
    return yol


def _json(cikti: str) -> dict:
    return json.loads(cikti)


def _cagir(sunucu, arac: str, argumanlar: dict) -> dict:
    sonuc = asyncio.run(sunucu.call_tool(arac, argumanlar))
    assert not sonuc.is_error
    return json.loads(sonuc.content[0].text)


def test_tum_araclar_uctan_uca_akis(monkeypatch):
    did = db.tartisma_ac("cache stratejisi", max_rounds=3)

    # 1. Kör tur: submit_proposal (claude sources olmadan, gemini sources ile)
    monkeypatch.setenv("DEBATE_IDENTITY", "claude")
    r1 = _json(
        server.submit_proposal(
            debate_id=did,
            last_seen_id=0,
            proposal="Redis kullan",
            assumptions="Trafik yüksek",
            risks="Operasyon yükü",
            falsification="Düşük yükte gereksiz",
        )
    )
    assert r1["ok"] is True
    claude_oneri = r1["message_id"]
    assert isinstance(claude_oneri, int)

    monkeypatch.setenv("DEBATE_IDENTITY", "gemini")
    r2 = _json(
        server.submit_proposal(
            debate_id=did,
            last_seen_id=0,
            proposal="Bellek içi LRU kullan",
            assumptions="Tek düğüm yeterli",
            risks="Yatay ölçekleme zor",
            falsification="Çoklu düğüm gerekirse",
            sources=[{"ref": "masa/db.py", "note": "tek dosya yapısı"}, {"ref": "README.md"}],
        )
    )
    assert r2["ok"] is True
    gemini_oneri = r2["message_id"]

    # 2. Moderatör sorusu ve moderator_reply
    soru = db.moderator_yaz(did, "question", "Bütçe kısıtı ne olur?")
    monkeypatch.setenv("DEBATE_IDENTITY", "claude")
    mr1 = _json(
        server.moderator_reply(
            debate_id=did,
            last_seen_id=soru,
            reply_to=soru,
            content="Managed Redis küçük planda ucuz.",
        )
    )
    assert mr1["ok"] is True

    monkeypatch.setenv("DEBATE_IDENTITY", "gemini")
    mr2 = _json(
        server.moderator_reply(
            debate_id=did,
            last_seen_id=soru,
            reply_to=soru,
            content="LRU ek maliyet çıkarmaz.",
        )
    )
    assert mr2["ok"] is True

    # 3. Tartışma turu: post_argument (agrees, disagrees, sources, reply_to)
    monkeypatch.setenv("DEBATE_IDENTITY", "claude")
    after_c = db.durum(did, "claude")["next_after"]
    a1 = _json(
        server.post_argument(
            debate_id=did,
            last_seen_id=after_c,
            content="Tek düğümde LRU mantıklı ama paylaşımlı cache gerekebilir.",
            stance="kismen",
            agrees=["Sıfır ek maliyet"],
            disagrees=["Çoklu süreçte tutarlılık"],
            sources=[{"ref": "https://example.com/cache", "note": "karşılaştırma"}],
            reply_to=gemini_oneri,
        )
    )
    assert a1["ok"] is True

    monkeypatch.setenv("DEBATE_IDENTITY", "gemini")
    after_g = db.durum(did, "gemini")["next_after"]
    a2 = _json(
        server.post_argument(
            debate_id=did,
            last_seen_id=after_g,
            content="Şimdilik LRU ile başlayıp arayüzü soyutlayalım.",
            stance="katiliyorum",
            agrees=["Soyutlama katmanı"],
            disagrees=[],
            sources=[{"ref": "masa/server.py"}],
            reply_to=a1["message_id"],
        )
    )
    assert a2["ok"] is True

    # 4. Final önerisi -> red (note ile) -> yeni final önerisi -> onay
    monkeypatch.setenv("DEBATE_IDENTITY", "claude")
    after_c = db.durum(did, "claude")["next_after"]
    f1 = _json(
        server.propose_final(
            debate_id=did,
            last_seen_id=after_c,
            content="Ortak karar: LRU + arayüz.",
        )
    )
    assert f1["ok"] is True

    monkeypatch.setenv("DEBATE_IDENTITY", "gemini")
    after_g = db.durum(did, "gemini")["next_after"]
    # Red için boş note reddedilmeli
    red_hatali = _json(
        server.respond_final(debate_id=did, last_seen_id=after_g, approve=False, note="")
    )
    assert red_hatali["ok"] is False
    assert red_hatali["error"]

    red = _json(
        server.respond_final(
            debate_id=did,
            last_seen_id=after_g,
            approve=False,
            note="Geçiş kriteri eksik.",
        )
    )
    assert red == {"ok": True, "status": "debating"}

    # Sıra gemini'de: yeni final önerir, claude onaylar
    monkeypatch.setenv("DEBATE_IDENTITY", "gemini")
    after_g = db.durum(did, "gemini")["next_after"]
    f2 = _json(
        server.propose_final(
            debate_id=did,
            last_seen_id=after_g,
            content="Ortak karar: LRU ile başla, 2+ instance olunca Redis'e geç.",
        )
    )
    assert f2["ok"] is True

    monkeypatch.setenv("DEBATE_IDENTITY", "claude")
    after_c = db.durum(did, "claude")["next_after"]
    onay = _json(
        server.respond_final(
            debate_id=did,
            last_seen_id=after_c,
            approve=True,
            note="Uygun.",
        )
    )
    assert onay == {"ok": True, "status": "closed"}

    gecmis = db.gecmis(did, "claude")
    assert gecmis["status"] == "closed"
    by_id = {m["id"]: m for m in gecmis["messages"]}
    assert by_id[gemini_oneri]["body"]["sources"] == [
        {"ref": "masa/db.py", "note": "tek dosya yapısı"},
        {"ref": "README.md", "note": ""},
    ]
    assert by_id[a1["message_id"]]["body"]["agrees"] == ["Sıfır ek maliyet"]
    assert by_id[a1["message_id"]]["body"]["disagrees"] == ["Çoklu süreçte tutarlılık"]
    assert by_id[a1["message_id"]]["reply_to"] == gemini_oneri


def test_bayat_yazma_arac_uzerinden_doner(monkeypatch):
    did = db.tartisma_ac("CAS testi")
    kisit = db.moderator_yaz(did, "constraint", "yeni kısıt")

    monkeypatch.setenv("DEBATE_IDENTITY", "claude")
    sonuc = _json(
        server.submit_proposal(
            debate_id=did,
            last_seen_id=0,
            proposal="P",
            assumptions="A",
            risks="R",
            falsification="F",
        )
    )
    assert sonuc["ok"] is False
    assert sonuc["error"]
    assert [m["id"] for m in sonuc["new_moderator_messages"]] == [kisit]


def test_kimlik_okuma_ve_zorunluluk(monkeypatch):
    monkeypatch.delenv("DEBATE_IDENTITY", raising=False)
    assert server._kimlik() == ""

    did = db.tartisma_ac("kimlik testi")
    eksik = _json(
        server.submit_proposal(
            debate_id=did,
            last_seen_id=0,
            proposal="P",
            assumptions="A",
            risks="R",
            falsification="F",
        )
    )
    assert eksik["ok"] is False
    assert eksik["error"]

    monkeypatch.setenv("DEBATE_IDENTITY", "other")
    assert server._kimlik() == "other"
    gecersiz = _json(
        server.submit_proposal(
            debate_id=did,
            last_seen_id=0,
            proposal="P",
            assumptions="A",
            risks="R",
            falsification="F",
        )
    )
    assert gecersiz["ok"] is False
    assert gecersiz["error"]

    monkeypatch.setenv("DEBATE_IDENTITY", "gemini")
    assert server._kimlik() == "gemini"


@pytest.mark.parametrize("kimlik", ["", "user", "moderator", "all", "system", "Bad Name", "123seat"])
def test_main_gecersiz_kimlikte_cikar(monkeypatch, capsys, kimlik):
    if kimlik:
        monkeypatch.setenv("DEBATE_IDENTITY", kimlik)
    else:
        monkeypatch.delenv("DEBATE_IDENTITY", raising=False)

    with pytest.raises(SystemExit) as exc:
        server.main()
    assert exc.value.code == 1
    assert "DEBATE_IDENTITY" in capsys.readouterr().err


@pytest.mark.parametrize("kimlik", ["claude", "codex", "deepseek"])
def test_main_gecerli_kimlikte_sunucuyu_baslatir(monkeypatch, kimlik):
    monkeypatch.setenv("DEBATE_IDENTITY", kimlik)
    cagrilar: list[str | None] = []

    class SahteSunucu:
        def run(self):
            cagrilar.append("run")

    def sahte_olustur(ad: str | None = None):
        cagrilar.append(ad)
        return SahteSunucu()

    monkeypatch.setattr(server, "sunucu_olustur", sahte_olustur)
    server.main()
    assert cagrilar == [kimlik, "run"]


@pytest.mark.parametrize("kimlik", ["claude", "gemini"])
def test_sunucu_olustur_dinamik_talimatlar(monkeypatch, kimlik):
    monkeypatch.setenv("DEBATE_IDENTITY", kimlik)
    s = server.sunucu_olustur()
    talimat = s.instructions or ""

    assert f"debate wait --identity {kimlik}" in talimat
    assert f"debate wait <debate_id> --after <next_after> --identity {kimlik}" in talimat
    assert f"debate history <debate_id> --identity {kimlik}" in talimat
    assert "BayatYazma" not in talimat
    assert '{"ok": false, "new_moderator_messages": [...]}' in talimat
    assert "last_seen_id" in talimat
    # Moderatör yazma komutları serbest bırakılmamalı; yalnızca salt-okunur wait/history
    assert "`debate` komutları ve okuma serbesttir" not in talimat
    assert "`debate wait`" in talimat
    assert "`debate history`" in talimat
    assert "in the language of the debate topic" in talimat


def test_sunucu_olustur_import_aninda_donmaz(monkeypatch):
    monkeypatch.setenv("DEBATE_IDENTITY", "claude")
    s1 = server.sunucu_olustur()
    monkeypatch.setenv("DEBATE_IDENTITY", "gemini")
    s2 = server.sunucu_olustur()
    s3 = server.sunucu_olustur("claude")
    monkeypatch.delenv("DEBATE_IDENTITY", raising=False)
    s4 = server.sunucu_olustur()

    assert "--identity claude" in (s1.instructions or "")
    assert "--identity gemini" not in (s1.instructions or "")
    assert "--identity gemini" in (s2.instructions or "")
    assert "--identity claude" in (s3.instructions or "")
    assert "--identity ?" in (s4.instructions or "")


def test_mcp_arac_kaydi_ve_sema_dogrulama(monkeypatch):
    s = server.sunucu_olustur("claude")
    araclar = {t.name: t for t in asyncio.run(s.list_tools())}
    assert set(araclar) == {
        "submit_proposal",
        "post_argument",
        "propose_final",
        "respond_final",
        "moderator_reply",
        "open_debate_table",
        "app_list_debates",
        "app_get_debate",
        "app_create_debate",
        "app_moderator_write",
        "app_debate_action",
        "app_save_decision",
        "app_export_debate",
    }

    # stance enum şeması
    arg_sema = araclar["post_argument"].input_schema
    assert arg_sema["properties"]["stance"]["enum"] == ["katiliyorum", "kismen", "karsiyim"]

    # sources şeması hem submit_proposal hem post_argument içinde Kaynak nesnesi olmalı
    for ad in ("submit_proposal", "post_argument"):
        sema = araclar[ad].input_schema
        kaynak_sema = sema["$defs"]["Kaynak"]
        assert kaynak_sema["type"] == "object"
        assert kaynak_sema["properties"]["ref"]["type"] == "string"
        assert kaynak_sema["properties"]["note"]["type"] == "string"
        assert kaynak_sema["required"] == ["ref"]
        sources_prop = sema["properties"]["sources"]
        assert any(
            dal.get("type") == "array" and dal.get("items", {}).get("$ref") == "#/$defs/Kaynak"
            for dal in sources_prop.get("anyOf", [])
        )

    # MCP call_tool üzerinden geçerli ve geçersiz çağrılar
    did = db.tartisma_ac("MCP sema testi")
    monkeypatch.setenv("DEBATE_IDENTITY", "claude")
    sonuc = _cagir(
        s,
        "submit_proposal",
        {
            "debate_id": did,
            "last_seen_id": 0,
            "proposal": "P",
            "assumptions": "A",
            "risks": "R",
            "falsification": "F",
            "sources": [{"ref": "masa/server.py"}],
        },
    )
    assert sonuc["ok"] is True

    # Geçersiz stance MCP katmanında reddedilir
    with pytest.raises(ToolError):
        asyncio.run(
            s.call_tool(
                "post_argument",
                {
                    "debate_id": did,
                    "last_seen_id": 0,
                    "content": "C",
                    "stance": "gecersiz",
                },
            )
        )

    # ref alanı eksik source MCP katmanında reddedilir
    with pytest.raises(ToolError):
        asyncio.run(
            s.call_tool(
                "submit_proposal",
                {
                    "debate_id": did,
                    "last_seen_id": 0,
                    "proposal": "P",
                    "assumptions": "A",
                    "risks": "R",
                    "falsification": "F",
                    "sources": [{"note": "ref yok"}],
                },
            )
        )


def test_calistir_zarflari():
    # Başarı
    assert _json(server._calistir(lambda: {"message_id": 7})) == {"ok": True, "message_id": 7}

    # BayatYazma
    def bayat():
        raise db.BayatYazma([{"id": 5, "kind": "question"}])

    b = _json(server._calistir(bayat))
    assert b["ok"] is False
    assert b["error"]
    assert b["new_moderator_messages"] == [{"id": 5, "kind": "question"}]

    # MasaHatasi
    def masa_hatasi():
        raise db.MasaHatasi("turn error")

    m = _json(server._calistir(masa_hatasi))
    assert m == {"ok": False, "error": "turn error"}

    # sqlite3.Error
    def sql_hatasi():
        raise sqlite3.OperationalError("database is locked")

    sq = _json(server._calistir(sql_hatasi))
    assert sq == {"ok": False, "error": "database is locked"}

    # OSError
    def os_hatasi():
        raise PermissionError("disk read-only")

    os_r = _json(server._calistir(os_hatasi))
    assert os_r == {"ok": False, "error": "disk read-only"}


def test_arac_sqlite_ve_os_hatasini_json_dondurur(monkeypatch):
    monkeypatch.setenv("DEBATE_IDENTITY", "claude")

    def bozuk_sqlite(*args, **kwargs):
        raise sqlite3.DatabaseError("malformed image")

    monkeypatch.setattr(db, "final_oner", bozuk_sqlite)
    r1 = _json(server.propose_final(1, 0, "ozet"))
    assert r1 == {"ok": False, "error": "malformed image"}

    def bozuk_os(*args, **kwargs):
        raise OSError("permission denied")

    monkeypatch.setattr(db, "final_yanitla", bozuk_os)
    r2 = _json(server.respond_final(1, 0, True))
    assert r2 == {"ok": False, "error": "permission denied"}


def test_propose_final_yapisal_3_parca_ve_geriye_uyumluluk(monkeypatch):
    s = server.sunucu_olustur("claude")
    araclar = {t.name: t for t in asyncio.run(s.list_tools())}
    sema = araclar["propose_final"].input_schema
    assert {"agreed", "disagreements", "user_decisions", "content"} <= set(sema["properties"])
    assert "content" not in sema.get("required", [])

    did = db.tartisma_ac("yapısal final testi", max_rounds=2)
    oneri = {"proposal": "p", "assumptions": "a", "risks": "r", "falsification": "f"}
    db.oneri_gonder(did, "claude", 0, oneri)
    db.oneri_gonder(did, "gemini", 0, oneri)
    after_c = db.durum(did, "claude")["next_after"]
    db.arguman_gonder(did, "claude", after_c, "arg1", "kismen")
    after_g = db.durum(did, "gemini")["next_after"]
    db.arguman_gonder(did, "gemini", after_g, "arg2", "katiliyorum")

    monkeypatch.setenv("DEBATE_IDENTITY", "claude")
    after_c = db.durum(did, "claude")["next_after"]

    # Boş çağrı (ne content ne de yapısal madde) hata döner
    bos = _cagir(s, "propose_final", {"debate_id": did, "last_seen_id": after_c})
    assert bos["ok"] is False
    assert bos["error"]

    # Yapısal 3 parçalı final (content verilmeden)
    sonuc = _cagir(
        s,
        "propose_final",
        {
            "debate_id": did,
            "last_seen_id": after_c,
            "agreed": ["Ortak madde 1"],
            "disagreements": ["Anlaşmazlık 1"],
            "user_decisions": ["Kullanıcı kararı 1"],
        },
    )
    assert sonuc["ok"] is True

    gecmis = db.gecmis(did, "claude")
    final_m = [m for m in gecmis["messages"] if m["kind"] == "final"][-1]
    assert final_m["body"]["agreed"] == ["Ortak madde 1"]
    assert final_m["body"]["disagreements"] == ["Anlaşmazlık 1"]
    assert final_m["body"]["user_decisions"] == ["Kullanıcı kararı 1"]
    assert "## Agreed" in final_m["body"]["content"]


def test_ozel_koltuklar_mcp_tum_araclar_ve_katilimci_reddi(monkeypatch):
    did = db.tartisma_ac("özel koltuk MCP", max_rounds=2, seats=("codex", "deepseek"))

    s = server.sunucu_olustur("codex")
    assert "--identity codex" in (s.instructions or "")
    assert "Claude and Gemini" not in (s.instructions or "")

    # Katılımcı olmayan geçerli kimlik (claude) tüm araçlarda net hata alır
    monkeypatch.setenv("DEBATE_IDENTITY", "claude")
    red = _json(
        server.submit_proposal(
            debate_id=did,
            last_seen_id=0,
            proposal="P",
            assumptions="A",
            risks="R",
            falsification="F",
        )
    )
    assert red["ok"] is False
    assert "not a participant" in red["error"]
    assert "codex" in red["error"] and "deepseek" in red["error"]

    # codex ve deepseek uçtan uca akış
    monkeypatch.setenv("DEBATE_IDENTITY", "codex")
    p1 = _json(
        server.submit_proposal(
            debate_id=did,
            last_seen_id=0,
            proposal="Codex önerisi",
            assumptions="A1",
            risks="R1",
            falsification="F1",
        )
    )
    assert p1["ok"] is True

    monkeypatch.setenv("DEBATE_IDENTITY", "deepseek")
    p2 = _json(
        server.submit_proposal(
            debate_id=did,
            last_seen_id=0,
            proposal="Deepseek önerisi",
            assumptions="A2",
            risks="R2",
            falsification="F2",
        )
    )
    assert p2["ok"] is True

    soru = db.moderator_yaz(did, "question", "Performans hedefi?")
    monkeypatch.setenv("DEBATE_IDENTITY", "codex")
    assert _json(server.moderator_reply(did, soru, soru, "p99 < 50ms"))["ok"] is True
    monkeypatch.setenv("DEBATE_IDENTITY", "deepseek")
    assert _json(server.moderator_reply(did, soru, soru, "p99 < 30ms"))["ok"] is True

    monkeypatch.setenv("DEBATE_IDENTITY", "claude")
    assert "not a participant" in _json(server.moderator_reply(did, soru, soru, "x"))["error"]
    assert "not a participant" in _json(server.post_argument(did, soru, "x", "kismen"))["error"]
    assert "not a participant" in _json(server.propose_final(did, soru, content="x"))["error"]
    assert "not a participant" in _json(server.respond_final(did, soru, approve=True))["error"]

    monkeypatch.setenv("DEBATE_IDENTITY", "codex")
    after_a = db.durum(did, "codex")["next_after"]
    a1 = _json(server.post_argument(did, after_a, "Argüman 1", "kismen", reply_to=p2["message_id"]))
    assert a1["ok"] is True

    monkeypatch.setenv("DEBATE_IDENTITY", "deepseek")
    after_b = db.durum(did, "deepseek")["next_after"]
    a2 = _json(server.post_argument(did, after_b, "Argüman 2", "katiliyorum", reply_to=a1["message_id"]))
    assert a2["ok"] is True

    monkeypatch.setenv("DEBATE_IDENTITY", "codex")
    after_a = db.durum(did, "codex")["next_after"]
    f = _json(server.propose_final(did, after_a, agreed=["Ortak çözüm"]))
    assert f["ok"] is True

    monkeypatch.setenv("DEBATE_IDENTITY", "deepseek")
    after_b = db.durum(did, "deepseek")["next_after"]
    resp = _json(server.respond_final(did, after_b, approve=True, note="Tamam."))
    assert resp == {"ok": True, "status": "closed"}

    gecmis = db.gecmis(did, "codex")
    assert gecmis["seats"] == ["codex", "deepseek"]
    assert gecmis["status"] == "closed"


def test_doctor_izin_listesi_kayitli_ajan_araclariyla_ayni():
    """`debate doctor` izinleri SABLONLAR'dan üretir; yeni bir ajan aracı eklenirse burada görünür."""
    araclar = asyncio.run(server.sunucu_olustur("claude").list_tools())
    ajan = {a.name for a in araclar if not a.name.startswith("app_")} - {"open_debate_table"}
    assert ajan == set(db.SABLONLAR)


def test_surum_her_yerde_ayni():
    import tomllib
    from pathlib import Path

    kok = Path(__file__).parent.parent
    surum = tomllib.loads((kok / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    eklenti = json.loads((kok / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert eklenti["version"] == surum
    assert f'version: "{surum}"' in (kok / "masa" / "web" / "mcp_bridge.js").read_text(encoding="utf-8")
