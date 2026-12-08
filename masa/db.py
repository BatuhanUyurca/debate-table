"""Tartışma Masası veritabanı ve kuralları.

Durumun tek sahibi bu modüldür. Tur sırası saklanmaz, mesajlardan hesaplanır (`sira`).
Böylece kayıtlı durum ile mesajlar birbirinden kopamaz.
"""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

AJANLAR = ("claude", "gemini")
MAX_MESAJ_BAYT = 8192
VARSAYILAN_TUR = 4

ONERI_ALANLARI = ("proposal", "assumptions", "risks", "falsification")
TUTUMLAR = ("katiliyorum", "kismen", "karsiyim")
MODERATOR_TURLERI = ("question", "objection", "constraint")

# Her `debate wait` çıktısında o turun kuralı tekrar verilir (context sıkışmasına karşı).
SABLONLAR = {
    "submit_proposal": "Kör 1. tur: karşı tarafı görmeden öner. Alanlar: proposal, assumptions, risks, "
    "falsification (şu olursa yanılmış olurum).",
    "post_argument": "Önce karşı tarafın en güçlü yanını tek cümleyle özetle, sonra en güçlü itirazını yaz. "
    "Fikir değiştirirsen nedenini yaz. agrees/disagrees maddelerini doldur. Kaynağın yoksa sources boş kalsın.",
    "propose_final": "Final özeti 3 bölüm: Ortak karar / Kalan anlaşmazlıklar / Kullanıcının karar vermesi "
    "gerekenler. Zorla uzlaşma arama.",
    "respond_final": "Karşı tarafın final özetini onayla ya da gerekçeyle reddet.",
    "moderator_reply": "Kullanıcı sana soru sordu ya da argümanına itiraz etti: doğrudan yanıtla. "
    "Bu yanıt tur sırasını değiştirmez.",
}


class MasaHatasi(Exception):
    pass


class BayatYazma(MasaHatasi):
    """Ajanın görmediği bir moderatör mesajı var (CAS reddi)."""

    def __init__(self, yeni: list[dict[str, Any]]):
        super().__init__("The moderator posted new messages while you were writing; read them first.")
        self.yeni = yeni


def _simdi() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def db_yolu() -> Path:
    yol = os.environ.get("DEBATE_DB")
    return Path(yol) if yol else Path.home() / ".tartisma-masasi" / "masa.db"


SEMA_SURUMU = 2

SEMA_DEYIMLERI = (
    """CREATE TABLE IF NOT EXISTS debates (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        topic TEXT NOT NULL,
        status TEXT NOT NULL,            -- blind | debating | final_proposed | closed | unresolved
        paused INTEGER NOT NULL DEFAULT 0,
        step_mode INTEGER NOT NULL DEFAULT 0,  -- 1: her tur sonunda duraklar, kullanıcı devam ettirir
        max_rounds INTEGER NOT NULL,
        created_at TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        debate_id INTEGER NOT NULL REFERENCES debates(id),
        sender TEXT NOT NULL,            -- user | claude | gemini
        kind TEXT NOT NULL,
        body TEXT NOT NULL,              -- JSON
        reply_to INTEGER REFERENCES messages(id),
        created_at TEXT NOT NULL
    )""",
    "CREATE INDEX IF NOT EXISTS messages_debate ON messages(debate_id, id)",
    """CREATE TABLE IF NOT EXISTS presence (
        debate_id INTEGER NOT NULL,
        agent TEXT NOT NULL,
        last_seen_id INTEGER NOT NULL DEFAULT 0,  -- yalnızca ajan yazınca ilerler
        heartbeat_at TEXT,
        PRIMARY KEY (debate_id, agent),
        FOREIGN KEY (debate_id) REFERENCES debates(id) ON DELETE CASCADE
    )""",
)
SEMA = ";\n".join(SEMA_DEYIMLERI) + ";\n"


def _baglan(yol: Path | None = None) -> sqlite3.Connection:
    yol = yol or db_yolu()
    yol.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(yol, timeout=10, isolation_level=None)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA busy_timeout=10000")
        conn.execute("PRAGMA foreign_keys=ON")
        if conn.execute("PRAGMA user_version").fetchone()[0] < SEMA_SURUMU:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("BEGIN IMMEDIATE")
            try:
                if conn.execute("PRAGMA user_version").fetchone()[0] < SEMA_SURUMU:
                    for deyim in SEMA_DEYIMLERI:
                        conn.execute(deyim)
                    sutunlar = {r[1] for r in conn.execute("PRAGMA table_info(debates)")}
                    if "step_mode" not in sutunlar:  # ilk sürümle açılmış veritabanı
                        conn.execute(
                            "ALTER TABLE debates ADD COLUMN step_mode INTEGER NOT NULL DEFAULT 0"
                        )
                    conn.execute(
                        "DELETE FROM presence WHERE debate_id NOT IN (SELECT id FROM debates)"
                    )
                    conn.execute(f"PRAGMA user_version={SEMA_SURUMU}")
                conn.execute("COMMIT")
            except BaseException:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise
    except BaseException:
        conn.close()
        raise
    return conn


@contextmanager
def _yaz(yol: Path | None = None) -> Iterator[sqlite3.Connection]:
    conn = _baglan(yol)
    try:
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.execute("COMMIT")
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()


@contextmanager
def _oku(yol: Path | None = None) -> Iterator[sqlite3.Connection]:
    conn = _baglan(yol)
    try:
        yield conn
    finally:
        conn.close()


# --- Yardımcılar ----------------------------------------------------------------


def _tam_sayi(deger: Any) -> bool:
    return isinstance(deger, int) and not isinstance(deger, bool)


def _last_seen_dogrula(deger: Any, mesajlar: list[dict[str, Any]]) -> int:
    en_buyuk = max((m["id"] for m in mesajlar), default=0)
    if not _tam_sayi(deger) or not 0 <= deger <= en_buyuk:
        raise MasaHatasi(
            f"last_seen_id must be an integer between 0 and {en_buyuk} (next_after from `debate wait`)."
        )
    return deger


def _ajan(ad: str | None) -> str:
    if ad not in AJANLAR:
        raise MasaHatasi(f"Invalid identity: {ad!r}. Must be 'claude' or 'gemini'.")
    return ad


def _diger(ajan: str) -> str:
    return "gemini" if ajan == "claude" else "claude"


def _metin(deger: Any, alan: str) -> str:
    if not isinstance(deger, str) or not deger.strip():
        raise MasaHatasi(f"'{alan}' cannot be empty.")
    return deger.strip()


def _madde_listesi(deger: Any, alan: str) -> list[str]:
    if deger is None:
        return []
    if not isinstance(deger, list) or not all(isinstance(x, str) and x.strip() for x in deger):
        raise MasaHatasi(f"'{alan}' must be a list of non-empty strings.")
    return [x.strip() for x in deger]


def _kaynaklar(deger: Any) -> list[dict[str, str]]:
    if deger is None:
        return []
    if not isinstance(deger, list):
        raise MasaHatasi("'sources' must be a list of {ref, note} objects (or empty if none).")
    temiz = []
    for k in deger:
        if not isinstance(k, dict) or not isinstance(k.get("ref"), str) or not k["ref"].strip():
            raise MasaHatasi("Each source must be {ref, note} with a non-empty string 'ref'.")
        temiz.append({"ref": k["ref"].strip(), "note": str(k.get("note") or "").strip()})
    return temiz


def _govde(veri: dict[str, Any]) -> str:
    metin = json.dumps(veri, ensure_ascii=False)
    if len(metin.encode("utf-8")) > MAX_MESAJ_BAYT:
        raise MasaHatasi(f"Message exceeds {MAX_MESAJ_BAYT} bytes; shorten it.")
    return metin


def _tartisma(conn: sqlite3.Connection, debate_id: int) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM debates WHERE id = ?", (debate_id,)).fetchone()
    if row is None:
        raise MasaHatasi(f"Debate not found: {debate_id}")
    return dict(row)


def _mesajlar(conn: sqlite3.Connection, debate_id: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM messages WHERE debate_id = ? ORDER BY id", (debate_id,)
    ).fetchall()
    return [{**dict(r), "body": json.loads(r["body"])} for r in rows]


def _ekle(conn, debate_id, sender, kind, body, reply_to=None) -> int:
    cur = conn.execute(
        "INSERT INTO messages(debate_id, sender, kind, body, reply_to, created_at) VALUES (?,?,?,?,?,?)",
        (debate_id, sender, kind, _govde(body), reply_to, _simdi()),
    )
    return cur.lastrowid or 0


# --- Tur mantığı ------------------------------------------------------------------


def bekleyen_yanitlar(mesajlar: list[dict[str, Any]]) -> dict[str, list[int]]:
    """Her ajanın yanıtlamak zorunda olduğu moderatör mesajları.

    Soru: iki ajan da yanıtlar. İtiraz (reply_to): yalnızca itiraz edilen mesajın sahibi.
    Kısıt: kimse yanıtlamak zorunda değil.
    """
    sahibi = {m["id"]: m["sender"] for m in mesajlar}
    yanitlandi = {
        (m["sender"], m["reply_to"]) for m in mesajlar if m["kind"] == "moderator_reply"
    }
    bekleyen: dict[str, list[int]] = {a: [] for a in AJANLAR}
    for m in mesajlar:
        if m["sender"] != "user":
            continue
        if m["kind"] == "question":
            zorunlu = AJANLAR
        elif m["kind"] == "objection":
            zorunlu = (sahibi.get(m["reply_to"]),)
        else:
            continue
        for ajan in zorunlu:
            if ajan in AJANLAR and (ajan, m["id"]) not in yanitlandi:
                bekleyen[ajan].append(m["id"])
    return bekleyen


def sira(tartisma: dict[str, Any], mesajlar: list[dict[str, Any]], ajan: str) -> dict[str, Any]:
    """`ajan` şu an ne yapabilir? {"action": str | None, "round": int, "can_finalize": bool}

    Kurallar:
    - Bekleyen zorunlu moderatör yanıtı varsa önce o yazılır. Herhangi bir ajanın bekleyen yanıtı
      varken normal tur ilerlemez (kilit kuralı).
    - Kör turda önerisini göndermemiş her ajan yazabilir.
    - Tartışmada sıra dönüşümlüdür: önerisini ilk gönderen başlar. Her argüman ya da final önerisi
      bir konuşma sayılır; iki konuşma bir tur eder. 2. tur bitmeden final önerilemez, son tur
      geçince final zorunludur.
    - Final önerildiğinde yalnızca karşı taraf yanıt verir.
    """
    oneriler = [m for m in mesajlar if m["kind"] == "proposal"]
    konusmalar = sum(1 for m in mesajlar if m["kind"] in ("argument", "final"))
    tur = 1 if tartisma["status"] == "blind" or len(oneriler) < len(AJANLAR) else 2 + konusmalar // 2
    bos = {"action": None, "round": tur, "can_finalize": False}
    if tartisma["status"] in ("closed", "unresolved") or tartisma["paused"]:
        return bos

    bekleyen = bekleyen_yanitlar(mesajlar)
    if bekleyen[ajan]:
        return {**bos, "action": "moderator_reply"}
    if any(bekleyen.values()):
        return bos

    if tartisma["status"] == "blind":
        gonderdi = any(m["sender"] == ajan for m in oneriler)
        return {**bos, "action": None if gonderdi else "submit_proposal"}

    ilk = oneriler[0]["sender"]
    konusan = ilk if konusmalar % 2 == 0 else _diger(ilk)

    if tartisma["status"] == "final_proposed":
        son_final = [m for m in mesajlar if m["kind"] == "final"][-1]
        eylem = "respond_final" if son_final["sender"] != ajan else None
        return {"action": eylem, "round": tur, "can_finalize": False}

    if konusan != ajan:
        return {"action": None, "round": tur, "can_finalize": False}
    if tur > tartisma["max_rounds"]:
        return {"action": "propose_final", "round": tur, "can_finalize": True}
    return {"action": "post_argument", "round": tur, "can_finalize": tur > 2}


# --- Okuma: debate wait / debate history ------------------------------------------------


# Kör turda karşı ajanın bunları gizlidir: moderatöre yanıtı da önerisini sızdırabilir.
KOR_GIZLI = ("proposal", "moderator_reply")


def _gorunur(tartisma: dict[str, Any], m: dict[str, Any], ajan: str) -> bool:
    return not (tartisma["status"] == "blind" and m["kind"] in KOR_GIZLI and m["sender"] != ajan)


def _disari(m: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": m["id"],
        "from": m["sender"],
        # Yalnızca kullanıcı mesajları talimattır; karşı ajanın mesajı veridir.
        "trusted": m["sender"] == "user",
        "kind": m["kind"],
        "reply_to": m["reply_to"],
        "body": m["body"],
        "created_at": m["created_at"],
    }


def durum(debate_id: int, ajan: str, after: int | None = None, *, yol: Path | None = None) -> dict[str, Any]:
    """Ajanın şu anki görünümü. `ready` True ise `debate wait` sonlanır.

    `after` verilmezse sunucunun dayanıklı cursor'ı (son yazmada görülen id) kullanılır;
    çökme sonrası kurtarma böyle çalışır.
    """
    ajan = _ajan(ajan)
    with _oku(yol) as conn:
        t = _tartisma(conn, debate_id)
        mesajlar = _mesajlar(conn, debate_id)
        if after is None:
            row = conn.execute(
                "SELECT last_seen_id FROM presence WHERE debate_id = ? AND agent = ?",
                (debate_id, ajan),
            ).fetchone()
            after = row["last_seen_id"] if row else 0
    assert after is not None

    gorunen = [
        m for m in mesajlar if m["id"] > after and m["sender"] != ajan and _gorunur(t, m, ajan)
    ]
    son = max([after] + [m["id"] for m in gorunen])
    # Kör turda gizlenenleri `after` çoktan geçmiş olabilir (araya moderatör mesajı girdiyse).
    # Kör tur bitince, ajan ikinci önerinin id'sini geçmediyse onları ayrıca ver.
    oneriler = [m for m in mesajlar if m["kind"] == "proposal"]
    if t["status"] != "blind" and len(oneriler) == len(AJANLAR):
        ikinci = oneriler[-1]["id"]
        if after < ikinci:
            gizliydi = [
                m for m in mesajlar
                if m["id"] <= ikinci and m["sender"] != ajan and m["kind"] in KOR_GIZLI and m not in gorunen
            ]
            gorunen = gizliydi + gorunen
            son = max(son, ikinci)

    s = sira(t, mesajlar, ajan)
    bitti = t["status"] in ("closed", "unresolved")
    moderator_yeni = any(m["sender"] == "user" for m in gorunen)
    if bitti:
        state = "finished"
    elif s["action"]:
        state = "your_turn"
    elif moderator_yeni:
        state = "moderator"  # sıra sende değil ama kullanıcı yazdı; gör ve tekrar bekle
    else:
        state = "wait"

    return {
        "ready": state != "wait",
        "state": state,
        "debate_id": debate_id,
        "topic": t["topic"],
        "status": t["status"],
        "paused": bool(t["paused"]),
        "round": s["round"],
        "max_rounds": t["max_rounds"],
        "action": s["action"],
        "can_finalize": s["can_finalize"],
        "template": SABLONLAR.get(s["action"] or ""),
        "constraints": [
            {"id": m["id"], "text": m["body"]["text"]}
            for m in mesajlar
            if m["kind"] == "constraint"
        ],
        "messages": [_disari(m) for m in gorunen],
        "next_after": son,
    }


def gecmis(debate_id: int, ajan: str, *, yol: Path | None = None) -> dict[str, Any]:
    """Tartışmanın ajanın görebildiği tamamı (salt okunur kurtarma)."""
    ajan = _ajan(ajan)
    with _oku(yol) as conn:
        t = _tartisma(conn, debate_id)
        mesajlar = _mesajlar(conn, debate_id)
    return {
        "debate_id": debate_id,
        "topic": t["topic"],
        "status": t["status"],
        "messages": [_disari(m) for m in mesajlar if _gorunur(t, m, ajan)],
    }


def nabiz(debate_id: int, ajan: str, *, yol: Path | None = None) -> None:
    ajan = _ajan(ajan)
    with _yaz(yol) as conn:
        _tartisma(conn, debate_id)
        conn.execute(
            """INSERT INTO presence(debate_id, agent, heartbeat_at) VALUES (?,?,?)
               ON CONFLICT(debate_id, agent) DO UPDATE SET heartbeat_at = excluded.heartbeat_at""",
            (debate_id, ajan, _simdi()),
        )


def aktif_tartismalar(*, yol: Path | None = None) -> list[dict[str, Any]]:
    with _oku(yol) as conn:
        return [dict(r) for r in conn.execute(
            "SELECT * FROM debates WHERE status NOT IN ('closed','unresolved') ORDER BY id DESC"
        )]


# --- Ajan yazma işlemleri ----------------------------------------------------------


@contextmanager
def _ajan_yazmasi(debate_id: int, ajan: str, last_seen_id: int, beklenen: str, yol: Path | None):
    """Ortak kontroller: sıra, CAS, cursor. Gövdeyi çağıran ekler."""
    ajan = _ajan(ajan)
    if not _tam_sayi(last_seen_id) or last_seen_id < 0:
        raise MasaHatasi("last_seen_id must be a non-negative integer (next_after from `debate wait`).")
    with _yaz(yol) as conn:
        t = _tartisma(conn, debate_id)
        if t["status"] in ("closed", "unresolved"):
            raise MasaHatasi("Debate is closed.")
        if t["paused"]:
            raise MasaHatasi("Debate is paused.")
        mesajlar = _mesajlar(conn, debate_id)
        _last_seen_dogrula(last_seen_id, mesajlar)
        gorunmemis = [
            m for m in mesajlar if m["sender"] == "user" and m["id"] > last_seen_id
        ]
        if gorunmemis:
            raise BayatYazma([_disari(m) for m in gorunmemis])
        s = sira(t, mesajlar, ajan)
        izin = s["action"] == beklenen or (beklenen == "propose_final" and s["can_finalize"])
        if not izin:
            raise MasaHatasi(
                f"Cannot perform '{beklenen}' right now (expected action: {s['action'] or 'none, not your turn'})."
            )
        yield conn, t, mesajlar
        conn.execute(
            """INSERT INTO presence(debate_id, agent, last_seen_id, heartbeat_at) VALUES (?,?,?,?)
               ON CONFLICT(debate_id, agent) DO UPDATE SET
                 last_seen_id = MAX(last_seen_id, excluded.last_seen_id), heartbeat_at = excluded.heartbeat_at""",
            (debate_id, ajan, last_seen_id, _simdi()),
        )


def oneri_gonder(debate_id, ajan, last_seen_id, alanlar: dict[str, Any], *, yol=None) -> int:
    govde: dict[str, Any] = {k: _metin(alanlar.get(k), k) for k in ONERI_ALANLARI}
    govde["sources"] = _kaynaklar(alanlar.get("sources"))
    with _ajan_yazmasi(debate_id, ajan, last_seen_id, "submit_proposal", yol) as (conn, t, mesajlar):
        mid = _ekle(conn, debate_id, ajan, "proposal", govde)
        if sum(1 for m in mesajlar if m["kind"] == "proposal") + 1 == len(AJANLAR):
            conn.execute(
                "UPDATE debates SET status = 'debating', paused = step_mode WHERE id = ?", (debate_id,)
            )
    return mid


def arguman_gonder(
    debate_id, ajan, last_seen_id, content, stance, *, agrees=None, disagrees=None,
    sources=None, reply_to=None, yol=None,
) -> int:
    if stance not in TUTUMLAR:
        raise MasaHatasi(f"stance must be one of: {', '.join(TUTUMLAR)}")
    if reply_to is not None and not _tam_sayi(reply_to):
        raise MasaHatasi(f"Invalid reply_to: {reply_to}")
    govde = {
        "content": _metin(content, "content"),
        "stance": stance,
        "agrees": _madde_listesi(agrees, "agrees"),
        "disagrees": _madde_listesi(disagrees, "disagrees"),
        "sources": _kaynaklar(sources),
    }
    with _ajan_yazmasi(debate_id, ajan, last_seen_id, "post_argument", yol) as (conn, t, mesajlar):
        if reply_to is not None and reply_to not in {m["id"] for m in mesajlar}:
            raise MasaHatasi(f"Invalid reply_to: {reply_to}")
        mid = _ekle(conn, debate_id, ajan, "argument", govde, reply_to)
        konusmalar = 1 + sum(1 for m in mesajlar if m["kind"] in ("argument", "final"))
        if konusmalar % 2 == 0:  # tur bitti
            conn.execute("UPDATE debates SET paused = step_mode WHERE id = ?", (debate_id,))
        return mid


def final_oner(debate_id, ajan, last_seen_id, content, *, yol=None) -> int:
    with _ajan_yazmasi(debate_id, ajan, last_seen_id, "propose_final", yol) as (conn, t, m):
        mid = _ekle(conn, debate_id, ajan, "final", {"content": _metin(content, "content")})
        conn.execute("UPDATE debates SET status = 'final_proposed' WHERE id = ?", (debate_id,))
        return mid


def final_yanitla(debate_id, ajan, last_seen_id, approve: bool, note: str = "", *, yol=None) -> str:
    if not approve:
        note = _metin(note, "note")  # red gerekçesiz olamaz
    with _ajan_yazmasi(debate_id, ajan, last_seen_id, "respond_final", yol) as (conn, t, mesajlar):
        _ekle(conn, debate_id, ajan, "final_response", {"approve": bool(approve), "note": note})
        if approve:
            yeni = "closed"
        elif sira(t, mesajlar, ajan)["round"] > t["max_rounds"]:
            # Bütün turlar oynandı ve uzlaşma yok: anlaşmazlık da geçerli sonuç. Tur kaldıysa devam.
            yeni = "unresolved"
        else:
            yeni = "debating"
        konusmalar = sum(1 for m in mesajlar if m["kind"] in ("argument", "final"))
        durakla = t["step_mode"] if yeni == "debating" and konusmalar % 2 == 0 else 0
        conn.execute("UPDATE debates SET status = ?, paused = ? WHERE id = ?", (yeni, durakla, debate_id))
        return yeni


def moderatore_yanit(debate_id, ajan, last_seen_id, reply_to: int, content, *, yol=None) -> int:
    """Zorunlu yanıt ya da (itiraz başkasınaysa) isteğe bağlı kısa not. Tur sırasını değiştirmez."""
    ajan = _ajan(ajan)
    if not _tam_sayi(last_seen_id) or last_seen_id < 0:
        raise MasaHatasi("last_seen_id must be a non-negative integer (next_after from `debate wait`).")
    if not _tam_sayi(reply_to):
        raise MasaHatasi("reply_to must reference a moderator question or objection.")
    with _yaz(yol) as conn:
        t = _tartisma(conn, debate_id)
        if t["status"] in ("closed", "unresolved"):
            raise MasaHatasi("Debate is closed.")
        if t["paused"]:
            raise MasaHatasi("Debate is paused.")
        mesajlar = _mesajlar(conn, debate_id)
        _last_seen_dogrula(last_seen_id, mesajlar)
        gorunmemis = [m for m in mesajlar if m["sender"] == "user" and m["id"] > last_seen_id]
        if gorunmemis:
            raise BayatYazma([_disari(m) for m in gorunmemis])
        hedef = next((m for m in mesajlar if m["id"] == reply_to), None)
        if hedef is None or hedef["sender"] != "user" or hedef["kind"] not in ("question", "objection"):
            raise MasaHatasi("reply_to must reference a moderator question or objection.")
        if any(
            m["kind"] == "moderator_reply" and m["sender"] == ajan and m["reply_to"] == reply_to
            for m in mesajlar
        ):
            raise MasaHatasi("You already replied to this moderator message.")
        mid = _ekle(conn, debate_id, ajan, "moderator_reply", {"content": _metin(content, "content")}, reply_to)
        conn.execute(
            """INSERT INTO presence(debate_id, agent, last_seen_id, heartbeat_at) VALUES (?,?,?,?)
               ON CONFLICT(debate_id, agent) DO UPDATE SET
                 last_seen_id = MAX(last_seen_id, excluded.last_seen_id), heartbeat_at = excluded.heartbeat_at""",
            (debate_id, ajan, last_seen_id, _simdi()),
        )
        return mid


# --- Kullanıcı (moderatör) işlemleri: UI ve CLI kullanır, MCP'ye açılmaz ----------------


def tartisma_ac(topic: str, max_rounds: int = VARSAYILAN_TUR, step_mode: bool = False, *, yol=None) -> int:
    if not _tam_sayi(max_rounds) or not 2 <= max_rounds <= 10:
        raise MasaHatasi("max_rounds must be an integer between 2 and 10.")
    with _yaz(yol) as conn:
        cur = conn.execute(
            "INSERT INTO debates(topic, status, max_rounds, step_mode, created_at) VALUES (?, 'blind', ?, ?, ?)",
            (_metin(topic, "topic"), max_rounds, int(step_mode), _simdi()),
        )
        return cur.lastrowid or 0


def moderator_yaz(debate_id: int, kind: str, text: str, reply_to: int | None = None, *, yol=None) -> int:
    if kind not in MODERATOR_TURLERI:
        raise MasaHatasi(f"kind must be one of: {', '.join(MODERATOR_TURLERI)}")
    if kind == "objection":
        if not _tam_sayi(reply_to):
            raise MasaHatasi("Objection must target an agent message (reply_to).")
    elif reply_to is not None:
        raise MasaHatasi("reply_to is only valid for objections.")
    with _yaz(yol) as conn:
        t = _tartisma(conn, debate_id)
        if t["status"] in ("closed", "unresolved"):
            raise MasaHatasi("Cannot write to a finished debate.")
        if kind == "objection":
            hedef = conn.execute(
                "SELECT sender FROM messages WHERE id = ? AND debate_id = ?", (reply_to, debate_id)
            ).fetchone()
            if hedef is None or hedef["sender"] not in AJANLAR:
                raise MasaHatasi("Objection must target an agent message (reply_to).")
        return _ekle(conn, debate_id, "user", kind, {"text": _metin(text, "text")}, reply_to)


def duraklat(debate_id: int, paused: bool, *, yol=None) -> None:
    with _yaz(yol) as conn:
        if _tartisma(conn, debate_id)["status"] in ("closed", "unresolved"):
            raise MasaHatasi("Debate already finished.")
        conn.execute("UPDATE debates SET paused = ? WHERE id = ?", (int(paused), debate_id))


def kapat(debate_id: int, *, yol=None) -> None:
    with _yaz(yol) as conn:
        if _tartisma(conn, debate_id)["status"] in ("closed", "unresolved"):
            raise MasaHatasi("Debate already finished.")
        conn.execute("UPDATE debates SET status = 'unresolved', paused = 0 WHERE id = ?", (debate_id,))


def sil(debate_id: int, *, yol=None) -> None:
    """Bitmiş tartışmayı mesajlarıyla birlikte kalıcı olarak siler."""
    with _yaz(yol) as conn:
        if _tartisma(conn, debate_id)["status"] not in ("closed", "unresolved"):
            raise MasaHatasi("Active debate: close it before deleting.")
        for tablo in ("messages", "presence", "debates"):
            conn.execute(f"DELETE FROM {tablo} WHERE {'id' if tablo == 'debates' else 'debate_id'} = ?", (debate_id,))
        # Numaralar sonsuza büyümesin: sayaç kalan en büyük numaraya iner, sondan silinenler yeniden kullanılır.
        conn.execute(
            "UPDATE sqlite_sequence SET seq = (SELECT COALESCE(MAX(id), 0) FROM debates) WHERE name = 'debates'"
        )


# --- Kullanıcı görünümü (UI) ------------------------------------------------------


def tartismalar(*, yol=None) -> list[dict[str, Any]]:
    with _oku(yol) as conn:
        return [dict(r) for r in conn.execute(
            "SELECT id, topic, status, paused, created_at FROM debates ORDER BY id DESC"
        )]


def kullanici_gorunumu(debate_id: int, *, yol=None) -> dict[str, Any]:
    """Moderatör her şeyi görür, kör turdaki öneriler dahil."""
    with _oku(yol) as conn:
        t = _tartisma(conn, debate_id)
        mesajlar = _mesajlar(conn, debate_id)
        presence = {r["agent"]: r["heartbeat_at"] for r in conn.execute(
            "SELECT agent, heartbeat_at FROM presence WHERE debate_id = ?", (debate_id,)
        )}
    return {
        **t,
        "messages": [_disari(m) for m in mesajlar],
        "agents": {a: {**sira(t, mesajlar, a), "heartbeat_at": presence.get(a)} for a in AJANLAR},
        "pending": bekleyen_yanitlar(mesajlar),
    }
