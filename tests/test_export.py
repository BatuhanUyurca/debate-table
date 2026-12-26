from __future__ import annotations

import json
from pathlib import Path

import pytest

from masa import db, export


def _tam_tartisma_kur(db_path, *, yapisal_final: bool = True, ozel_final_metin: str = ""):
    did = db.tartisma_ac(
        "Önbellek stratejisi",
        max_rounds=3,
        context="Yüksek trafikli API için önbellek katmanı seçimi.",
        context_files=["masa/db.py", "masa/cli.py"],
        template="architecture",
        constraints=["Tek sunucuda çalışabilmeli", "Harici bağımlılık az olmalı"],
        yol=db_path,
    )
    after_c = db.durum(did, "claude", yol=db_path)["next_after"]
    p1 = db.oneri_gonder(
        did,
        "claude",
        after_c,
        {
            "proposal": "Redis kullan",
            "assumptions": "Çoklu süreç var",
            "risks": "Operasyon yükü",
            "falsification": "Tek süreç yeterliyse",
            "sources": [{"ref": "masa/db.py", "note": "mevcut yapı"}],
        },
        yol=db_path,
    )
    after_g = db.durum(did, "gemini", yol=db_path)["next_after"]
    p2 = db.oneri_gonder(
        did,
        "gemini",
        after_g,
        {
            "proposal": "Bellek içi LRU kullan",
            "assumptions": "Tek düğüm yeterli",
            "risks": "Yatay ölçek zor",
            "falsification": "2+ düğüm gerekirse",
            "sources": [{"ref": "README.md"}],
        },
        yol=db_path,
    )
    soru = db.moderator_yaz(did, "question", "Bütçe kısıtı nedir?", yol=db_path)
    db.moderatore_yanit(did, "claude", soru, soru, "Küçük planda ucuz.", yol=db_path)
    db.moderatore_yanit(did, "gemini", soru, soru, "LRU ücretsiz.", yol=db_path)

    after_c = db.durum(did, "claude", yol=db_path)["next_after"]
    a1 = db.arguman_gonder(
        did,
        "claude",
        after_c,
        "LRU başlangıç için iyi ama soyutlama şart.",
        "kismen",
        agrees=["Sıfır maliyet"],
        disagrees=["Paylaşımlı cache eksikliği"],
        sources=[{"ref": "https://example.com/cache", "note": "benchmark"}],
        reply_to=p2,
        yol=db_path,
    )
    after_g = db.durum(did, "gemini", yol=db_path)["next_after"]
    db.arguman_gonder(
        did,
        "gemini",
        after_g,
        "Arayüzü soyutlayıp LRU ile başlayalım.",
        "katiliyorum",
        agrees=["Soyutlama katmanı"],
        reply_to=a1,
        yol=db_path,
    )
    after_c = db.durum(did, "claude", yol=db_path)["next_after"]
    if yapisal_final:
        db.final_oner(
            did,
            "claude",
            after_c,
            content=ozel_final_metin,
            agreed=["LRU ile başla", "Cache arayüzünü soyutla"],
            disagreements=["Redis geçiş eşiği"],
            user_decisions=["2. düğüm zaman çizelgesini belirle"],
            yol=db_path,
        )
    else:
        db.final_oner(
            did,
            "claude",
            after_c,
            content="Eski biçim final özeti: LRU + soyutlama.",
            yol=db_path,
        )
    after_g = db.durum(did, "gemini", yol=db_path)["next_after"]
    db.final_yanitla(did, "gemini", after_g, approve=True, note="Anlaştık.", yol=db_path)
    db.karar_notu_yaz(did, "LRU ile başlanacak, 1000 req/s üstünde Redis'e geçilecek.", yol=db_path)
    return did


def test_disa_aktar_json_turkce_ve_alanlar(tmp_path):
    db_path = tmp_path / "m.db"
    did = _tam_tartisma_kur(db_path)
    gorunum = db.kullanici_gorunumu(did, yol=db_path)

    ham = export.disa_aktar_json(gorunum)
    assert "Önbellek stratejisi" in ham  # ensure_ascii=False
    veri = json.loads(ham)
    assert veri["id"] == did
    assert veri["template"] == "architecture"
    assert veri["context_files"] == ["masa/db.py", "masa/cli.py"]
    assert "1000 req/s" in veri["decision_note"]


def test_disa_aktar_md_yapisal_final_ve_karar_notu(tmp_path):
    db_path = tmp_path / "m.db"
    did = _tam_tartisma_kur(db_path, yapisal_final=True)
    gorunum = db.kullanici_gorunumu(did, yol=db_path)

    md = export.disa_aktar_md(gorunum)
    assert f"# Debate #{did}: Önbellek stratejisi" in md
    assert "**Status:** closed" in md
    assert "**Template:** Architecture Decision (architecture)" in md
    assert "## Context" in md
    assert "`masa/db.py`" in md
    assert "## Constraints" in md
    assert "- Tek sunucuda çalışabilmeli" in md
    assert "## Blind Proposals" in md
    assert "Redis kullan" in md
    assert "Bellek içi LRU kullan" in md
    assert "## Timeline" in md
    assert "argument (kismen)" in md
    assert "## Final Summary" in md
    assert "### Agreed" in md
    assert "- LRU ile başla" in md
    assert "### Disagreements" in md
    assert "- Redis geçiş eşiği" in md
    assert "### User Decisions" in md
    assert "- 2. düğüm zaman çizelgesini belirle" in md
    assert "## Moderator Final Decision" in md
    assert "1000 req/s" in md


def test_disa_aktar_md_yapisal_final_ozel_not_korunur(tmp_path):
    db_path = tmp_path / "m.db"
    did = _tam_tartisma_kur(db_path, yapisal_final=True, ozel_final_metin="Ek özet paragrafı.")
    gorunum = db.kullanici_gorunumu(did, yol=db_path)

    md = export.disa_aktar_md(gorunum)
    assert "### Notes" in md
    assert "Ek özet paragrafı." in md


def test_disa_aktar_md_eski_final_icerik_uyumu(tmp_path):
    db_path = tmp_path / "m.db"
    did = _tam_tartisma_kur(db_path, yapisal_final=False)
    gorunum = db.kullanici_gorunumu(did, yol=db_path)

    md = export.disa_aktar_md(gorunum)
    assert "## Final Summary" in md
    assert "Eski biçim final özeti: LRU + soyutlama." in md
    assert "### Agreed" not in md


def test_disa_aktar_adr_yapisal_final(tmp_path):
    db_path = tmp_path / "m.db"
    did = _tam_tartisma_kur(db_path, yapisal_final=True)
    gorunum = db.kullanici_gorunumu(did, yol=db_path)

    adr = export.disa_aktar_adr(gorunum)
    assert "# ADR: Önbellek stratejisi" in adr
    assert "**Status:** Accepted (closed)" in adr
    assert "**Date:** " in adr
    assert "**Template:** Architecture Decision (architecture)" in adr
    assert "## Context" in adr
    assert "### Referenced Files" in adr
    assert "`masa/cli.py`" in adr
    assert "## Constraints" in adr
    assert "## Options Considered" in adr
    assert "### Option — Claude" in adr
    assert "### Option — Gemini" in adr
    assert "## Agreed" in adr
    assert "- LRU ile başla" in adr
    assert "## Disagreements" in adr
    assert "- Redis geçiş eşiği" in adr
    assert "## Decisions Left to User" in adr
    assert "- 2. düğüm zaman çizelgesini belirle" in adr
    assert "## Moderator Final Decision" in adr
    assert "1000 req/s" in adr


def test_disa_aktar_adr_eski_final_ve_kararsiz_durum(tmp_path):
    db_path = tmp_path / "m.db"
    did = _tam_tartisma_kur(db_path, yapisal_final=False)
    gorunum = db.kullanici_gorunumu(did, yol=db_path)

    adr = export.disa_aktar_adr(gorunum)
    assert "## Final Summary" in adr
    assert "Eski biçim final özeti: LRU + soyutlama." in adr

    # Unresolved + moderatör kararı
    did2 = db.tartisma_ac("Açık kalan konu", yol=db_path)
    db.kapat(did2, yol=db_path)
    db.karar_notu_yaz(did2, "Moderatör doğrudan karar verdi.", yol=db_path)
    adr2 = export.disa_aktar_adr(db.kullanici_gorunumu(did2, yol=db_path))
    assert "**Status:** Decided by Moderator (unresolved)" in adr2
    assert "_No blind proposals recorded._" in adr2
    assert "Moderatör doğrudan karar verdi." in adr2


def test_disa_aktar_gecersiz_bicim_hata_verir():
    with pytest.raises(db.MasaHatasi, match="Unsupported export format"):
        export.disa_aktar({"id": 1, "topic": "t", "status": "blind"}, "xml")


def test_disa_aktar_ozel_koltuklar_md_adr_json(tmp_path):
    db_path = tmp_path / "m.db"
    did = db.tartisma_ac(
        "Özel koltuk ihracı",
        seats=("codex", "deepseek"),
        template="tradeoff",
        yol=db_path,
    )
    # deepseek öneriyi önce gönderse bile koltuk sırası (codex, deepseek) korunmalı
    db.oneri_gonder(
        did,
        "deepseek",
        0,
        {"proposal": "Deepseek planı", "assumptions": "a2", "risks": "r2", "falsification": "f2"},
        yol=db_path,
    )
    db.oneri_gonder(
        did,
        "codex",
        0,
        {"proposal": "Codex planı", "assumptions": "a1", "risks": "r1", "falsification": "f1"},
        yol=db_path,
    )
    gorunum = db.kullanici_gorunumu(did, yol=db_path)

    # JSON
    js = json.loads(export.disa_aktar_json(gorunum))
    assert js["seats"] == ["codex", "deepseek"]

    # Markdown
    md = export.disa_aktar_md(gorunum)
    assert "- **Seats:** codex vs deepseek" in md
    assert "### Codex (" in md
    assert "### Deepseek (" in md
    assert md.index("### Codex (") < md.index("### Deepseek (")

    # ADR
    adr = export.disa_aktar_adr(gorunum)
    assert "- **Seats:** codex vs deepseek" in adr
    assert "### Option — Codex" in adr
    assert "### Option — Deepseek" in adr
    assert adr.index("### Option — Codex") < adr.index("### Option — Deepseek")

    # seats alanı eksik olan minimal sözlükte varsayılan koltuklara düşer
    minimal_md = export.disa_aktar_md({"id": 9, "topic": "t", "status": "blind"})
    assert "- **Seats:** claude vs gemini" in minimal_md


def test_disa_aktar_adr_reddedilen_finali_onayli_gibi_gostermez(tmp_path):
    db_path = tmp_path / "m.db"
    did = db.tartisma_ac("Reddedilen final ADR testi", max_rounds=2, yol=db_path)
    db.oneri_gonder(
        did,
        "claude",
        0,
        {"proposal": "A", "assumptions": "a", "risks": "r", "falsification": "f"},
        yol=db_path,
    )
    db.oneri_gonder(
        did,
        "gemini",
        0,
        {"proposal": "B", "assumptions": "a", "risks": "r", "falsification": "f"},
        yol=db_path,
    )
    after_c = db.durum(did, "claude", yol=db_path)["next_after"]
    db.arguman_gonder(did, "claude", after_c, "arg1", "karsiyim", yol=db_path)
    after_g = db.durum(did, "gemini", yol=db_path)["next_after"]
    db.arguman_gonder(did, "gemini", after_g, "arg2", "karsiyim", yol=db_path)
    after_c = db.durum(did, "claude", yol=db_path)["next_after"]
    db.final_oner(
        did,
        "claude",
        after_c,
        agreed=["Tek taraflı iddia"],
        disagreements=["Büyük anlaşmazlık"],
        user_decisions=["Karar bekleniyor"],
        yol=db_path,
    )
    after_g = db.durum(did, "gemini", yol=db_path)["next_after"]
    db.final_yanitla(did, "gemini", after_g, approve=False, note="Riskler eksik.", yol=db_path)

    adr = export.disa_aktar_adr(db.kullanici_gorunumu(did, yol=db_path))
    assert "**Status:** Unresolved" in adr
    assert "## Final Proposal (Rejected)" in adr
    assert "Rejected. Reason: Riskler eksik." in adr
    assert "### Proposed Agreed" in adr
    assert "\n## Agreed\n" not in adr


def test_adr_final_kurali_arayuzle_ayni():
    # Aynı örnekler test_app.mjs'te adrMarkdown ile sınanır.
    for x in json.loads((Path(__file__).parent / "adr_final.json").read_text(encoding="utf-8")):
        adr = export.disa_aktar_adr(x["debate"])
        assert ("FINAL-METNI" in adr) == (x["final"] is not None), x["ad"]
        assert ("## Final Proposal (Rejected)" in adr) == (x["final"] == "rejected"), x["ad"]
