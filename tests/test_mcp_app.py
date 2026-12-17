from __future__ import annotations

import asyncio
from importlib import metadata
import json
from pathlib import Path
import sqlite3
import tomllib

import pytest

from masa import db, mcp_app, server


@pytest.fixture(autouse=True)
def izole_db(tmp_path, monkeypatch):
    yol = tmp_path / "test.db"
    monkeypatch.setenv("DEBATE_DB", str(yol))
    monkeypatch.delenv("DEBATE_APP_HTML", raising=False)
    monkeypatch.setenv("DEBATE_ENABLE_APP", "1")  # panel araçları isteğe bağlı
    return yol


def _cagir(sunucu, arac: str, argumanlar: dict | None = None) -> tuple[dict, str]:
    sonuc = asyncio.run(sunucu.call_tool(arac, argumanlar or {}))
    assert not sonuc.is_error
    dumped = sonuc.model_dump(by_alias=True, exclude_none=True)
    metin = dumped["content"][0]["text"]
    yapisal = dumped["structuredContent"]
    return yapisal, metin


def test_kaynak_ve_arac_ustverisi():
    s = server.sunucu_olustur("claude")

    # Resource listesi ve read_resource
    kaynaklar = [
        r.model_dump(by_alias=True, exclude_none=True)
        for r in asyncio.run(s.list_resources())
    ]
    app_kaynak = next((r for r in kaynaklar if r["uri"] == mcp_app.APP_URI), None)
    assert app_kaynak is not None
    assert app_kaynak["mimeType"] == "text/html;profile=mcp-app"
    assert app_kaynak["_meta"] == {
        "ui": {"prefersBorder": False, "permissions": {"clipboardWrite": {}}}
    }

    okunan = asyncio.run(s.read_resource(mcp_app.APP_URI))
    assert len(okunan) == 1
    assert okunan[0].mime_type == "text/html;profile=mcp-app"
    assert "<!doctype html>" in okunan[0].content.lower()

    # Tool listesi ve _meta alanları
    araclar = {
        t.name: t.model_dump(by_alias=True, exclude_none=True)
        for t in asyncio.run(s.list_tools())
    }
    assert "open_debate_table" in araclar
    giris_meta = araclar["open_debate_table"]["_meta"]
    assert giris_meta["ui"] == {"resourceUri": mcp_app.APP_URI}
    girisler = giris_meta["com.google.antigravity/ui"]["entrypoints"]
    assert {"type": "aux_pane", "title": "Debate Table"} in girisler
    assert {"type": "global", "title": "Debate Table"} in girisler

    app_araclari = (
        "app_list_debates",
        "app_get_debate",
        "app_create_debate",
        "app_moderator_write",
        "app_debate_action",
        "app_save_decision",
        "app_export_debate",
    )
    for ad in app_araclari:
        assert ad in araclar
        assert araclar[ad]["_meta"] == {"ui": {"visibility": ["app"]}}


def test_open_debate_table_bos_ve_dolu_db():
    s = server.sunucu_olustur("claude")

    # Boş veritabanında boş argümanla çağrı
    veri, metin = _cagir(s, "open_debate_table", {})
    assert veri["ok"] is True
    assert veri["debates"] == []
    assert veri["templates"] == db.TARTISMA_SABLONLARI
    assert veri["selected_id"] is None
    assert veri["debate"] is None
    assert "0 debates" in metin
    # Panel çizmeyen host'ta model "açtım" demesin: not hem metinde hem structured_content'te
    assert "debate ui" in metin and "debate ui" in veri["note"]
    assert "Opened" not in metin

    # Dolu veritabanında boş argüman -> en yeni tartışmayı seçer
    d1 = db.tartisma_ac("İlk konu")
    d2 = db.tartisma_ac("İkinci konu", seats=("codex", "deepseek"))

    veri2, metin2 = _cagir(s, "open_debate_table", {})
    assert veri2["ok"] is True
    assert len(veri2["debates"]) == 2
    assert veri2["selected_id"] == d2
    assert veri2["debate"]["id"] == d2
    assert veri2["debate"]["seats"] == ["codex", "deepseek"]
    assert f"#{d2}" in metin2

    # Belirli debate_id ile çağrı
    veri3, metin3 = _cagir(s, "open_debate_table", {"debate_id": d1})
    assert veri3["ok"] is True
    assert veri3["selected_id"] == d1
    assert veri3["debate"]["id"] == d1
    assert f"#{d1}" in metin3

    # Olmayan debate_id -> sunucuyu çökertmez, ok: False döner
    hata, hata_metin = _cagir(s, "open_debate_table", {"debate_id": 999})
    assert hata["ok"] is False
    assert hata["error"]
    assert hata["selected_id"] is None
    assert hata["debate"] is None
    assert "error" in hata_metin.lower()


def test_open_debate_table_kor_turda_onerileri_sizdirmaz():
    s = server.sunucu_olustur("claude")
    did = db.tartisma_ac("Kör tur gizlilik testi")
    soru_id = db.moderator_yaz(did, "question", "Kapsam ne?")
    db.moderatore_yanit(did, "claude", soru_id, soru_id, "Gizli yanıtım")
    db.moderatore_yanit(did, "gemini", soru_id, soru_id, "Diğer gizli yanıt")
    db.oneri_gonder(
        did,
        "claude",
        soru_id,
        {"proposal": "Gizli öneri A", "assumptions": "a", "risks": "r", "falsification": "f"},
    )

    # Kör turda open_debate_table proposal ve moderator_reply mesajlarını sızdırmaz
    veri, _ = _cagir(s, "open_debate_table", {"debate_id": did})
    assert veri["ok"] is True
    assert veri["selected_id"] == did
    turler = {m["kind"] for m in veri["debate"]["messages"]}
    assert "proposal" not in turler
    assert "moderator_reply" not in turler
    assert "question" in turler

    # Panelin kullandığı app_get_debate moderatör görünümünü eksiksiz döndürür
    panel_veri, _ = _cagir(s, "app_get_debate", {"debate_id": did})
    assert any(m["kind"] == "proposal" for m in panel_veri["debate"]["messages"])

    # İkinci öneri gelip kör tur bitince open_debate_table önerileri gösterir
    db.oneri_gonder(
        did,
        "gemini",
        soru_id,
        {"proposal": "Öneri B", "assumptions": "a", "risks": "r", "falsification": "f"},
    )
    veri_sonra, _ = _cagir(s, "open_debate_table", {"debate_id": did})
    assert veri_sonra["debate"]["status"] == "debating"
    assert sum(1 for m in veri_sonra["debate"]["messages"] if m["kind"] == "proposal") == 2


def test_app_araclari_uctan_uca_akis():
    s = server.sunucu_olustur("claude")

    # 1. Oluşturma (özel koltuklar, bağlam, şablon, kısıtlar, step_mode)
    olustur, olustur_metin = _cagir(
        s,
        "app_create_debate",
        {
            "topic": "MCP App mimarisi",
            "max_rounds": 3,
            "step_mode": True,
            "seats": ["codex", "deepseek"],
            "context": "Antigravity ve Claude Desktop desteği.",
            "context_files": ["masa/server.py", "masa/ui.py"],
            "template": "architecture",
            "constraints": ["Sıfır npm bağımlılığı"],
        },
    )
    assert olustur["ok"] is True
    assert json.loads(olustur_metin) == olustur
    did = olustur["id"]
    assert isinstance(did, int)

    # 2. Listeleme
    liste, _ = _cagir(s, "app_list_debates", {})
    assert liste["ok"] is True
    assert len(liste["debates"]) == 1
    assert liste["debates"][0]["id"] == did
    assert liste["debates"][0]["seats"] == ["codex", "deepseek"]
    assert liste["templates"] == db.TARTISMA_SABLONLARI

    # 3. Tekil tartışma görünümü
    detay, _ = _cagir(s, "app_get_debate", {"debate_id": did})
    assert detay["ok"] is True
    assert detay["debate"]["topic"] == "MCP App mimarisi"
    assert detay["debate"]["context"] == "Antigravity ve Claude Desktop desteği."
    assert detay["debate"]["context_files"] == ["masa/server.py", "masa/ui.py"]
    assert detay["debate"]["template"] == "architecture"

    # 4. Moderatör yazma (soru, kısıt, ajan mesajına itiraz)
    soru, _ = _cagir(
        s,
        "app_moderator_write",
        {"debate_id": did, "kind": "question", "text": "Güvenlik sınırları ne?"},
    )
    assert soru["ok"] is True
    assert isinstance(soru["id"], int)

    kisit, _ = _cagir(
        s,
        "app_moderator_write",
        {"debate_id": did, "kind": "constraint", "text": "CSP gevşetilmeyecek"},
    )
    assert kisit["ok"] is True

    # Ajan önerisi ekleyip itiraz hedefleyelim (önce soru yanıtı zorunlu)
    db.moderatore_yanit(did, "codex", kisit["id"], soru["id"], "CSP korunuyor.")
    db.moderatore_yanit(did, "deepseek", kisit["id"], soru["id"], "Katılıyorum.")
    after_codex = db.durum(did, "codex")["next_after"]
    oneri_id = db.oneri_gonder(
        did,
        "codex",
        after_codex,
        {"proposal": "P", "assumptions": "A", "risks": "R", "falsification": "F"},
    )
    itiraz, _ = _cagir(
        s,
        "app_moderator_write",
        {
            "debate_id": did,
            "kind": "objection",
            "text": "Risk bölümü eksik",
            "reply_to": oneri_id,
        },
    )
    assert itiraz["ok"] is True

    # 5. Duraklat / devam et / kapat
    assert _cagir(s, "app_debate_action", {"debate_id": did, "action": "pause"})[0] == {"ok": True}
    assert db.kullanici_gorunumu(did)["paused"] == 1

    assert _cagir(s, "app_debate_action", {"debate_id": did, "action": "resume"})[0] == {"ok": True}
    assert db.kullanici_gorunumu(did)["paused"] == 0

    # Aktif tartışmada karar notu ve silme reddedilir
    karar_erken, _ = _cagir(s, "app_save_decision", {"debate_id": did, "note": "erken"})
    assert karar_erken["ok"] is False
    assert karar_erken["error"]

    sil_erken, _ = _cagir(s, "app_debate_action", {"debate_id": did, "action": "delete"})
    assert sil_erken["ok"] is False
    assert sil_erken["error"]

    # Kapat
    assert _cagir(s, "app_debate_action", {"debate_id": did, "action": "close"})[0] == {"ok": True}
    assert db.kullanici_gorunumu(did)["status"] == "unresolved"

    # 6. Nihai karar notu kaydet ve temizle
    karar, _ = _cagir(
        s,
        "app_save_decision",
        {"debate_id": did, "note": "SEP-1865 MCP App ile ilerlenecek."},
    )
    assert karar["ok"] is True
    assert karar["debate_id"] == did
    assert karar["decision_note"] == "SEP-1865 MCP App ile ilerlenecek."
    assert karar["decision_at"]

    # 7. Dışa aktarma (adr, md, json)
    adr, _ = _cagir(s, "app_export_debate", {"debate_id": did, "format": "adr"})
    assert adr["ok"] is True
    assert adr["format"] == "adr"
    assert "# ADR: MCP App mimarisi" in adr["content"]
    assert "SEP-1865 MCP App ile ilerlenecek." in adr["content"]

    md, _ = _cagir(s, "app_export_debate", {"debate_id": did, "format": "md"})
    assert md["ok"] is True
    assert md["format"] == "md"
    assert f"# Debate #{did}: MCP App mimarisi" in md["content"]

    js, _ = _cagir(s, "app_export_debate", {"debate_id": did, "format": "json"})
    assert js["ok"] is True
    assert js["format"] == "json"
    assert json.loads(js["content"])["id"] == did

    # Karar notunu temizleme
    temiz, _ = _cagir(s, "app_save_decision", {"debate_id": did, "note": ""})
    assert temiz["ok"] is True
    assert temiz["decision_note"] == ""
    assert temiz["decision_at"] is None

    # 8. Silme
    assert _cagir(s, "app_debate_action", {"debate_id": did, "action": "delete"})[0] == {"ok": True}
    assert db.tartismalar() == []


def test_app_araclari_hata_durumlari(monkeypatch):
    s = server.sunucu_olustur("claude")

    # Olmayan tartışma
    r_get, _ = _cagir(s, "app_get_debate", {"debate_id": 404})
    assert r_get["ok"] is False and r_get["error"]

    # Geçersiz konu / şablon / koltuklar
    r_create, _ = _cagir(s, "app_create_debate", {"topic": "   "})
    assert r_create["ok"] is False and r_create["error"]

    r_tpl, _ = _cagir(s, "app_create_debate", {"topic": "Konu", "template": "olmayan"})
    assert r_tpl["ok"] is False and r_tpl["error"]

    r_seat, _ = _cagir(s, "app_create_debate", {"topic": "Konu", "seats": ["claude", "claude"]})
    assert r_seat["ok"] is False and r_seat["error"]

    did = db.tartisma_ac("Hata testi")

    # Geçersiz moderatör türü / eksik reply_to
    r_mod, _ = _cagir(s, "app_moderator_write", {"debate_id": did, "kind": "objection", "text": "x"})
    assert r_mod["ok"] is False and r_mod["error"]

    # Geçersiz action
    r_act, _ = _cagir(s, "app_debate_action", {"debate_id": did, "action": "reboot"})
    assert r_act["ok"] is False
    assert "pause, resume, close, delete" in r_act["error"]

    # Geçersiz dışa aktarma biçimi
    r_exp, _ = _cagir(s, "app_export_debate", {"debate_id": did, "format": "xml"})
    assert r_exp["ok"] is False and r_exp["error"]

    # SQLite hatası yakalanır
    def bozuk(*args, **kwargs):
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(db, "tartismalar", bozuk)
    r_sql, _ = _cagir(s, "app_list_debates", {})
    assert r_sql == {"ok": False, "error": "database is locked"}


def test_mcp_app_html_tek_dosya_ve_guvenli_gomme(tmp_path, monkeypatch):
    html = mcp_app.mcp_app_html()
    assert len(html.encode("utf-8")) < 10 * 1024 * 1024
    assert 'href="/style.css"' not in html
    assert 'src="/app.js"' not in html
    assert "<style>" in html
    assert "</style>" in html
    assert "<script>" in html
    assert "</script>" in html
    # Satır içi betikler </head> sonrası, </body> öncesinde gömülü olmalı
    assert html.index("<script>") > html.index("</head>")
    assert html.rindex("</script>") < html.index("</body>")

    # Güvenli kaçış kontrolü
    assert "</script" not in mcp_app._guvenli_gom("var x = '</script><SCRIPT></SCRIPT>';", "script").lower()
    assert "</style" not in mcp_app._guvenli_gom("/* </STYLE> </style> */", "style").lower()

    # DEBATE_APP_HTML ortam değişkeni ile geliştirme geçersiz kılması
    ozel = tmp_path / "custom.html"
    ozel.write_text("<!doctype html><html><body>CUSTOM</body></html>", encoding="utf-8")
    monkeypatch.setenv("DEBATE_APP_HTML", str(ozel))
    assert mcp_app.mcp_app_html() == "<!doctype html><html><body>CUSTOM</body></html>"

    # Olmayan dosya yolu verilince paket içi HTML'e düşer
    monkeypatch.setenv("DEBATE_APP_HTML", str(tmp_path / "yok.html"))
    assert "<!doctype html>" in mcp_app.mcp_app_html().lower()
    assert 'href="/style.css"' not in mcp_app.mcp_app_html()


def test_mcp_app_html_kopru_dosyasi_yokken_calisir(monkeypatch):
    gercek_oku = mcp_app._paket_metni_oku

    def koprusuz_oku(ad: str, *, zorunlu: bool = True) -> str:
        if ad == "mcp_bridge.js":
            return ""
        return gercek_oku(ad, zorunlu=zorunlu)

    monkeypatch.setattr(mcp_app, "_paket_metni_oku", koprusuz_oku)
    html = mcp_app.mcp_app_html()
    assert "<style>" in html
    assert html.count("<script>") == 1
    assert 'src="/app.js"' not in html


def test_mcp_app_html_dil_baslik_ve_paket_surumu(monkeypatch):
    pyproject = tomllib.loads(
        (Path(__file__).resolve().parents[1] / "pyproject.toml").read_text(encoding="utf-8")
    )
    beklenen_surum = pyproject["project"]["version"]

    html = mcp_app.mcp_app_html()
    assert '<html lang="en">' in html
    assert "<title>Debate Table</title>" in html
    assert f"window.__MASA_VERSION__ = {json.dumps(beklenen_surum)};" in html
    assert beklenen_surum not in mcp_app._paket_metni_oku("mcp_bridge.js")

    def paket_yok(_ad: str) -> str:
        raise metadata.PackageNotFoundError(_ad)

    monkeypatch.setattr(mcp_app.metadata, "version", paket_yok)
    assert mcp_app._paket_surumu() == "0.0.0"
    assert 'window.__MASA_VERSION__ = "0.0.0";' in mcp_app.mcp_app_html()
