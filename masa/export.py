"""Tartışma dışa aktarma biçimlendiricileri (Markdown, JSON, ADR).

Saf fonksiyonlar: `db.kullanici_gorunumu(did)` sözlüğünü alır, metin döndürür.
"""

from __future__ import annotations

import json
from typing import Any

from . import db

BICIMLER = ("md", "json", "adr")

_ADR_DURUM = {
    "blind": "Draft (blind)",
    "debating": "In Progress (debating)",
    "final_proposed": "Proposed (final_proposed)",
    "closed": "Accepted (closed)",
    "unresolved": "Unresolved",
}


def _yapisal_final(body: dict[str, Any]) -> tuple[bool, list[str], list[str], list[str]]:
    if any(k in body for k in ("agreed", "disagreements", "user_decisions")):
        return (
            True,
            list(body.get("agreed") or []),
            list(body.get("disagreements") or []),
            list(body.get("user_decisions") or []),
        )
    return False, [], [], []


def _son_final_ve_yanit(
    mesajlar: list[dict[str, Any]],
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    son_final: dict[str, Any] | None = None
    son_indeks = -1
    for i, m in enumerate(mesajlar):
        if m.get("kind") == "final":
            son_final = m
            son_indeks = i
    if son_final is None:
        return None, None
    for m in mesajlar[son_indeks + 1 :]:
        if m.get("kind") == "final_response":
            return son_final, m
    return son_final, None


def _gecerli_final(gorunum: dict[str, Any]) -> dict[str, Any] | None:
    """ADR'ye giren final: reddedilip tartışmaya dönülen eski final sayılmaz.

    app.js'teki `aktifFinal` ile aynı kural; ikisi tests/adr_final.json ile sınanır.
    """
    durum = gorunum.get("status")
    if durum in ("blind", "debating"):
        return None
    mesajlar = list(gorunum.get("messages") or [])
    son_final, yanit = _son_final_ve_yanit(mesajlar)
    if son_final is None or durum in ("final_proposed", "closed"):
        return son_final
    if yanit is not None and not (yanit.get("body") or {}).get("approve"):
        konusmalar = sum(1 for m in mesajlar if m.get("kind") in ("argument", "final"))
        if mesajlar[-1] is not yanit or 2 + konusmalar // 2 <= gorunum["max_rounds"]:
            return None
    return son_final


def _gonderen_adi(gonderen: str) -> str:
    if gonderen == "user":
        return "Moderator"
    return gonderen.capitalize() if gonderen else "Unknown"


def _sablon_etiketi(sablon: str) -> str:
    bilgi = db.TARTISMA_SABLONLARI.get(sablon)
    if bilgi:
        return f"{bilgi['label_en']} ({sablon})"
    return sablon


def _madde_satirlari(maddeler: list[str], bos_metin: str = "_None._") -> list[str]:
    if not maddeler:
        return [bos_metin]
    return [f"- {m}" for m in maddeler]


def _kaynak_satirlari(kaynaklar: list[dict[str, Any]]) -> list[str]:
    satirlar: list[str] = []
    for k in kaynaklar:
        ref = k.get("ref", "")
        note = k.get("note", "")
        if note:
            satirlar.append(f"- `{ref}` — {note}")
        elif ref:
            satirlar.append(f"- `{ref}`")
    return satirlar


def _final_icerik_ekstra_mi(body: dict[str, Any], agreed: list[str], disagreements: list[str], user_decisions: list[str]) -> str:
    icerik = (body.get("content") or "").strip()
    if not icerik:
        return ""
    sentez = db._final_ozet_sentezle(agreed, disagreements, user_decisions).strip()
    return "" if icerik == sentez else icerik


def _koltuklar(gorunum: dict[str, Any]) -> list[str]:
    seats = gorunum.get("seats")
    if isinstance(seats, (list, tuple)) and len(seats) == 2:
        return [str(seats[0]), str(seats[1])]
    return list(db.VARSAYILAN_KOLTUKLAR)


def _onerileri_sirala(
    mesajlar: list[dict[str, Any]],
    koltuklar: list[str],
) -> list[dict[str, Any]]:
    sira = {ad: i for i, ad in enumerate(koltuklar)}
    oneriler = [m for m in mesajlar if m.get("kind") == "proposal"]
    return sorted(oneriler, key=lambda m: sira.get(m.get("from", ""), len(koltuklar)))


def _tarih_kisa(zaman: str | None) -> str:
    if not zaman:
        return ""
    return zaman[:10] if len(zaman) >= 10 else zaman


def disa_aktar_json(gorunum: dict[str, Any]) -> str:
    """Tartışma görünümünü okunabilir JSON olarak döndürür."""
    return json.dumps(gorunum, ensure_ascii=False, indent=2) + "\n"


def disa_aktar_md(gorunum: dict[str, Any]) -> str:
    """Tartışmayı yapılandırılmış Markdown dokümanı olarak döndürür."""
    did = gorunum.get("id", "")
    konu = gorunum.get("topic", "")
    durum = gorunum.get("status", "")
    duraklatildi = bool(gorunum.get("paused"))
    sablon = gorunum.get("template") or ""
    baglam = (gorunum.get("context") or "").strip()
    dosyalar = list(gorunum.get("context_files") or [])
    karar_notu = (gorunum.get("decision_note") or "").strip()
    karar_zamani = gorunum.get("decision_at")
    koltuklar = _koltuklar(gorunum)
    mesajlar: list[dict[str, Any]] = list(gorunum.get("messages") or [])

    satirlar: list[str] = [f"# Debate #{did}: {konu}", ""]

    # Meta bilgiler
    durum_metni = f"{durum} (paused)" if duraklatildi else str(durum)
    satirlar.append(f"- **Status:** {durum_metni}")
    satirlar.append(f"- **Seats:** {koltuklar[0]} vs {koltuklar[1]}")
    if gorunum.get("created_at"):
        satirlar.append(f"- **Created:** {gorunum['created_at']}")
    if gorunum.get("max_rounds") is not None:
        satirlar.append(f"- **Max rounds:** {gorunum['max_rounds']}")
    if sablon:
        satirlar.append(f"- **Template:** {_sablon_etiketi(sablon)}")
    satirlar.append("")

    # Bağlam ve referans dosyalar
    if baglam or dosyalar:
        satirlar.append("## Context")
        satirlar.append("")
        if baglam:
            satirlar.append(baglam)
            satirlar.append("")
        if dosyalar:
            satirlar.append("### Referenced Files")
            satirlar.append("")
            for d in dosyalar:
                satirlar.append(f"- `{d}`")
            satirlar.append("")

    # Kısıtlar
    kisitlar = [m for m in mesajlar if m.get("kind") == "constraint"]
    if kisitlar:
        satirlar.append("## Constraints")
        satirlar.append("")
        for k in kisitlar:
            satirlar.append(f"- {k.get('body', {}).get('text', '')}")
        satirlar.append("")

    # Kör öneriler
    oneriler = _onerileri_sirala(mesajlar, koltuklar)
    if oneriler:
        satirlar.append("## Blind Proposals")
        satirlar.append("")
        for o in oneriler:
            body = o.get("body") or {}
            zaman = f", {o['created_at']}" if o.get("created_at") else ""
            satirlar.append(f"### {_gonderen_adi(o.get('from', ''))} (#{o.get('id', '')}{zaman})")
            satirlar.append("")
            satirlar.append(f"- **Proposal:** {body.get('proposal', '')}")
            satirlar.append(f"- **Assumptions:** {body.get('assumptions', '')}")
            satirlar.append(f"- **Risks:** {body.get('risks', '')}")
            satirlar.append(f"- **Falsification:** {body.get('falsification', '')}")
            kaynak_s = _kaynak_satirlari(list(body.get("sources") or []))
            if kaynak_s:
                satirlar.append("- **Sources:**")
                satirlar.extend(f"  {s}" for s in kaynak_s)
            satirlar.append("")

    # Zaman çizelgesi (öneri ve kısıt dışı tüm mesajlar)
    akis = [m for m in mesajlar if m.get("kind") not in ("proposal", "constraint")]
    if akis:
        satirlar.append("## Timeline")
        satirlar.append("")
        for m in akis:
            kind = m.get("kind", "")
            body = m.get("body") or {}
            gonderen = _gonderen_adi(m.get("from", ""))
            yanit = f" (reply to #{m['reply_to']})" if m.get("reply_to") else ""
            zaman = f" — {m['created_at']}" if m.get("created_at") else ""

            if kind == "argument":
                tutum = body.get("stance", "")
                satirlar.append(f"### #{m.get('id', '')} {gonderen} — argument ({tutum}){yanit}{zaman}")
                satirlar.append("")
                satirlar.append(body.get("content", ""))
                satirlar.append("")
                if body.get("agrees"):
                    satirlar.append("**Agrees:**")
                    satirlar.extend(_madde_satirlari(list(body["agrees"])))
                    satirlar.append("")
                if body.get("disagrees"):
                    satirlar.append("**Disagrees:**")
                    satirlar.extend(_madde_satirlari(list(body["disagrees"])))
                    satirlar.append("")
                kaynak_s = _kaynak_satirlari(list(body.get("sources") or []))
                if kaynak_s:
                    satirlar.append("**Sources:**")
                    satirlar.extend(kaynak_s)
                    satirlar.append("")
            elif kind in ("question", "objection"):
                satirlar.append(f"### #{m.get('id', '')} {gonderen} — {kind}{yanit}{zaman}")
                satirlar.append("")
                satirlar.append(body.get("text", ""))
                satirlar.append("")
            elif kind == "moderator_reply":
                satirlar.append(f"### #{m.get('id', '')} {gonderen} — moderator reply{yanit}{zaman}")
                satirlar.append("")
                satirlar.append(body.get("content", ""))
                satirlar.append("")
            elif kind == "final":
                satirlar.append(f"### #{m.get('id', '')} {gonderen} — final proposal{zaman}")
                satirlar.append("")
                satirlar.append(body.get("content", ""))
                satirlar.append("")
            elif kind == "final_response":
                sonuc = "Approved" if body.get("approve") else "Rejected"
                satirlar.append(f"### #{m.get('id', '')} {gonderen} — final response ({sonuc}){zaman}")
                satirlar.append("")
                if body.get("note"):
                    satirlar.append(body["note"])
                    satirlar.append("")

    # Final özeti
    son_final, son_yanit = _son_final_ve_yanit(mesajlar)
    if son_final is not None:
        satirlar.append("## Final Summary")
        satirlar.append("")
        oneren = _gonderen_adi(son_final.get("from", ""))
        if son_yanit is not None:
            onay = "Approved" if (son_yanit.get("body") or {}).get("approve") else "Rejected"
            satirlar.append(f"_Proposed by {oneren} (#{son_final.get('id', '')}) — {onay}._")
        else:
            satirlar.append(f"_Proposed by {oneren} (#{son_final.get('id', '')}) — Pending response._")
        satirlar.append("")

        body = son_final.get("body") or {}
        yapisal, agreed, disagreements, user_decisions = _yapisal_final(body)
        if yapisal:
            satirlar.append("### Agreed")
            satirlar.append("")
            satirlar.extend(_madde_satirlari(agreed))
            satirlar.append("")
            satirlar.append("### Disagreements")
            satirlar.append("")
            satirlar.extend(_madde_satirlari(disagreements))
            satirlar.append("")
            satirlar.append("### User Decisions")
            satirlar.append("")
            satirlar.extend(_madde_satirlari(user_decisions))
            satirlar.append("")
            ekstra = _final_icerik_ekstra_mi(body, agreed, disagreements, user_decisions)
            if ekstra:
                satirlar.append("### Notes")
                satirlar.append("")
                satirlar.append(ekstra)
                satirlar.append("")
        else:
            satirlar.append(body.get("content", ""))
            satirlar.append("")

    # Moderatör nihai karar notu
    if karar_notu:
        satirlar.append("## Moderator Final Decision")
        satirlar.append("")
        satirlar.append(karar_notu)
        if karar_zamani:
            satirlar.append("")
            satirlar.append(f"_Recorded at {karar_zamani}_")
        satirlar.append("")

    return "\n".join(satirlar).rstrip() + "\n"


def disa_aktar_adr(gorunum: dict[str, Any]) -> str:
    """Tartışmayı Architecture Decision Record (ADR) Markdown biçiminde döndürür."""
    did = gorunum.get("id", "")
    konu = gorunum.get("topic", "")
    durum = gorunum.get("status", "")
    sablon = gorunum.get("template") or ""
    baglam = (gorunum.get("context") or "").strip()
    dosyalar = list(gorunum.get("context_files") or [])
    karar_notu = (gorunum.get("decision_note") or "").strip()
    karar_zamani = gorunum.get("decision_at")
    koltuklar = _koltuklar(gorunum)
    tarih = _tarih_kisa(karar_zamani or gorunum.get("created_at"))
    mesajlar: list[dict[str, Any]] = list(gorunum.get("messages") or [])

    adr_durum = _ADR_DURUM.get(durum, durum or "Unknown")
    if karar_notu and durum == "unresolved":
        adr_durum = "Decided by Moderator (unresolved)"

    satirlar: list[str] = [f"# ADR: {konu}", ""]
    satirlar.append(f"- **Debate ID:** #{did}")
    satirlar.append(f"- **Status:** {adr_durum}")
    satirlar.append(f"- **Seats:** {koltuklar[0]} vs {koltuklar[1]}")
    if tarih:
        satirlar.append(f"- **Date:** {tarih}")
    if sablon:
        satirlar.append(f"- **Template:** {_sablon_etiketi(sablon)}")
    satirlar.append("")

    # Bağlam ve referans dosyalar
    satirlar.append("## Context")
    satirlar.append("")
    if baglam:
        satirlar.append(baglam)
        satirlar.append("")
    elif not dosyalar:
        satirlar.append("_No additional context provided._")
        satirlar.append("")
    if dosyalar:
        satirlar.append("### Referenced Files")
        satirlar.append("")
        for d in dosyalar:
            satirlar.append(f"- `{d}`")
        satirlar.append("")

    # Kısıtlar
    kisitlar = [m for m in mesajlar if m.get("kind") == "constraint"]
    if kisitlar:
        satirlar.append("## Constraints")
        satirlar.append("")
        for k in kisitlar:
            satirlar.append(f"- {k.get('body', {}).get('text', '')}")
        satirlar.append("")

    # Değerlendirilen seçenekler (Kör öneriler)
    satirlar.append("## Options Considered")
    satirlar.append("")
    oneriler = _onerileri_sirala(mesajlar, koltuklar)
    if oneriler:
        for o in oneriler:
            body = o.get("body") or {}
            satirlar.append(f"### Option — {_gonderen_adi(o.get('from', ''))}")
            satirlar.append("")
            satirlar.append(f"- **Proposal:** {body.get('proposal', '')}")
            satirlar.append(f"- **Assumptions:** {body.get('assumptions', '')}")
            satirlar.append(f"- **Risks:** {body.get('risks', '')}")
            satirlar.append(f"- **Falsification:** {body.get('falsification', '')}")
            kaynak_s = _kaynak_satirlari(list(body.get("sources") or []))
            if kaynak_s:
                satirlar.append("- **Sources:**")
                satirlar.extend(f"  {s}" for s in kaynak_s)
            satirlar.append("")
    else:
        satirlar.append("_No blind proposals recorded._")
        satirlar.append("")

    # Final özeti: 3 parçalı yapısal veya eski tek-metin final
    son_final = _gecerli_final(gorunum)
    if son_final is not None:
        _, son_yanit = _son_final_ve_yanit(mesajlar)
        body = son_final.get("body") or {}
        reddedildi = son_yanit is not None and not (son_yanit.get("body") or {}).get("approve")
        yapisal, agreed, disagreements, user_decisions = _yapisal_final(body)
        if reddedildi:
            oneren = _gonderen_adi(son_final.get("from", ""))
            red_notu = ((son_yanit.get("body") or {}).get("note") or "").strip()
            satirlar.append("## Final Proposal (Rejected)")
            satirlar.append("")
            detay = f" Reason: {red_notu}" if red_notu else ""
            satirlar.append(f"_Proposed by {oneren} (#{son_final.get('id', '')}) — Rejected.{detay}_")
            satirlar.append("")
            if yapisal:
                satirlar.append("### Proposed Agreed")
                satirlar.append("")
                satirlar.extend(_madde_satirlari(agreed))
                satirlar.append("")
                satirlar.append("### Proposed Disagreements")
                satirlar.append("")
                satirlar.extend(_madde_satirlari(disagreements))
                satirlar.append("")
                satirlar.append("### Decisions Left to User")
                satirlar.append("")
                satirlar.extend(_madde_satirlari(user_decisions))
                satirlar.append("")
                ekstra = _final_icerik_ekstra_mi(body, agreed, disagreements, user_decisions)
                if ekstra:
                    satirlar.append("### Final Summary Notes")
                    satirlar.append("")
                    satirlar.append(ekstra)
                    satirlar.append("")
            else:
                satirlar.append(body.get("content", ""))
                satirlar.append("")
        elif yapisal:
            satirlar.append("## Agreed")
            satirlar.append("")
            satirlar.extend(_madde_satirlari(agreed))
            satirlar.append("")
            satirlar.append("## Disagreements")
            satirlar.append("")
            satirlar.extend(_madde_satirlari(disagreements))
            satirlar.append("")
            satirlar.append("## Decisions Left to User")
            satirlar.append("")
            satirlar.extend(_madde_satirlari(user_decisions))
            satirlar.append("")
            ekstra = _final_icerik_ekstra_mi(body, agreed, disagreements, user_decisions)
            if ekstra:
                satirlar.append("## Final Summary Notes")
                satirlar.append("")
                satirlar.append(ekstra)
                satirlar.append("")
        else:
            satirlar.append("## Final Summary")
            satirlar.append("")
            satirlar.append(body.get("content", ""))
            satirlar.append("")
    else:
        satirlar.append("## Agreed")
        satirlar.append("")
        satirlar.append("_No final summary._")
        satirlar.append("")
        satirlar.append("## Disagreements")
        satirlar.append("")
        satirlar.append("_None recorded._")
        satirlar.append("")
        satirlar.append("## Decisions Left to User")
        satirlar.append("")
        satirlar.append("_None recorded._")
        satirlar.append("")

    # Moderatör nihai kararı
    satirlar.append("## Moderator Final Decision")
    satirlar.append("")
    if karar_notu:
        satirlar.append(karar_notu)
        if karar_zamani:
            satirlar.append("")
            satirlar.append(f"_Recorded at {karar_zamani}_")
    else:
        satirlar.append("_Pending moderator decision._")
    satirlar.append("")

    return "\n".join(satirlar).rstrip() + "\n"


def disa_aktar(gorunum: dict[str, Any], bicim: str = "md") -> str:
    """Verilen biçimde (`md`, `json`, `adr`) tartışmayı dışa aktarır."""
    if bicim == "md":
        return disa_aktar_md(gorunum)
    if bicim == "json":
        return disa_aktar_json(gorunum)
    if bicim == "adr":
        return disa_aktar_adr(gorunum)
    raise db.MasaHatasi(f"Unsupported export format: {bicim}. Choose from: {', '.join(BICIMLER)}.")
