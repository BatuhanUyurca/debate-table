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
    monkeypatch.setenv("DEBATE_ENABLE_APP", "1")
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


def test_surum_her_yerde_ayni(monkeypatch):
    import tomllib
    from pathlib import Path
    from masa import mcp_app

    monkeypatch.delenv("DEBATE_APP_HTML", raising=False)
    kok = Path(__file__).parent.parent
    surum = tomllib.loads((kok / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    eklenti = json.loads((kok / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert eklenti["version"] == surum
    assert f"window.__MASA_VERSION__ = {json.dumps(surum)};" in mcp_app.mcp_app_html()


@pytest.mark.parametrize("deger", [None, "", "0", "false", "no", "off"])
def test_debate_enable_app_yokken_app_araclari_kaydedilmez(monkeypatch, deger):
    if deger is None:
        monkeypatch.delenv("DEBATE_ENABLE_APP", raising=False)
    else:
        monkeypatch.setenv("DEBATE_ENABLE_APP", deger)
    monkeypatch.setenv("DEBATE_DISABLE_APP", "0")  # eski ayar artık etkisiz
    monkeypatch.delenv("DEBATE_MCP_WAIT", raising=False)
    s = server.sunucu_olustur("claude")
    araclar = {t.name for t in asyncio.run(s.list_tools())}
    assert araclar == {
        "submit_proposal",
        "post_argument",
        "propose_final",
        "respond_final",
        "moderator_reply",
    }
    assert asyncio.run(s.list_resources()) == []


@pytest.mark.parametrize("deger", ["1", "true", "TRUE", " yes ", "Yes"])
def test_debate_enable_app_acikken_panel_kaydedilir(monkeypatch, deger):
    monkeypatch.setenv("DEBATE_ENABLE_APP", deger)
    monkeypatch.setenv("DEBATE_DISABLE_APP", "1")  # eski ayar artık etkisiz
    monkeypatch.delenv("DEBATE_MCP_WAIT", raising=False)
    s = server.sunucu_olustur("claude")
    araclar = {t.name for t in asyncio.run(s.list_tools())}
    assert "open_debate_table" in araclar
    assert any(a.startswith("app_") for a in araclar)
    assert "wait_for_turn" not in araclar
    assert "get_history" not in araclar


@pytest.mark.parametrize("deger", ["1", "true", " YES "])
def test_debate_mcp_wait_araclar_etiketler_ve_talimatlar(monkeypatch, deger):
    monkeypatch.setenv("DEBATE_MCP_WAIT", deger)
    monkeypatch.delenv("DEBATE_ENABLE_APP", raising=False)
    s = server.sunucu_olustur("codex")
    araclar = {t.name: t for t in asyncio.run(s.list_tools())}

    assert "wait_for_turn" in araclar
    assert "get_history" in araclar
    for ad in ("wait_for_turn", "get_history"):
        etiket = araclar[ad].annotations
        assert etiket is not None
        assert etiket.read_only_hint is True
        assert etiket.open_world_hint is False
        assert etiket.model_dump(by_alias=True, exclude_none=True) == {
            "readOnlyHint": True,
            "openWorldHint": False,
        }

    talimat = s.instructions or ""
    assert "You are codex in this debate." in talimat
    assert "wait_for_turn" in talimat
    assert "get_history" in talimat
    assert "debate wait" not in talimat
    assert "debate history" not in talimat
    assert "--identity" not in talimat
    assert '{"ok": false, "new_moderator_messages": [...]}' in talimat


def test_debate_mcp_wait_panel_kapaliyken(monkeypatch):
    monkeypatch.setenv("DEBATE_MCP_WAIT", "1")
    monkeypatch.delenv("DEBATE_ENABLE_APP", raising=False)
    s = server.sunucu_olustur("codex")
    araclar = {t.name for t in asyncio.run(s.list_tools())}
    assert araclar == {
        "submit_proposal",
        "post_argument",
        "propose_final",
        "respond_final",
        "moderator_reply",
        "wait_for_turn",
        "get_history",
    }


def test_wait_for_turn_durumlar_ve_nabiz(monkeypatch):
    did = db.tartisma_ac("MCP bekleme testi", max_rounds=2, seats=("claude", "codex"))
    monkeypatch.setenv("DEBATE_IDENTITY", "codex")
    monkeypatch.setenv("DEBATE_MCP_WAIT", "1")
    s = server.sunucu_olustur("codex")

    # 1. your_turn (debate_id otomatik çözülür + nabız güncellenir)
    r1 = _cagir(s, "wait_for_turn", {"max_wait": 5.0})
    assert r1["ok"] is True
    assert r1["state"] == "your_turn"
    assert r1["debate_id"] == did
    assert r1["action"] == "submit_proposal"
    assert r1["template"]
    gorunum = db.kullanici_gorunumu(did)
    assert gorunum["agents"]["codex"]["heartbeat_at"] is not None

    # codex kör önerisini gönderir; artık sıra beklemede
    db.oneri_gonder(
        did,
        "codex",
        r1["next_after"],
        {"proposal": "P", "assumptions": "A", "risks": "R", "falsification": "F"},
    )

    # 2. timeout (max_wait=0 ile hemen timeout döner)
    r_to = _cagir(s, "wait_for_turn", {"debate_id": did, "after": r1["next_after"], "max_wait": 0})
    assert r_to["ok"] is True
    assert r_to["state"] == "timeout"
    assert r_to["ready"] is False

    # 3. moderator (sıra codex'te değilken moderatör yazar)
    kisit_id = db.moderator_yaz(did, "constraint", "Yeni kısıt")
    r_mod = _cagir(s, "wait_for_turn", {"debate_id": did, "after": r1["next_after"], "max_wait": 5.0})
    assert r_mod["ok"] is True
    assert r_mod["state"] == "moderator"
    assert r_mod["next_after"] == kisit_id
    assert any(m["id"] == kisit_id for m in r_mod["messages"])

    # 4. finished (decision_note ve decision_at eklenir, nabız çağrılmaz)
    db.kapat(did)
    db.karar_notu_yaz(did, "Nihai karar notu")
    nabiz_cagrildi = False

    def sahte_nabiz(*args, **kwargs):
        nonlocal nabiz_cagrildi
        nabiz_cagrildi = True

    monkeypatch.setattr(db, "nabiz", sahte_nabiz)
    r_fin = _cagir(s, "wait_for_turn", {"debate_id": did, "after": r_mod["next_after"], "max_wait": 5.0})
    assert r_fin["ok"] is True
    assert r_fin["state"] == "finished"
    assert r_fin["decision_note"] == "Nihai karar notu"
    assert r_fin["decision_at"] is not None
    assert nabiz_cagrildi is False


def test_wait_for_turn_periyodik_nabiz_ve_ust_sinir(monkeypatch):
    did = db.tartisma_ac("Nabız testi", seats=("claude", "codex"))
    db.oneri_gonder(
        did,
        "codex",
        0,
        {"proposal": "P", "assumptions": "A", "risks": "R", "falsification": "F"},
    )
    monkeypatch.setenv("DEBATE_IDENTITY", "codex")

    saat = [100.0]
    uykular: list[float] = []
    nabiz_zamanlari: list[float] = []

    def sahte_monotonic():
        return saat[0]

    async def sahte_sleep(sn: float):
        uykular.append(sn)
        saat[0] += 5.0

    def sahte_nabiz(d, k):
        nabiz_zamanlari.append(saat[0])

    monkeypatch.setattr(server.time, "monotonic", sahte_monotonic)
    monkeypatch.setattr(server.asyncio, "sleep", sahte_sleep)
    monkeypatch.setattr(db, "nabiz", sahte_nabiz)

    # 18s bekleme: t=100 (ilk nabız), t=105, t=110, t=115 (2. nabız, >=15s), t=120 (>=118 bitiş -> timeout)
    sonuc = _json(asyncio.run(server.wait_for_turn(debate_id=did, after=0, max_wait=18.0)))
    assert sonuc["ok"] is True
    assert sonuc["state"] == "timeout"
    assert nabiz_zamanlari == [100.0, 115.0]
    assert all(sn <= server._BEKLEME_ARALIGI_SN for sn in uykular)

    # max_wait > 540 üst sınırı 540.0'a kırpılır
    saat[0] = 0.0
    nabiz_zamanlari.clear()

    async def hizli_sleep(sn: float):
        saat[0] += 200.0

    monkeypatch.setattr(server.asyncio, "sleep", hizli_sleep)
    sonuc2 = _json(asyncio.run(server.wait_for_turn(debate_id=did, after=0, max_wait=9999.0)))
    assert sonuc2["ok"] is True
    assert sonuc2["state"] == "timeout"
    assert saat[0] == 600.0  # 0 -> 200 -> 400 -> 600 (>= 540 kırpılmış sınır)


@pytest.mark.parametrize("bozuk", [float("nan"), float("inf"), float("-inf"), -0.1, -10.0, True])
def test_wait_for_turn_gecersiz_max_wait_reddedilir(monkeypatch, bozuk):
    did = db.tartisma_ac("Geçersiz max_wait")
    monkeypatch.setenv("DEBATE_IDENTITY", "claude")
    sonuc = _json(asyncio.run(server.wait_for_turn(debate_id=did, after=0, max_wait=bozuk)))
    assert sonuc["ok"] is False
    assert "max_wait" in sonuc["error"]


@pytest.mark.parametrize("bozuk_after", [-1, True])
def test_wait_for_turn_gecersiz_after_reddedilir(monkeypatch, bozuk_after):
    did = db.tartisma_ac("Geçersiz after")
    monkeypatch.setenv("DEBATE_IDENTITY", "claude")
    sonuc = _json(asyncio.run(server.wait_for_turn(debate_id=did, after=bozuk_after, max_wait=0)))
    assert sonuc["ok"] is False
    assert "after" in sonuc["error"]


def test_wait_for_turn_ve_get_history_aktif_tartisma_cozumleme(monkeypatch):
    monkeypatch.setenv("DEBATE_IDENTITY", "claude")

    # 0 aktif tartışma
    r0_w = _json(asyncio.run(server.wait_for_turn(max_wait=0)))
    r0_h = _json(server.get_history())
    assert r0_w == {"ok": False, "error": "No active debate."}
    assert r0_h == {"ok": False, "error": "No active debate."}

    # 1 aktif tartışma -> otomatik bulunur
    did1 = db.tartisma_ac("İlk tartışma", template="architecture")
    r1_h = _json(server.get_history())
    assert r1_h["ok"] is True
    assert r1_h["debate_id"] == did1
    assert r1_h["debate_template"] == "architecture"
    assert r1_h["debate_template_guidance"] == db.TARTISMA_SABLONLARI["architecture"]["guidance"]

    # 2 aktif tartışma -> liste ile hata döner
    did2 = db.tartisma_ac("İkinci tartışma")
    r2_w = _json(asyncio.run(server.wait_for_turn(max_wait=0)))
    r2_h = _json(server.get_history())
    for r in (r2_w, r2_h):
        assert r["ok"] is False
        assert "Several active debates" in r["error"]
        assert f"#{did1}" in r["error"] and f"#{did2}" in r["error"]


def test_get_history_kor_gizlilik_ve_mcp_cagrisi(monkeypatch):
    did = db.tartisma_ac("Geçmiş testi", template="tradeoff", seats=("claude", "codex"))
    db.oneri_gonder(
        did,
        "claude",
        0,
        {"proposal": "Gizli öneri", "assumptions": "A", "risks": "R", "falsification": "F"},
    )
    monkeypatch.setenv("DEBATE_IDENTITY", "codex")
    monkeypatch.setenv("DEBATE_MCP_WAIT", "1")
    s = server.sunucu_olustur("codex")

    # Kör turda claude'un önerisi codex'e gizli olmalı
    r = _cagir(s, "get_history", {"debate_id": did})
    assert r["ok"] is True
    assert r["debate_id"] == did
    assert r["debate_template"] == "tradeoff"
    assert r["debate_template_guidance"] == db.TARTISMA_SABLONLARI["tradeoff"]["guidance"]
    assert r["messages"] == []

    # Katılımcı olmayan kimlik hata alır
    monkeypatch.setenv("DEBATE_IDENTITY", "gemini")
    r_err = _cagir(s, "get_history", {"debate_id": did})
    assert r_err["ok"] is False
    assert "not a participant" in r_err["error"]
