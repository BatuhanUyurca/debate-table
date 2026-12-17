"""SEP-1865 MCP App (`modelcontextprotocol/ext-apps`) kaydı ve tek-dosya HTML paketleyici.

Debate Table arayüzünü Antigravity (inline, side pane `aux_pane`, sidebar `global`) ve
Claude Desktop / web içinde harici HTTP sunucusu olmadan yerel olarak sunar.
"""

from __future__ import annotations

from collections.abc import Callable
from importlib import metadata
from importlib.resources import files
import json
import os
from pathlib import Path
import re
import sqlite3
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.types import CallToolResult, TextContent

from . import db, export

APP_URI = "ui://debate-table/app.html"
APP_MIME = "text/html;profile=mcp-app"

_KAYNAK_META: dict[str, Any] = {
    "ui": {"prefersBorder": False, "permissions": {"clipboardWrite": {}}}
}
_GIRIS_META: dict[str, Any] = {
    "ui": {"resourceUri": APP_URI},
    "com.google.antigravity/ui": {
        "entrypoints": [
            {"type": "aux_pane", "title": "Debate Table"},
            {"type": "global", "title": "Debate Table"},
        ]
    },
}
_APP_GIZLI_META: dict[str, Any] = {"ui": {"visibility": ["app"]}}

_STIL_ETIKET = '<link rel="stylesheet" href="/style.css">'
_BETIK_ETIKET = '<script src="/app.js" defer></script>'
_EYLEMLER = ("pause", "resume", "close", "delete")


def _guvenli_gom(metin: str, kapatma_etiketi: str) -> str:
    """Satır içi `<style>` veya `<script>` içinde kapatma etiketini güvenli biçimde kaçar."""
    return re.sub(
        rf"</{kapatma_etiketi}",
        rf"<\/{kapatma_etiketi}",
        metin,
        flags=re.IGNORECASE,
    )


def _paket_surumu() -> str:
    try:
        return metadata.version("debate-table")
    except metadata.PackageNotFoundError:
        return "0.0.0"


def _paket_metni_oku(ad: str, *, zorunlu: bool = True) -> str:
    kaynak = files("masa") / "web" / ad
    try:
        return kaynak.read_text(encoding="utf-8")
    except FileNotFoundError:
        if zorunlu:
            raise
        return ""


def mcp_app_html() -> str:
    """Tek dosyada kendi kendine yeten MCP App HTML belgesini üretir."""
    ozel_yol = os.environ.get("DEBATE_APP_HTML", "").strip()
    if ozel_yol:
        dosya = Path(ozel_yol)
        if dosya.is_file():
            return dosya.read_text(encoding="utf-8")

    html = _paket_metni_oku("index.html")
    css = _guvenli_gom(_paket_metni_oku("style.css"), "style")
    kopru_js = _guvenli_gom(_paket_metni_oku("mcp_bridge.js", zorunlu=False), "script")
    uygulama_js = _guvenli_gom(_paket_metni_oku("app.js"), "script")

    html = html.replace(_STIL_ETIKET, f"<style>\n{css}\n</style>", 1)
    html = html.replace(_BETIK_ETIKET, "", 1)

    betik_bloklari: list[str] = []
    if kopru_js.strip():
        surum_satiri = _guvenli_gom(
            f"window.__MASA_VERSION__ = {json.dumps(_paket_surumu())};",
            "script",
        )
        betik_bloklari.append(f"<script>\n{surum_satiri}\n{kopru_js}\n</script>")
    betik_bloklari.append(f"<script>\n{uygulama_js}\n</script>")
    gomulu_betikler = "\n".join(betik_bloklari)

    if "</body>" in html:
        html = html.replace("</body>", f"{gomulu_betikler}\n</body>", 1)
    else:
        html = f"{html}\n{gomulu_betikler}\n"
    return html


def _app_sonuc(veri: dict[str, Any], *, ozet: str | None = None) -> CallToolResult:
    metin = ozet if ozet is not None else json.dumps(veri, ensure_ascii=False)
    return CallToolResult(
        content=[TextContent(type="text", text=metin)],
        structured_content=veri,
    )


def _app_calistir(is_: Callable[[], dict[str, Any]]) -> CallToolResult:
    try:
        return _app_sonuc({"ok": True, **is_()})
    except (db.MasaHatasi, sqlite3.Error, OSError, ValueError, TypeError) as e:
        return _app_sonuc({"ok": False, "error": str(e)})


# Claude Code gibi panel çizmeyen host'larda model "açtım" demesin; kullanıcıyı `debate ui`'ye yönlendirsin.
PANEL_NOTU = (
    "The interactive panel appears only in hosts that render MCP Apps (for example a Claude Desktop chat "
    "or Antigravity); it does not appear in Claude Code. Do not tell the user it opened unless they see it; "
    "otherwise suggest running `debate ui` in a terminal."
)


def open_debate_table(debate_id: int | None = None) -> CallToolResult:
    """Open the interactive Debate Table panel (Antigravity side pane / global view & Claude Desktop)."""
    tartismalar: list[dict[str, Any]] = []
    sablonlar = db.TARTISMA_SABLONLARI
    try:
        tartismalar = db.tartismalar()
        secili_id: int | None = None
        tartisma: dict[str, Any] | None = None

        if debate_id is not None:
            tartisma = db.kullanici_gorunumu(debate_id)
            secili_id = debate_id
        elif tartismalar:
            secili_id = tartismalar[0]["id"]
            tartisma = db.kullanici_gorunumu(secili_id)

        if tartisma is not None:
            ozet = (
                f"Debate Table: {len(tartismalar)} debates. "
                f"Selected #{secili_id}: {tartisma['topic']} [{tartisma['status']}]. {PANEL_NOTU}"
            )
            # Kör turda karşı öneri/moderatör yanıtı modelin görebileceği structured_content'e sızmasın.
            # Panel tam görünümü app-only `app_get_debate` ile çeker.
            if tartisma["status"] == "blind":
                tartisma = {
                    **tartisma,
                    "messages": [
                        m for m in tartisma["messages"] if m.get("kind") not in db.KOR_GIZLI
                    ],
                }
        else:
            ozet = f"Debate Table: 0 debates. {PANEL_NOTU}"

        return _app_sonuc(
            {
                "ok": True,
                "debates": tartismalar,
                "templates": sablonlar,
                "selected_id": secili_id,
                "debate": tartisma,
                "note": PANEL_NOTU,
            },
            ozet=ozet,
        )
    except (db.MasaHatasi, sqlite3.Error, OSError, ValueError, TypeError) as e:
        return _app_sonuc(
            {
                "ok": False,
                "error": str(e),
                "debates": tartismalar,
                "templates": sablonlar,
                "selected_id": None,
                "debate": None,
            },
            ozet=f"Debate Table error: {e}",
        )


def app_list_debates() -> CallToolResult:
    """List all debates and available templates for the Debate Table MCP App."""
    return _app_calistir(
        lambda: {"debates": db.tartismalar(), "templates": db.TARTISMA_SABLONLARI}
    )


def app_get_debate(debate_id: int) -> CallToolResult:
    """Fetch the full moderator view of a single debate for the Debate Table MCP App."""
    return _app_calistir(lambda: {"debate": db.kullanici_gorunumu(debate_id)})


def app_create_debate(
    topic: str,
    max_rounds: int = db.VARSAYILAN_TUR,
    step_mode: bool = False,
    seats: list[str] | None = None,
    context: str = "",
    context_files: list[str] | None = None,
    template: str = "",
    constraints: list[str] | None = None,
) -> CallToolResult:
    """Create a new debate from the Debate Table MCP App."""
    return _app_calistir(
        lambda: {
            "id": db.tartisma_ac(
                topic,
                max_rounds,
                step_mode,
                seats=seats,
                context=context,
                context_files=context_files,
                template=template,
                constraints=constraints,
            )
        }
    )


def app_moderator_write(
    debate_id: int,
    kind: str,
    text: str,
    reply_to: int | None = None,
) -> CallToolResult:
    """Post a moderator question, objection, or constraint from the Debate Table MCP App."""
    return _app_calistir(
        lambda: {"id": db.moderator_yaz(debate_id, kind, text, reply_to)}
    )


def app_debate_action(debate_id: int, action: str) -> CallToolResult:
    """Perform a lifecycle action (pause, resume, close, delete) on a debate from the MCP App."""

    def _uygula() -> dict[str, Any]:
        if action == "pause":
            db.duraklat(debate_id, True)
        elif action == "resume":
            db.duraklat(debate_id, False)
        elif action == "close":
            db.kapat(debate_id)
        elif action == "delete":
            db.sil(debate_id)
        else:
            raise db.MasaHatasi(f"action must be one of: {', '.join(_EYLEMLER)}")
        return {}

    return _app_calistir(_uygula)


def app_save_decision(debate_id: int, note: str) -> CallToolResult:
    """Save or clear the moderator's final decision note for a finished debate."""
    return _app_calistir(lambda: db.karar_notu_yaz(debate_id, note))


def app_export_debate(debate_id: int, format: str = "adr") -> CallToolResult:
    """Export a debate as Markdown (`md`), JSON (`json`), or ADR (`adr`)."""

    def _aktar() -> dict[str, Any]:
        gorunum = db.kullanici_gorunumu(debate_id)
        icerik = export.disa_aktar(gorunum, format)
        return {"format": format, "content": icerik}

    return _app_calistir(_aktar)


def mcp_app_kaydet(sunucu: MCPServer) -> None:
    """Debate Table MCP App kaynağını ve araçlarını verilen MCPServer örneğine kaydeder."""
    sunucu.resource(
        APP_URI,
        name="debate_table_app",
        title="Debate Table",
        description="Interactive Debate Table UI (SEP-1865 MCP App).",
        mime_type=APP_MIME,
        meta=_KAYNAK_META,
    )(mcp_app_html)

    sunucu.add_tool(open_debate_table, meta=_GIRIS_META)

    for arac in (
        app_list_debates,
        app_get_debate,
        app_create_debate,
        app_moderator_write,
        app_debate_action,
        app_save_decision,
        app_export_debate,
    ):
        sunucu.add_tool(arac, meta=_APP_GIZLI_META)
