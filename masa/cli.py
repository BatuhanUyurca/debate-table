"""`debate` komutu.

Ajanlar için:   debate wait [id] [--after N]   debate history [id]
Kullanıcı için: debate ui | debate open "topic" [--seats a,b] [--context ...] [--file ...] [--template ...] [--constraint ...]
                debate intervene [id] question|objection|constraint "text" [--reply-to N]
                debate pause|resume|close [id] | debate delete id | debate active | debate list
                debate export id [--format md|json|adr] [-o path] | debate doctor | debate --version
                debate setup [claude|antigravity|codex|copilot] [--allow]

`debate wait` arka planda çalıştırılmak içindir: sıra gelince ya da moderatör yazınca JSON basıp
sonlanır, ajanı uyandırır. Beklerken token harcanmaz.
"""

from __future__ import annotations

import argparse
from collections.abc import Callable
from importlib import metadata, util as importlib_util
import json
import math
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import tomllib
from typing import Any

from . import db, export


def _yazdir(veri) -> None:
    print(json.dumps(veri, ensure_ascii=False, indent=1))


def _surum() -> str:
    try:
        return metadata.version("debate-table")
    except metadata.PackageNotFoundError:
        return "0.0.0"


def _kimlik(arg: str | None) -> str:
    kimlik = arg if arg is not None else os.environ.get("DEBATE_IDENTITY")
    if not kimlik or not kimlik.strip():
        raise db.MasaHatasi("No identity: pass --identity <seat> or set DEBATE_IDENTITY.")
    return db.kimlik_dogrula(kimlik)


def _koltuk_ayristir(deger: str | None) -> tuple[str, str] | None:
    if deger is None:
        return None
    parcalar = [p.strip() for p in deger.split(",")]
    return db.koltuklari_dogrula(parcalar)


def _id(arg: int | None) -> int:
    if arg is not None:
        return arg
    aktif = db.aktif_tartismalar()
    if not aktif:
        raise db.MasaHatasi("No active debate.")
    if len(aktif) > 1:
        liste = "; ".join(f"#{d['id']} {d['topic'][:50]}" for d in aktif)
        raise db.MasaHatasi(f"Several active debates ({liste}). Pass the debate id.")
    return aktif[0]["id"]


def _gecmis_zenginlestir(veri: dict[str, Any]) -> dict[str, Any]:
    sablon = veri.get("template") or ""
    rehber = (
        db.TARTISMA_SABLONLARI[sablon]["guidance"]
        if sablon in db.TARTISMA_SABLONLARI
        else ""
    )
    return {
        **veri,
        "debate_template": sablon,
        "debate_template_guidance": rehber,
    }


def _liste_bicimle(tartismalar: list[dict[str, Any]]) -> str:
    if not tartismalar:
        return "No debates found."
    satirlar: list[str] = []
    for t in tartismalar:
        durum = t["status"]
        if t.get("paused"):
            durum = f"{durum} (paused)"
        koltuklar = tuple(t.get("seats") or db.VARSAYILAN_KOLTUKLAR)
        koltuk_etiket = (
            f"  [{koltuklar[0]} vs {koltuklar[1]}]"
            if koltuklar != db.VARSAYILAN_KOLTUKLAR
            else ""
        )
        sablon = f"  [{t['template']}]" if t.get("template") else ""
        satirlar.append(f"#{t['id']}  {durum}{koltuk_etiket}{sablon}  {t['topic']}")
    return "\n".join(satirlar)


def _en_yakin_dizin(yol: Path) -> Path | None:
    dizin = yol.parent
    while True:
        if dizin.exists():
            return dizin
        ust = dizin.parent
        if ust == dizin:
            return None
        dizin = ust


def _json_oku(yol: Path) -> dict[str, Any]:
    """Nesne olmayan ya da okunamayan ayar dosyası ValueError/OSError verir."""
    veri = json.loads(yol.read_text(encoding="utf-8-sig"))
    if not isinstance(veri, dict):
        raise ValueError("expected a JSON object")
    return veri


def _toml_oku(yol: Path) -> dict[str, Any]:
    """Okunamayan ya da geçersiz TOML ayar dosyası ValueError/OSError verir."""
    veri = tomllib.loads(yol.read_text(encoding="utf-8-sig"))
    if not isinstance(veri, dict):
        raise ValueError("expected a TOML table")
    return veri


def _ortam_acik(env: dict[str, Any], anahtar: str) -> bool:
    """Ortam değişkeni değerinin açık (1/true/yes) olup olmadığını kontrol eder."""
    deger = env.get(anahtar)
    if isinstance(deger, bool):
        return deger
    if isinstance(deger, int):
        return deger == 1
    return isinstance(deger, str) and deger.strip().lower() in ("1", "true", "yes")


def _arac_listesi_sinirli(araclar: Any) -> bool:
    """Copilot CLI `tools` alanının joker (`*`) içermeyen bir izin listesi olup olmadığını döner."""
    if not isinstance(araclar, list) or not araclar:
        return False
    elemanlar = [x.strip() for x in araclar if isinstance(x, str) and x.strip()]
    return bool(elemanlar) and "*" not in elemanlar


def _alt_nesne(veri: Any, *anahtarlar: str) -> dict[str, Any]:
    for a in anahtarlar:
        veri = veri.get(a) if isinstance(veri, dict) else None
    return veri if isinstance(veri, dict) else {}


def _yol_sade(yol: str) -> str:
    """Mutlak yolu karşılaştırma için sadeleştirir. `~` ve `/**` açılmaz: sandbox mutlak yol ya da `*` ister."""
    yol = yol.strip().replace("\\", "/").lower()
    if yol[1:2] == ":":
        yol = yol[2:]
    return yol.rstrip("/") or yol[:1]


def _yazma_izni_var(izinler: list[str], klasor: Path) -> bool:
    hedef = _yol_sade(str(klasor))
    for kural in izinler:
        if kural == "write_file(*)":
            return True
        if kural.startswith("write_file(") and kural.endswith(")"):
            izinli = _yol_sade(kural[len("write_file("):-1])
            if izinli == "/":
                return True
            if izinli and (hedef == izinli or hedef.startswith(izinli + "/")):
                return True
    return False


def _komut_izni_var(izinler: list[str], komut: str) -> bool:
    """Belgelere göre kural düz önektir (Windows'ta tam satır) ya da regex'tir; `debate wait*` eşleşmez."""
    ornekler = (komut, f"{komut} 1 --identity gemini")
    for kural in izinler:
        if kural == "command(*)":
            return True
        if not (kural.startswith("command(") and kural.endswith(")")):
            continue
        ic = kural[len("command("):-1]
        if ic.startswith("regex:"):
            desen = ic[len("regex:"):]
            try:
                if all(re.fullmatch(desen, ornek) for ornek in ornekler):
                    return True
            except re.error:
                continue
        elif sys.platform != "win32":
            if all(ornek == ic or ornek.startswith(ic + " ") for ornek in ornekler):
                return True
    return False


def _mcp_izni_var(izinler: list[str], arac: str) -> bool:
    return any(k in izinler for k in ("mcp(*)", "mcp(debate-table/*)", f"mcp(debate-table/{arac})"))


def _eski_app_ayari(ekle: Callable[[str, str, str], None], ad: str, env: dict[str, Any], yol: Path) -> None:
    """Eski DEBATE_DISABLE_APP artık etkisiz; hata değil, kaldırılabileceğini söyler."""
    if _ortam_acik(env, "DEBATE_DISABLE_APP"):
        ekle("INFO", ad, f"DEBATE_DISABLE_APP is no longer needed (the panel is off by default); you can remove it from {yol}")


def _panel_denetle(ekle: Callable[[str, str, str], None], ad: str, env: dict[str, Any], yol: Path) -> None:
    """MCP App panelinin (open_debate_table) açık olup olmadığını bildirir."""
    if _ortam_acik(env, "DEBATE_ENABLE_APP"):
        ekle("OK", ad, "DEBATE_ENABLE_APP=1 is set (open_debate_table panel enabled)")
    else:
        ekle("INFO", ad, f"off (open_debate_table not registered); to use the panel, set DEBATE_ENABLE_APP=1 in {yol}")
    _eski_app_ayari(ekle, ad, env, yol)


def _ayar_klasoru(istemci: str) -> Path:
    """İstemcinin ayar klasörü; istemcinin kendi ortam değişkeni varsayılanı değiştirir."""
    degisken, varsayilan = {
        "claude": ("CLAUDE_CONFIG_DIR", ".claude"),
        "antigravity": ("", ".gemini"),
        "codex": ("CODEX_HOME", ".codex"),
        "copilot": ("COPILOT_HOME", ".copilot"),
    }[istemci]
    ozel = os.environ.get(degisken) if degisken else None
    return Path(ozel) if ozel else Path.home() / varsayilan


def _antigravity_ayarlari() -> list[tuple[Path, tuple[str, ...], tuple[str, ...]]]:
    """(dosya, ayar kökü, izin yolu): uygulama ve CLI ayrı dosya kullanır."""
    gemini = _ayar_klasoru("antigravity")
    return [
        (gemini / "config" / "config.json", ("userSettings",), ("userSettings", "globalPermissionGrants")),
        (gemini / "antigravity-cli" / "settings.json", (), ("permissions",)),
    ]


def _izin_listesi(veri: dict[str, Any], izin_yolu: tuple[str, ...]) -> list[str]:
    ham = _alt_nesne(veri, *izin_yolu).get("allow")
    return [x for x in ham if isinstance(x, str)] if isinstance(ham, list) else []


def _antigravity_eksikleri(veri: dict[str, Any], kok: tuple[str, ...], izin_yolu: tuple[str, ...]) -> list[str]:
    """Tartışma için gereken ama ayarda bulunmayan izin kuralları."""
    izinler = _izin_listesi(veri, izin_yolu)
    # `.*` olsaydı `debate wait 5; <başka komut>` satırına da izin verirdi.
    eksik = [f"command(regex:{k}( [A-Za-z0-9 _-]*)?)" for k in ("debate wait", "debate history") if not _komut_izni_var(izinler, k)]
    # Ajanın yapabildiği her eylem aynı adlı bir MCP aracıdır.
    eksik += [f"mcp(debate-table/{arac})" for arac in db.SABLONLAR if not _mcp_izni_var(izinler, arac)]
    klasor = db.db_yolu().resolve().parent
    if _alt_nesne(veri, *kok).get("enableTerminalSandbox") is True and not _yazma_izni_var(izinler, klasor):
        eksik.append(f"write_file({klasor.as_posix()})")
    return eksik


def _antigravity_denetle(ekle: Callable[[str, str, str], None]) -> None:
    """Antigravity MCP kaydı, komut izinleri ve terminal sandbox ayarlarını denetler."""
    mcp_yolu = _ayar_klasoru("antigravity") / "config" / "mcp_config.json"
    ayarlar = _antigravity_ayarlari()
    if not mcp_yolu.exists() and not any(yol.exists() for yol, _, _ in ayarlar):
        ekle("INFO", "Antigravity", "not found (skipped)")
        return
    kur_komutu = "debate setup antigravity"
    ekle_komutu = "agy mcp add --env DEBATE_IDENTITY=gemini debate-table <path to debate-mcp>"
    try:
        kayit = _alt_nesne(_json_oku(mcp_yolu), "mcpServers", "debate-table") if mcp_yolu.exists() else {}
        if not kayit:
            ekle("WARN", "Antigravity MCP", f"debate-table is not configured\n       Fix: {kur_komutu}")
        elif kayit.get("disabled"):
            ekle("WARN", "Antigravity MCP", f"debate-table is disabled\n       Fix: enable it in {mcp_yolu}")
        elif not shutil.which(str(kayit.get("command") or "")):
            ekle("WARN", "Antigravity MCP", f"command not found: {kayit.get('command')}\n       Fix: {ekle_komutu}")
        else:
            kimlik = db.kimlik_dogrula(str(_alt_nesne(kayit, "env").get("DEBATE_IDENTITY") or ""))
            ekle("OK", "Antigravity MCP", f"debate-table configured as {kimlik}")
            _panel_denetle(ekle, "Antigravity panel", _alt_nesne(kayit, "env"), mcp_yolu)
    except db.MasaHatasi as e:
        ekle("WARN", "Antigravity MCP", f"DEBATE_IDENTITY: {e}\n       Fix: set it in {mcp_yolu}")
    except (OSError, ValueError) as e:
        ekle("WARN", "Antigravity MCP", f"cannot read {mcp_yolu}: {e}")

    # Antigravity: komut izinleri ve terminal sandbox'ı (uygulama ve CLI ayrı dosya kullanır)
    klasor = db.db_yolu().resolve().parent
    for yol, kok, izin_yolu in ayarlar:
        if not yol.exists():
            continue
        ad = "Antigravity app" if yol.name == "config.json" else "Antigravity CLI"
        try:
            veri = _json_oku(yol)
        except (OSError, ValueError) as e:
            ekle("WARN", ad, f"cannot read {yol}: {e}")
            continue
        eksik = _antigravity_eksikleri(veri, kok, izin_yolu)
        if any(k.startswith("write_file(") for k in eksik):
            ekle("WARN", f"{ad} sandbox", f"terminal sandbox is on and may block {klasor} (\"unable to open database file\")")
        if eksik:
            anahtar = ".".join((*izin_yolu, "allow"))
            ekle("WARN", f"{ad} permissions", f"missing allow rules; the agent may ask for approval or fail\n"
                 f"       Fix: debate setup antigravity --allow, or add to {anahtar} in {yol}:" + "".join(f"\n         {x}" for x in eksik))
        else:
            ekle("OK", f"{ad} permissions", "debate commands and MCP tools allowed")


def _copilot_beceri_yolu() -> Path:
    return _ayar_klasoru("copilot") / "skills" / "debate-table" / "SKILL.md"


def _copilot_denetle(ekle: Callable[[str, str, str], None]) -> None:
    """GitHub Copilot CLI MCP yapılandırmasını (~/.copilot/mcp-config.json) denetler."""
    copilot_yolu = _ayar_klasoru("copilot") / "mcp-config.json"
    if not copilot_yolu.exists():
        ekle("INFO", "Copilot CLI", "not found (skipped)")
        return
    try:
        veri = _json_oku(copilot_yolu)
    except (OSError, ValueError) as e:
        ekle("WARN", "Copilot CLI MCP", f"cannot read {copilot_yolu}: {e}")
        return

    kayit = _alt_nesne(veri, "mcpServers", "debate-table")
    if not kayit:
        ekle("INFO", "Copilot CLI", "debate-table not configured (skipped)")
        return

    env = _alt_nesne(kayit, "env")
    try:
        if kayit.get("disabled"):
            ekle("WARN", "Copilot CLI MCP", f"debate-table is disabled\n       Fix: enable it in {copilot_yolu}")
        elif not shutil.which(str(kayit.get("command") or "")):
            ekle("WARN", "Copilot CLI MCP", f"command not found: {kayit.get('command')}\n       Fix: check command in {copilot_yolu}")
        else:
            kimlik = db.kimlik_dogrula(str(env.get("DEBATE_IDENTITY") or ""))
            ekle("OK", "Copilot CLI MCP", f"debate-table configured as {kimlik}")
    except db.MasaHatasi as e:
        ekle("WARN", "Copilot CLI MCP", f"DEBATE_IDENTITY: {e}\n       Fix: set it in {copilot_yolu}")

    app_acik = _ortam_acik(env, "DEBATE_ENABLE_APP")
    if app_acik and not _arac_listesi_sinirli(kayit.get("tools")):
        ekle(
            "WARN",
            "Copilot CLI tools",
            "DEBATE_ENABLE_APP=1 is set without a tools allowlist; Copilot CLI will expose app_* tools\n"
            f"       Fix: remove DEBATE_ENABLE_APP or restrict tools in {copilot_yolu}",
        )
    else:
        neden = "tools allowlist" if app_acik else "panel off by default"
        ekle("OK", "Copilot CLI tools", f"app_* tools hidden ({neden})")
    _eski_app_ayari(ekle, "Copilot CLI", env, copilot_yolu)

    if _ortam_acik(env, "DEBATE_MCP_WAIT"):
        ekle("OK", "Copilot CLI wait", "DEBATE_MCP_WAIT=1 enabled (no shell(debate:*) needed)")
        zaman_asimi = kayit.get("timeout")
        gecerli_zaman_asimi = (
            isinstance(zaman_asimi, (int, float))
            and not isinstance(zaman_asimi, bool)
            and zaman_asimi >= 600000
        )
        if not gecerli_zaman_asimi:
            mevcut = "not set" if zaman_asimi is None else f"{zaman_asimi}"
            ekle(
                "WARN",
                "Copilot CLI timeout",
                f"timeout is {mevcut} (needs >= 600000 ms for 540s wait_for_turn)\n"
                f'       Fix: set "timeout": 600000 under mcpServers.debate-table in {copilot_yolu}',
            )
        else:
            ekle("OK", "Copilot CLI timeout", f"timeout={zaman_asimi} ms")
        beceri_yolu = _copilot_beceri_yolu()
        if beceri_yolu.exists():
            ekle("OK", "Copilot CLI skill", f"zero-flag skill installed ({beceri_yolu})")
        else:
            ekle(
                "INFO",
                "Copilot CLI flags",
                "pass --allow-all-mcp-server-instructions, or run debate setup copilot to add "
                f"a personal skill at {beceri_yolu} and use plain `copilot` without flags",
            )
    else:
        ekle(
            "INFO",
            "Copilot CLI flags",
            "pass --allow-all-mcp-server-instructions (MCP instructions are off by default) "
            "and allow shell(debate:*) (shell(debate wait:*) does not match); "
            "or set DEBATE_MCP_WAIT=1 with timeout=600000 and a skill for zero-flag `copilot`",
        )


def _codex_denetle(ekle: Callable[[str, str, str], None]) -> None:
    """OpenAI Codex CLI MCP yapılandırmasını (~/.codex/config.toml) denetler."""
    codex_yolu = _ayar_klasoru("codex") / "config.toml"
    if not codex_yolu.exists():
        ekle("INFO", "Codex CLI", "not found (skipped)")
        return
    try:
        veri = _toml_oku(codex_yolu)
    except (OSError, ValueError) as e:
        ekle("WARN", "Codex CLI MCP", f"cannot read {codex_yolu}: {e}")
        return

    kayit = _alt_nesne(veri, "mcp_servers", "debate-table")
    if not kayit:
        ekle("INFO", "Codex CLI", "debate-table not configured (skipped)")
        return

    env = _alt_nesne(kayit, "env")
    try:
        if kayit.get("enabled") is False or kayit.get("disabled") is True:
            ekle("WARN", "Codex CLI MCP", f"debate-table is disabled\n       Fix: enable it in {codex_yolu}")
        elif not shutil.which(str(kayit.get("command") or "")):
            ekle("WARN", "Codex CLI MCP", f"command not found: {kayit.get('command')}\n       Fix: check command in {codex_yolu}")
        else:
            kimlik = db.kimlik_dogrula(str(env.get("DEBATE_IDENTITY") or ""))
            ekle("OK", "Codex CLI MCP", f"debate-table configured as {kimlik}")
    except db.MasaHatasi as e:
        ekle("WARN", "Codex CLI MCP", f"DEBATE_IDENTITY: {e}\n       Fix: set it in {codex_yolu}")

    if _ortam_acik(env, "DEBATE_MCP_WAIT"):
        ekle("OK", "Codex CLI wait", "DEBATE_MCP_WAIT=1 enabled")
    else:
        ekle(
            "WARN",
            "Codex CLI wait",
            "DEBATE_MCP_WAIT=1 is not set (Codex CLI blocks shell debate commands in sandbox)\n"
            f'       Fix: set DEBATE_MCP_WAIT = "1" under [mcp_servers.debate-table.env] in {codex_yolu}',
        )

    zaman_asimi = kayit.get("tool_timeout_sec")
    if isinstance(zaman_asimi, (int, float)) and not isinstance(zaman_asimi, bool) and zaman_asimi >= 600:
        ekle("OK", "Codex CLI timeout", f"tool_timeout_sec={zaman_asimi}")
    elif zaman_asimi is None:
        ekle(
            "WARN",
            "Codex CLI timeout",
            "tool_timeout_sec is not set (requires >= 600 for wait_for_turn)\n"
            f"       Fix: set tool_timeout_sec = 600 under [mcp_servers.debate-table] in {codex_yolu}",
        )
    else:
        ekle(
            "WARN",
            "Codex CLI timeout",
            f"tool_timeout_sec={zaman_asimi!r} is below 600 (wait_for_turn may time out)\n"
            f"       Fix: set tool_timeout_sec = 600 under [mcp_servers.debate-table] in {codex_yolu}",
        )

    _panel_denetle(ekle, "Codex panel", env, codex_yolu)


def _ajan_denetle(ekle: Callable[[str, str, str], None]) -> None:
    """Ajanların kurulumunu denetler. Yalnızca okur, hiçbir ayarı değiştirmez."""
    # Claude Code eklentisi
    eklentiler = _ayar_klasoru("claude") / "plugins" / "installed_plugins.json"
    if not eklentiler.exists():
        ekle("INFO", "Claude Code", "no plugins found (skipped)")
    else:
        try:
            kurulu = _alt_nesne(_json_oku(eklentiler), "plugins")
            if any(ad.startswith("debate-table@") for ad in kurulu):
                ekle("OK", "Claude Code", "debate-table plugin installed")
                # Eklenti komutu çıplak adla çağırır; Claude'un PATH'i bu terminalden farklı olabilir, o yüzden yalnızca uyarı.
                if not shutil.which("debate-mcp"):
                    ekle("WARN", "Claude Code MCP", "debate-mcp is not on PATH, so the plugin cannot start it\n"
                         "       Fix: uv tool update-shell, then restart your terminal and Claude Code")
            else:
                ekle("WARN", "Claude Code", "debate-table plugin not installed\n"
                     "       Fix: claude plugin marketplace add BatuhanUyurca/debate-table\n"
                     "            claude plugin install debate-table@debate-table")
        except (OSError, ValueError) as e:
            ekle("WARN", "Claude Code", f"cannot read {eklentiler}: {e}")

    _antigravity_denetle(ekle)
    _copilot_denetle(ekle)
    _codex_denetle(ekle)


def doktor() -> tuple[bool, str]:
    """Çalışma ortamını, veritabanını ve bağımlılıkları denetler."""
    satirlar: list[str] = ["Debate Table Doctor", ""]
    saglikli = True

    def ekle(seviye: str, ad: str, detay: str) -> None:
        nonlocal saglikli
        if seviye == "FAIL":
            saglikli = False
        satirlar.append(f"[{seviye}] {ad}: {detay}")

    # 1. Python sürümü
    py_surum = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    if sys.version_info >= (3, 11):
        ekle("OK", "Python", py_surum)
    else:
        ekle("FAIL", "Python", f"{py_surum} (requires >= 3.11)")

    # 2. Paket sürümü
    try:
        paket_surum = metadata.version("debate-table")
        ekle("OK", "Package", f"debate-table {paket_surum}")
    except metadata.PackageNotFoundError:
        ekle("WARN", "Package", "debate-table metadata not found (fallback 0.0.0)")

    # 3. Veritabanı yolu ve okuma/yazma erişimi + 4. SQLite şema user_version
    env_db = os.environ.get("DEBATE_DB")
    yol = db.db_yolu()
    kaynak = "DEBATE_DB" if env_db else "default"
    if yol.exists():
        if yol.is_dir():
            ekle("FAIL", "Database", f"{yol} ({kaynak}) is a directory, not a file")
            ekle("FAIL", "SQLite schema", "cannot inspect schema")
        else:
            conn: sqlite3.Connection | None = None
            sema: int | None = None
            try:
                conn = sqlite3.connect(yol, timeout=2.0)
                sema = conn.execute("PRAGMA user_version").fetchone()[0]
                conn.execute("BEGIN IMMEDIATE")
                conn.execute("ROLLBACK")
                ekle("OK", "Database", f"{yol} ({kaynak}, readable & writable)")
                if sema == db.SEMA_SURUMU:
                    ekle("OK", "SQLite schema", f"user_version={sema} (current)")
                elif 0 < sema < db.SEMA_SURUMU:
                    ekle("WARN", "SQLite schema", f"user_version={sema} (will migrate to {db.SEMA_SURUMU} on next read or write)")
                elif sema == 0:
                    ekle("WARN", "SQLite schema", f"user_version=0 (uninitialized; expected {db.SEMA_SURUMU})")
                else:
                    ekle("FAIL", "SQLite schema", f"user_version={sema} (newer than supported {db.SEMA_SURUMU})")
            except (sqlite3.Error, OSError) as e:
                ekle("FAIL", "Database", f"{yol} ({kaynak}) not accessible: {e}")
                if sema is None:
                    ekle("FAIL", "SQLite schema", f"cannot read user_version: {e}")
                elif sema == db.SEMA_SURUMU:
                    ekle("OK", "SQLite schema", f"user_version={sema} (current)")
                elif 0 < sema < db.SEMA_SURUMU:
                    ekle("WARN", "SQLite schema", f"user_version={sema} (will migrate to {db.SEMA_SURUMU} on next read or write)")
                elif sema == 0:
                    ekle("WARN", "SQLite schema", f"user_version=0 (uninitialized; expected {db.SEMA_SURUMU})")
                else:
                    ekle("FAIL", "SQLite schema", f"user_version={sema} (newer than supported {db.SEMA_SURUMU})")
            finally:
                if conn is not None:
                    conn.close()
    else:
        ust = _en_yakin_dizin(yol)
        if ust is not None and ust.is_dir() and os.access(ust, os.W_OK):
            ekle("OK", "Database", f"{yol} ({kaynak}, not created yet; parent writable)")
            ekle("INFO", "SQLite schema", f"not initialized yet (will create v{db.SEMA_SURUMU})")
        else:
            ekle("FAIL", "Database", f"{yol} ({kaynak}, parent directory not writable)")
            ekle("INFO", "SQLite schema", f"not initialized (expected v{db.SEMA_SURUMU})")

    # 5. DEBATE_IDENTITY
    kimlik = os.environ.get("DEBATE_IDENTITY")
    if not kimlik:
        ekle("INFO", "DEBATE_IDENTITY", "not set (required only for agent/MCP mode)")
    else:
        try:
            temiz = db.kimlik_dogrula(kimlik)
            ekle("OK", "DEBATE_IDENTITY", temiz)
        except db.MasaHatasi as e:
            ekle("WARN", "DEBATE_IDENTITY", f"{kimlik!r} ({e})")

    # 6. mcp paketi
    if importlib_util.find_spec("mcp") is not None:
        try:
            mcp_surum = metadata.version("mcp")
        except metadata.PackageNotFoundError:
            mcp_surum = "installed"
        ekle("OK", "MCP package", f"mcp {mcp_surum}")
    else:
        ekle("FAIL", "MCP package", "mcp is not installed")

    # 7. Ajan kurulumu
    _ajan_denetle(ekle)

    satirlar.append("")
    satirlar.append("Status: healthy" if saglikli else "Status: unhealthy (critical check failed)")
    return saglikli, "\n".join(satirlar)


def _mcp_komutu() -> str:
    """debate-mcp'nin tam yolu: önce PATH, yoksa bu kurulumun kendi klasörü."""
    yol = shutil.which("debate-mcp") or shutil.which("debate-mcp", path=str(Path(sys.executable).parent))
    if not yol:
        raise db.MasaHatasi("debate-mcp not found. Reinstall debate-table with uv tool install.")
    # Sembolik bağ çözülmez: uv'nin bin klasöründeki bağ güncellemelerde sabit kalır.
    return os.path.abspath(yol)


def _json_kaydi(ham: bytes, giris: dict[str, Any]) -> bytes | None:
    """JSON MCP ayarının yeni içeriği; debate-table zaten kayıtlıysa None."""
    metin = ham.decode("utf-8-sig")
    veri = json.loads(metin) if metin.strip() else {}
    if not isinstance(veri, dict) or not isinstance(veri.setdefault("mcpServers", {}), dict):
        raise ValueError("expected a JSON object with an mcpServers object")
    if "debate-table" in veri["mcpServers"]:
        return None
    veri["mcpServers"]["debate-table"] = giris
    return (json.dumps(veri, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def _antigravity_kaydi(ham: bytes, komut: str) -> bytes | None:
    return _json_kaydi(ham, {"command": komut, "env": {"DEBATE_IDENTITY": "gemini"}})


def _copilot_kaydi(ham: bytes, komut: str) -> bytes | None:
    ortam = {"DEBATE_IDENTITY": "copilot", "DEBATE_MCP_WAIT": "1"}
    return _json_kaydi(ham, {"command": komut, "timeout": 600000, "env": ortam})


def _copilot_becerisi(ham: bytes) -> str | None:
    """Copilot MCP talimatlarını varsayılan olarak okumaz; aynı kuralları kişisel skill olarak verir."""
    env = _alt_nesne(json.loads(ham.decode("utf-8-sig")), "mcpServers", "debate-table", "env")
    if _copilot_beceri_yolu().exists() or not _ortam_acik(env, "DEBATE_MCP_WAIT"):
        return None  # skill wait_for_turn kullanır, o araç da DEBATE_MCP_WAIT ister
    from . import server

    return (
        "---\nname: debate-table\n"
        "description: Join and take part in a Debate Table debate using the debate-table MCP tools. Use whenever the user "
        'says "join the debate", "join debate <id>" or "tartışmaya katıl" in any language.\n'
        "---\n\n" + server.KURALLAR_MCP_WAIT.format(kimlik=env.get("DEBATE_IDENTITY") or "copilot")
    )


def _toml_ekle(metin: str, blok: str) -> bytes:
    yeni = (metin.rstrip() + "\n\n" if metin.strip() else "") + blok
    tomllib.loads(yeni)  # üst tablo satır içi yazılmışsa ekleme geçersizdir; bozuk dosya yazılmaz
    return yeni.encode("utf-8")


def _codex_kaydi(ham: bytes, komut: str) -> bytes | None:
    """config.toml'un yeni içeriği; debate-table zaten kayıtlıysa None. Yorumlar korunsun diye sona eklenir."""
    metin = ham.decode("utf-8-sig")
    if "debate-table" in _alt_nesne(tomllib.loads(metin), "mcp_servers"):
        return None
    return _toml_ekle(
        metin,
        "[mcp_servers.debate-table]\n"
        f"command = {json.dumps(komut, ensure_ascii=False)}\n"
        "tool_timeout_sec = 600\n\n"
        "[mcp_servers.debate-table.env]\n"
        'DEBATE_IDENTITY = "codex"\n'
        'DEBATE_MCP_WAIT = "1"\n',
    )


def _codex_eksikleri(ham: bytes) -> list[str]:
    """Onay ayarı olmayan araçlar. Kullanıcının araç için seçtiği ayar (ör. prompt) eksik sayılmaz.
    Bekleme ve geçmiş araçları salt okunur işaretlidir, onay kuralı gerektirmez."""
    araclar = _alt_nesne(tomllib.loads(ham.decode("utf-8-sig")), "mcp_servers", "debate-table", "tools")
    return [arac for arac in db.SABLONLAR if arac not in araclar]


def _codex_izin_ekle(ham: bytes, araclar: list[str]) -> bytes:
    return _toml_ekle(
        ham.decode("utf-8-sig"),
        "\n".join(f'[mcp_servers.debate-table.tools.{arac}]\napproval_mode = "approve"\n' for arac in araclar),
    )


ISTEMCILER = {
    "antigravity": ("config/mcp_config.json", _antigravity_kaydi),
    "codex": ("config.toml", _codex_kaydi),
    "copilot": ("mcp-config.json", _copilot_kaydi),
}


def _claude_eksikleri(veri: dict[str, Any]) -> list[str]:
    kabuklar = ("Bash", "PowerShell") if sys.platform == "win32" else ("Bash",)
    kurallar = [f"{k}(debate {komut}:*)" for k in kabuklar for komut in ("wait", "history")]
    # Eklenti sunucusu ve isteğe bağlı Claude Desktop sunucusu
    for sunucu in ("mcp__plugin_debate-table_debate-table", "mcp__debate-table"):
        kurallar += [f"{sunucu}__{arac}" for arac in db.SABLONLAR]
    izinler = _izin_listesi(veri, ("permissions",))
    return [k for k in kurallar if k not in izinler]


def _izin_ekle(veri: dict[str, Any], izin_yolu: tuple[str, ...], kurallar: list[str]) -> bytes:
    """Kuralları allow listesine ekler; beklenmedik biçimde ValueError verir."""
    hedef: Any = veri
    for anahtar in izin_yolu:
        hedef = hedef.setdefault(anahtar, {})
        if not isinstance(hedef, dict):
            raise ValueError(f"expected {anahtar} to be an object")
    allow = hedef.setdefault("allow", [])
    if not isinstance(allow, list):
        raise ValueError("expected allow to be a list")
    allow += kurallar
    return (json.dumps(veri, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def _yedekli_yaz(yol: Path, yeni: bytes) -> list[str]:
    satirlar = []
    if yol.exists():
        yedek = yol.with_name(f"{yol.name}.bak-{time.strftime('%Y%m%d-%H%M%S')}")
        shutil.copy2(yol, yedek)
        satirlar.append(f"Backup: {yedek}")
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_bytes(yeni)
    return satirlar


def _kural_satirlari(istemci: str, yol: Path, kurallar: list[str], uygula: bool) -> list[str]:
    satirlar = [f"{'Allow rules added to' if uygula else 'Missing allow rules in'} {yol}:"]
    satirlar += [f"  {k}" for k in kurallar]
    if not uygula:
        satirlar.append(f"To add them: debate setup {istemci} --allow")
    return satirlar


def _izin_kur(istemci: str, uygula: bool) -> tuple[list[str], list[tuple[Path, bytes]]]:
    """Eksik izin kurallarını listeler; uygula ise yazılacak dosyaları da döner."""
    if istemci == "claude":
        dosyalar = [(_ayar_klasoru("claude") / "settings.json", (), ("permissions",))]
    else:
        dosyalar = [d for d in _antigravity_ayarlari() if d[0].exists()]
        if not dosyalar:
            return ["No Antigravity settings file found. Open Antigravity once, then run this command again to set permissions."], []
    satirlar: list[str] = []
    yazilacak: list[tuple[Path, bytes]] = []
    for yol, kok, izin_yolu in dosyalar:
        try:
            veri = _json_oku(yol) if yol.exists() else {}
            eksik = _claude_eksikleri(veri) if istemci == "claude" else _antigravity_eksikleri(veri, kok, izin_yolu)
            if not eksik:
                satirlar.append(f"Allow rules are already in {yol}")
                continue
            if uygula:
                yazilacak.append((yol, _izin_ekle(veri, izin_yolu, eksik)))
        except ValueError as e:
            raise db.MasaHatasi(f"Cannot update {yol}: {e}. No file was changed.") from e
        satirlar += _kural_satirlari(istemci, yol, eksik, uygula)
    return satirlar, yazilacak


def _claude_eklentisi() -> list[str]:
    """Eklenti kurulu değilse `claude plugin` komutlarıyla kurar."""
    eklentiler = _ayar_klasoru("claude") / "plugins"

    def kayitlar(ad: str) -> dict[str, Any]:
        return _json_oku(eklentiler / ad) if (eklentiler / ad).exists() else {}

    try:
        if any(ad.startswith("debate-table@") for ad in _alt_nesne(kayitlar("installed_plugins.json"), "plugins")):
            return ["Claude Code plugin is already installed."]
        pazar_var = "debate-table" in kayitlar("known_marketplaces.json")
    except ValueError as e:
        raise db.MasaHatasi(f"Cannot read {eklentiler}: {e}. No file was changed.") from e
    komutlar = [["plugin", "install", "debate-table@debate-table"]]
    if not pazar_var:  # geliştiricinin yerel klasör kaydı GitHub kaydıyla değişmesin
        komutlar.insert(0, ["plugin", "marketplace", "add", "BatuhanUyurca/debate-table"])
    claude = shutil.which("claude")
    if not claude:
        elle = "\n".join(f"  claude {' '.join(k)}" for k in komutlar)
        return [f"claude is not on PATH, so the plugin was not installed. Run these where it is available:\n{elle}"]
    for komut in komutlar:
        try:
            sonuc = subprocess.run(
                [claude, *komut], stdin=subprocess.DEVNULL, capture_output=True,
                text=True, encoding="utf-8", errors="replace", timeout=180,
            )
        except subprocess.TimeoutExpired as e:
            raise db.MasaHatasi(f"claude {' '.join(komut)} timed out.") from e
        if sonuc.returncode:
            raise db.MasaHatasi(f"claude {' '.join(komut)} failed: {(sonuc.stderr or sonuc.stdout).strip()}")
    return ["Installed the Claude Code plugin."]


def _bulunan_istemciler() -> list[str]:
    gemini = _ayar_klasoru("antigravity")  # tek başına Gemini CLI'a da ait olabilir
    izler = {
        "claude": ("claude", [_ayar_klasoru("claude")]),
        "antigravity": ("agy", [gemini / "config", gemini / "antigravity-cli"]),
        "codex": ("codex", [_ayar_klasoru("codex")]),
        "copilot": ("copilot", [_ayar_klasoru("copilot")]),
    }
    return [ad for ad, (komut, klasorler) in izler.items() if shutil.which(komut) or any(k.is_dir() for k in klasorler)]


def kur_hepsi(istemci: str | None, izin_ver: bool) -> tuple[bool, str]:
    """Adı verilen istemciyi, ad yoksa bu bilgisayarda bulunanların hepsini kurar. Biri hata verse de diğerleri sürer."""
    istemciler = [istemci] if istemci else _bulunan_istemciler()
    if not istemciler:
        raise db.MasaHatasi("No supported client found (Claude Code, Antigravity, Codex or Copilot CLI). Install one, then run debate setup again.")
    tamam = True
    bolumler = []
    for ad in istemciler:
        try:
            metin = kur(ad, izin_ver)
        except (db.MasaHatasi, OSError) as e:
            tamam = False
            metin = f"FAILED: {e}"
        bolumler.append(f"== {ad} ==\n{metin}")
    return tamam, "\n\n".join(bolumler)


def kur(istemci: str, izin_ver: bool = False) -> str:
    """debate-table'ı istemcinin MCP ayarına ekler. İzin kurallarını yalnızca izin_ver ile yazar."""
    satirlar: list[str] = []
    yazilacak: list[tuple[Path, bytes]] = []
    if istemci in ISTEMCILER:  # Claude Code'da sunucuyu eklenti getirir
        ad, kayit = ISTEMCILER[istemci]
        yol = _ayar_klasoru(istemci) / ad
        try:
            ham = yol.read_bytes() if yol.exists() else b""
            yeni = kayit(ham, _mcp_komutu())
            icerik = ham if yeni is None else yeni
            eksik = _codex_eksikleri(icerik) if istemci == "codex" else []
            beceri = _copilot_becerisi(icerik) if istemci == "copilot" else None
            if eksik and izin_ver:
                icerik = _codex_izin_ekle(icerik, eksik)
        except ValueError as e:
            raise db.MasaHatasi(f"Cannot update {yol}: {e}. No file was changed.") from e
        if yeni is None:
            satirlar.append(f"debate-table is already in {yol}; entry left unchanged.")
        else:
            satirlar.append(f"Added debate-table to {yol}")
        if eksik:
            satirlar += _kural_satirlari(istemci, yol, [f"{arac}: approve" for arac in eksik], izin_ver)
        if icerik != ham:
            yazilacak.append((yol, icerik))
        if beceri:
            satirlar.append(f"Added a skill at {_copilot_beceri_yolu()}, so plain `copilot` can join debates")
            yazilacak.append((_copilot_beceri_yolu(), beceri.encode("utf-8")))
    if istemci == "copilot" and izin_ver:
        satirlar.append("Copilot CLI stores approvals per folder: approve the debate-table tools once when it asks.")
    if istemci in ("claude", "antigravity"):
        izin_satirlari, izin_dosyalari = _izin_kur(istemci, izin_ver)
        if istemci == "claude":
            satirlar += _claude_eklentisi()
            # Eklenti kurulumu da settings.json'a yazar; izinler onun son hâline eklenir.
            izin_satirlari, izin_dosyalari = _izin_kur(istemci, izin_ver)
        satirlar += izin_satirlari
        yazilacak += izin_dosyalari
    # Bütün dosyalar hazırlandıktan sonra yazılır: biri bozuksa hiçbiri değişmez.
    for yol, yeni in yazilacak:
        satirlar += _yedekli_yaz(yol, yeni)
    if yazilacak:
        satirlar.append(f"Restart {istemci.capitalize()} to apply the changes.")
    return "\n".join(satirlar)


def bekle(debate_id: int, kimlik: str, after: int | None, en_fazla: float, aralik: float = 1.0) -> dict:
    if (
        isinstance(en_fazla, bool)
        or not isinstance(en_fazla, (int, float))
        or not math.isfinite(en_fazla)
        or en_fazla < 0
    ):
        raise db.MasaHatasi("max_wait must be a finite non-negative number.")
    bitis = time.monotonic() + en_fazla
    son_nabiz: float | None = None
    while True:
        simdi = time.monotonic()
        d = db.durum(debate_id, kimlik, after)
        if d["state"] != "finished" and (son_nabiz is None or simdi - son_nabiz >= 15):
            # Sıra hemen gelse de: ajan bağlı görünsün.
            db.nabiz(debate_id, kimlik)
            son_nabiz = simdi
        if d["ready"]:
            if d["state"] == "finished":
                ozet = db.gecmis(debate_id, kimlik)
                d = {
                    **d,
                    "decision_note": ozet["decision_note"],
                    "decision_at": ozet["decision_at"],
                }
            return d
        if simdi >= bitis:
            # Sonsuza kadar asılı kalmasın; ajan isterse aynı --after ile tekrar başlatır.
            return {**d, "state": "timeout"}
        time.sleep(aralik)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # pyright: ignore  # Windows konsolu Türkçe karakterde patlamasın

    p = argparse.ArgumentParser(prog="debate")
    p.add_argument("-V", "--version", action="version", version=f"debate-table {_surum()}")
    alt = p.add_subparsers(dest="komut", required=True)

    b = alt.add_parser("wait", help="Wait until it is your turn or the moderator writes (run in the background)")
    b.add_argument("id", type=int, nargs="?")
    b.add_argument("--after", type=int, help="next_after from the last debate wait output")
    b.add_argument("--identity", help="Participant seat ID (overrides DEBATE_IDENTITY)")
    b.add_argument("--max-wait", type=float, default=1800, help="Seconds; then exits with state=timeout")

    g = alt.add_parser("history", help="The whole debate (read-only)")
    g.add_argument("id", type=int, nargs="?")
    g.add_argument("--identity", help="Participant seat ID (overrides DEBATE_IDENTITY)")

    a = alt.add_parser("open", help="Open a new debate")
    a.add_argument("topic")
    a.add_argument("--rounds", type=int, default=db.VARSAYILAN_TUR, help="Maximum number of rounds, 2-10 (default: 4)")
    a.add_argument("--step", action="store_true", help="Pause after every round")
    a.add_argument(
        "--seats",
        default=None,
        help="Comma-separated 2 participant seat IDs (default: claude,gemini)",
    )
    a.add_argument("--context", default="", help="Initial context or brief for the debate")
    a.add_argument("--file", action="append", dest="files", help="Read-only reference file path (repeatable)")
    a.add_argument(
        "--template",
        choices=tuple(db.TARTISMA_SABLONLARI),
        default="",
        help="Debate template (architecture, critique, tradeoff)",
    )
    a.add_argument(
        "--constraint",
        action="append",
        dest="constraints",
        help="Initial moderator constraint (repeatable)",
    )

    r = alt.add_parser("intervene", help="Step in as the moderator")
    r.add_argument("id", type=int, nargs="?")
    r.add_argument("kind", choices=db.MODERATOR_TURLERI)
    r.add_argument("text")
    r.add_argument("--reply-to", type=int, help="Message ID to object to (required for objection)")

    for ad, yardim in (
        ("pause", "Pause an active debate"),
        ("resume", "Resume a paused debate"),
        ("close", "Close an active debate without agreement"),
    ):
        alt.add_parser(ad, help=yardim).add_argument("id", type=int, nargs="?")
    # Kalıcı silme: numara zorunlu, "tek aktif tartışma" tahmini yapılmaz.
    alt.add_parser("delete", help="Permanently delete a finished debate").add_argument("id", type=int)
    alt.add_parser("active", help="List the active debates")

    ls = alt.add_parser("list", help="List all debates (including finished ones)")
    ls.add_argument("--json", action="store_true", dest="as_json", help="Output as JSON")

    ex = alt.add_parser("export", help="Export a debate to Markdown, JSON, or ADR")
    ex.add_argument("id", type=int)
    ex.add_argument("-f", "--format", choices=export.BICIMLER, default="md", help="Export format (default: md)")
    ex.add_argument("-o", "--output", help="Write output to a file instead of stdout")

    alt.add_parser("doctor", help="Run environment and database diagnostics")

    k = alt.add_parser("setup", help="Set up debate-table in your agents, then run doctor")
    k.add_argument("client", nargs="?", choices=("claude", *ISTEMCILER), help="Default: every client found on this computer")
    k.add_argument("--allow", action="store_true", help="Also add the allow rules, so the agent can debate without asking")

    u = alt.add_parser("ui", help="Open the moderator UI in the browser")
    u.add_argument("--port", type=int, default=8765, help="Localhost port to bind (default: 8765)")
    u.add_argument("--no-browser", action="store_true", help="Do not open the browser automatically")

    x = p.parse_args(argv)
    try:
        if x.komut == "wait":
            _yazdir(bekle(_id(x.id), _kimlik(x.identity), x.after, x.max_wait))
        elif x.komut == "history":
            _yazdir(_gecmis_zenginlestir(db.gecmis(_id(x.id), _kimlik(x.identity))))
        elif x.komut == "open":
            koltuklar = _koltuk_ayristir(x.seats)
            did = db.tartisma_ac(
                x.topic,
                x.rounds,
                x.step,
                seats=koltuklar,
                context=x.context,
                context_files=x.files,
                template=x.template,
                constraints=x.constraints,
            )
            _yazdir(
                {
                    "debate_id": did,
                    "seats": list(koltuklar or db.VARSAYILAN_KOLTUKLAR),
                }
            )
        elif x.komut == "intervene":
            _yazdir({"message_id": db.moderator_yaz(_id(x.id), x.kind, x.text, x.reply_to)})
        elif x.komut in ("pause", "resume"):
            db.duraklat(_id(x.id), x.komut == "pause")
            _yazdir({"ok": True})
        elif x.komut == "close":
            db.kapat(_id(x.id))
            _yazdir({"ok": True})
        elif x.komut == "delete":
            db.sil(x.id)
            _yazdir({"ok": True})
        elif x.komut == "active":
            _yazdir(db.aktif_tartismalar())
        elif x.komut == "list":
            liste = db.tartismalar()
            if x.as_json:
                _yazdir(liste)
            else:
                print(_liste_bicimle(liste))
        elif x.komut == "export":
            metin = export.disa_aktar(db.kullanici_gorunumu(x.id), x.format)
            if x.output:
                Path(x.output).write_text(metin, encoding="utf-8")
                print(f"Exported debate #{x.id} ({x.format}) to {x.output}")
            else:
                sys.stdout.write(metin)
        elif x.komut in ("setup", "doctor"):
            kuruldu = True
            if x.komut == "setup":
                kuruldu, metin = kur_hepsi(x.client, x.allow)
                print(metin + "\n")
            saglikli, rapor = doktor()
            print(rapor)
            return 0 if saglikli and kuruldu else 1
        elif x.komut == "ui":
            from . import ui

            ui.calistir(x.port, not x.no_browser)
    except (db.MasaHatasi, sqlite3.Error, OSError) as e:
        _yazdir({"error": str(e)})
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
