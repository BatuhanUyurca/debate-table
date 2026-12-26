"""Tartışma Masası veritabanı ve kuralları.

Durumun tek sahibi bu modüldür. Tur sırası saklanmaz, mesajlardan hesaplanır (`sira`).
Böylece kayıtlı durum ile mesajlar birbirinden kopamaz.
"""

from __future__ import annotations

import json
import math
import os
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

VARSAYILAN_KOLTUKLAR = ("claude", "gemini")
YASAKLI_KIMLIKLER = frozenset({"user", "moderator", "all", "system"})
_KIMLIK_RE = re.compile(r"^[a-z][a-z0-9_-]{0,31}$")
MAX_MESAJ_BAYT = 8192
VARSAYILAN_TUR = 4

ONERI_ALANLARI = ("proposal", "assumptions", "risks", "falsification")
TUTUMLAR = ("katiliyorum", "kismen", "karsiyim")
MODERATOR_TURLERI = ("question", "objection", "constraint")

# Tartışma açılış şablonları (boş string = şablonsuz serbest tartışma).
TARTISMA_SABLONLARI: dict[str, dict[str, str]] = {
    "architecture": {
        "label_en": "Architecture Decision",
        "label_tr": "Mimari Karar",
        "guidance": "Compare architectural options on maintainability, operational cost, migration path, and reversibility.",
    },
    "critique": {
        "label_en": "Design Critique",
        "label_tr": "Tasarım Eleştirisi",
        "guidance": "Evaluate the proposed design for hidden assumptions, edge cases, failure modes, and simpler alternatives.",
    },
    "tradeoff": {
        "label_en": "Trade-off Analysis",
        "label_tr": "Trade-off",
        "guidance": "Make trade-offs explicit across latency, complexity, cost, and team velocity; state what each option sacrifices.",
    },
}

# Her `debate wait` çıktısında o turun kuralı tekrar verilir (context sıkışmasına karşı).
SABLONLAR = {
    "submit_proposal": "Blind round 1: propose without seeing the other side. Fields: proposal, assumptions, risks, "
    "falsification (I would be wrong if ...).",
    "post_argument": "First sum up the other side's strongest point in one sentence, then write your strongest "
    "objection. If you change your mind, say why. Fill in agrees/disagrees. stance: katiliyorum = agree, "
    "kismen = partly, karsiyim = disagree. Leave sources empty if you have none.",
    "propose_final": "Final summary in 3 parts: agreed / remaining disagreements / decisions left to the user. "
    "Do not force agreement.",
    "respond_final": "Approve the other side's final summary or reject it with a reason.",
    "moderator_reply": "The user asked you a question or objected to your argument: answer directly. "
    "This reply does not change the turn order.",
}
DIL_KURALI = " Write in the language of the debate topic, or the one the moderator uses or asks for."
SABLONLAR = {eylem: metin + DIL_KURALI for eylem, metin in SABLONLAR.items()}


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


SEMA_SURUMU = 4

SEMA_DEYIMLERI = (
    """CREATE TABLE IF NOT EXISTS debates (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        topic TEXT NOT NULL,
        status TEXT NOT NULL,            -- blind | debating | final_proposed | closed | unresolved
        paused INTEGER NOT NULL DEFAULT 0,
        step_mode INTEGER NOT NULL DEFAULT 0,  -- 1: her tur sonunda duraklar, kullanıcı devam ettirir
        max_rounds INTEGER NOT NULL,
        seat_a TEXT NOT NULL DEFAULT 'claude',
        seat_b TEXT NOT NULL DEFAULT 'gemini',
        context TEXT NOT NULL DEFAULT '',
        context_files TEXT NOT NULL DEFAULT '[]',
        template TEXT NOT NULL DEFAULT '',
        decision_note TEXT NOT NULL DEFAULT '',
        decision_at TEXT,
        created_at TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        debate_id INTEGER NOT NULL REFERENCES debates(id),
        sender TEXT NOT NULL,            -- user | <seat_a> | <seat_b>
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


def _sabit_check_var_mi(conn: sqlite3.Connection, tablo: str) -> bool:
    row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = ?",
        (tablo,),
    ).fetchone()
    if row is None or not row["sql"]:
        return False
    sql = row["sql"].lower()
    return "check" in sql and ("claude" in sql or "gemini" in sql)


def _check_kisitlarini_kaldir(conn: sqlite3.Connection) -> None:
    if _sabit_check_var_mi(conn, "messages"):
        conn.execute(
            """CREATE TABLE messages_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                debate_id INTEGER NOT NULL REFERENCES debates(id),
                sender TEXT NOT NULL,
                kind TEXT NOT NULL,
                body TEXT NOT NULL,
                reply_to INTEGER REFERENCES messages(id),
                created_at TEXT NOT NULL
            )"""
        )
        conn.execute(
            """INSERT INTO messages_new(id, debate_id, sender, kind, body, reply_to, created_at)
               SELECT id, debate_id, sender, kind, body, reply_to, created_at FROM messages"""
        )
        conn.execute("DROP TABLE messages")
        conn.execute("ALTER TABLE messages_new RENAME TO messages")
        conn.execute("CREATE INDEX IF NOT EXISTS messages_debate ON messages(debate_id, id)")

    if _sabit_check_var_mi(conn, "presence"):
        conn.execute(
            """CREATE TABLE presence_new (
                debate_id INTEGER NOT NULL,
                agent TEXT NOT NULL,
                last_seen_id INTEGER NOT NULL DEFAULT 0,
                heartbeat_at TEXT,
                PRIMARY KEY (debate_id, agent),
                FOREIGN KEY (debate_id) REFERENCES debates(id) ON DELETE CASCADE
            )"""
        )
        conn.execute(
            """INSERT INTO presence_new(debate_id, agent, last_seen_id, heartbeat_at)
               SELECT debate_id, agent, last_seen_id, heartbeat_at FROM presence"""
        )
        conn.execute("DROP TABLE presence")
        conn.execute("ALTER TABLE presence_new RENAME TO presence")


def _baglan(yol: Path | None = None) -> sqlite3.Connection:
    yol = yol or db_yolu()
    yol.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(yol, timeout=10, isolation_level=None)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA busy_timeout=10000")
        conn.execute("PRAGMA foreign_keys=ON")
        surum = conn.execute("PRAGMA user_version").fetchone()[0]
        if surum > SEMA_SURUMU:
            raise MasaHatasi(
                f"Database schema v{surum} is newer than this version supports (v{SEMA_SURUMU}). Update debate-table."
            )
        if surum < SEMA_SURUMU:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA foreign_keys=OFF")
            try:
                conn.execute("BEGIN IMMEDIATE")
                try:
                    if conn.execute("PRAGMA user_version").fetchone()[0] < SEMA_SURUMU:
                        for deyim in SEMA_DEYIMLERI:
                            conn.execute(deyim)
                        sutunlar = {r[1] for r in conn.execute("PRAGMA table_info(debates)")}
                        ek_sutunlar = (
                            ("step_mode", "INTEGER NOT NULL DEFAULT 0"),
                            ("seat_a", "TEXT NOT NULL DEFAULT 'claude'"),
                            ("seat_b", "TEXT NOT NULL DEFAULT 'gemini'"),
                            ("context", "TEXT NOT NULL DEFAULT ''"),
                            ("context_files", "TEXT NOT NULL DEFAULT '[]'"),
                            ("template", "TEXT NOT NULL DEFAULT ''"),
                            ("decision_note", "TEXT NOT NULL DEFAULT ''"),
                            ("decision_at", "TEXT"),
                        )
                        for ad, tanim in ek_sutunlar:
                            if ad not in sutunlar:
                                conn.execute(f"ALTER TABLE debates ADD COLUMN {ad} {tanim}")
                        conn.execute(
                            "DELETE FROM presence WHERE debate_id NOT IN (SELECT id FROM debates)"
                        )
                        _check_kisitlarini_kaldir(conn)
                        conn.execute(f"PRAGMA user_version={SEMA_SURUMU}")
                    conn.execute("COMMIT")
                except BaseException:
                    if conn.in_transaction:
                        conn.execute("ROLLBACK")
                    raise
            finally:
                conn.execute("PRAGMA foreign_keys=ON")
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
        conn.execute("BEGIN")  # bütün SELECT'ler aynı anı görsün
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


def kimlik_dogrula(kim: str) -> str:
    if not isinstance(kim, str):
        raise MasaHatasi("Invalid identity: must be a non-empty string.")
    temiz = kim.strip()
    if not temiz or not _KIMLIK_RE.match(temiz):
        raise MasaHatasi(
            f"Invalid identity {kim!r}: must match ^[a-z][a-z0-9_-]{{0,31}}$ "
            "(lowercase ASCII letters, digits, '_' or '-', starting with a letter)."
        )
    if temiz in YASAKLI_KIMLIKLER:
        raise MasaHatasi(f"Invalid identity {temiz!r}: reserved name.")
    return temiz


def koltuklari_dogrula(seats: tuple[str, str] | list[str] | None) -> tuple[str, str]:
    if seats is None:
        return VARSAYILAN_KOLTUKLAR
    if not isinstance(seats, (list, tuple)) or len(seats) != 2:
        raise MasaHatasi("seats must be a 2-item list or tuple of distinct participant identities.")
    a = kimlik_dogrula(seats[0])
    b = kimlik_dogrula(seats[1])
    if a == b:
        raise MasaHatasi(f"seats must contain 2 distinct identities (got duplicate {a!r}).")
    return (a, b)


def _koltuklar(tartisma: dict[str, Any]) -> tuple[str, str]:
    seat_a = tartisma.get("seat_a") or VARSAYILAN_KOLTUKLAR[0]
    seat_b = tartisma.get("seat_b") or VARSAYILAN_KOLTUKLAR[1]
    return (seat_a, seat_b)


def _katilimci(tartisma: dict[str, Any], ajan: str) -> str:
    ajan = kimlik_dogrula(ajan)
    koltuklar = _koltuklar(tartisma)
    if ajan not in koltuklar:
        raise MasaHatasi(
            f"Identity {ajan!r} is not a participant in debate #{tartisma['id']} "
            f"(seats: {koltuklar[0]!r}, {koltuklar[1]!r})."
        )
    return ajan


def _diger(ajan: str, koltuklar: tuple[str, str] = VARSAYILAN_KOLTUKLAR) -> str:
    return koltuklar[1] if ajan == koltuklar[0] else koltuklar[0]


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


def _dosya_listesi_coz(ham: Any) -> list[str]:
    if isinstance(ham, list):
        return ham
    if not ham:
        return []
    try:
        veri = json.loads(ham)
    except (TypeError, ValueError):
        return []
    return veri if isinstance(veri, list) else []


def _tartisma(conn: sqlite3.Connection, debate_id: int) -> dict[str, Any]:
    try:
        row = conn.execute("SELECT * FROM debates WHERE id = ?", (debate_id,)).fetchone()
    except OverflowError:  # SQLite tamsayı sınırını aşan numara
        row = None
    if row is None:
        raise MasaHatasi(f"Debate not found: {debate_id}")
    veri = dict(row)
    veri["context_files"] = _dosya_listesi_coz(veri.get("context_files"))
    koltuklar = _koltuklar(veri)
    veri["seat_a"], veri["seat_b"] = koltuklar
    veri["seats"] = list(koltuklar)
    return veri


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


def bekleyen_yanitlar(
    mesajlar: list[dict[str, Any]],
    koltuklar: tuple[str, str] = VARSAYILAN_KOLTUKLAR,
) -> dict[str, list[int]]:
    """Her ajanın yanıtlamak zorunda olduğu moderatör mesajları.

    Soru: iki ajan da yanıtlar. İtiraz (reply_to): yalnızca itiraz edilen mesajın sahibi.
    Kısıt: kimse yanıtlamak zorunda değil.
    """
    sahibi = {m["id"]: m["sender"] for m in mesajlar}
    yanitlandi = {
        (m["sender"], m["reply_to"]) for m in mesajlar if m["kind"] == "moderator_reply"
    }
    bekleyen: dict[str, list[int]] = {a: [] for a in koltuklar}
    for m in mesajlar:
        if m["sender"] != "user":
            continue
        if m["kind"] == "question":
            zorunlu = koltuklar
        elif m["kind"] == "objection":
            zorunlu = (sahibi.get(m["reply_to"]),)
        else:
            continue
        for ajan in zorunlu:
            if ajan in koltuklar and (ajan, m["id"]) not in yanitlandi:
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
    koltuklar = _koltuklar(tartisma)
    oneriler = [m for m in mesajlar if m["kind"] == "proposal"]
    konusmalar = sum(1 for m in mesajlar if m["kind"] in ("argument", "final"))
    tur = 1 if tartisma["status"] == "blind" or len(oneriler) < len(koltuklar) else 2 + konusmalar // 2
    bos = {"action": None, "round": tur, "can_finalize": False}
    if tartisma["status"] in ("closed", "unresolved") or tartisma["paused"]:
        return bos

    bekleyen = bekleyen_yanitlar(mesajlar, koltuklar)
    if bekleyen.get(ajan):
        return {**bos, "action": "moderator_reply"}
    if any(bekleyen.values()):
        return bos

    if tartisma["status"] == "blind":
        gonderdi = any(m["sender"] == ajan for m in oneriler)
        return {**bos, "action": None if gonderdi else "submit_proposal"}

    ilk = oneriler[0]["sender"]
    konusan = ilk if konusmalar % 2 == 0 else _diger(ilk, koltuklar)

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


def _sablon_rehberi(sablon: str) -> str:
    return TARTISMA_SABLONLARI[sablon]["guidance"] if sablon in TARTISMA_SABLONLARI else ""


def durum(debate_id: int, ajan: str, after: int | None = None, *, yol: Path | None = None) -> dict[str, Any]:
    """Ajanın şu anki görünümü. `ready` True ise `debate wait` sonlanır.

    `after` verilmezse sunucunun dayanıklı cursor'ı (son yazmada görülen id) kullanılır;
    çökme sonrası kurtarma böyle çalışır.
    """
    ajan = kimlik_dogrula(ajan)
    with _oku(yol) as conn:
        t = _tartisma(conn, debate_id)
        _katilimci(t, ajan)
        mesajlar = _mesajlar(conn, debate_id)
        if after is None:
            row = conn.execute(
                "SELECT last_seen_id FROM presence WHERE debate_id = ? AND agent = ?",
                (debate_id, ajan),
            ).fetchone()
            after = row["last_seen_id"] if row else 0
    assert after is not None

    koltuklar = _koltuklar(t)
    gorunen = [
        m for m in mesajlar if m["id"] > after and m["sender"] != ajan and _gorunur(t, m, ajan)
    ]
    son = max([after] + [m["id"] for m in gorunen])
    # Kör turda gizlenenleri `after` çoktan geçmiş olabilir (araya moderatör mesajı girdiyse).
    # Kör tur bitince, ajan ikinci önerinin id'sini geçmediyse onları ayrıca ver.
    oneriler = [m for m in mesajlar if m["kind"] == "proposal"]
    if t["status"] != "blind" and len(oneriler) == len(koltuklar):
        ikinci = oneriler[-1]["id"]
        if after < ikinci:
            gizliydi = [
                m for m in mesajlar
                if m["id"] <= ikinci and m["sender"] != ajan and m["kind"] in KOR_GIZLI and m not in gorunen
            ]
            gorunen = gizliydi + gorunen
            son = max(son, ikinci)

    s = sira(t, mesajlar, ajan)
    if s["action"] == "moderator_reply":
        # Duraklatmada görülüp cursor'ın geçtiği soruyu yeniden ver: reply_to için numarası gerekir.
        bekleyen = bekleyen_yanitlar(mesajlar, koltuklar)[ajan]
        gorunen = [m for m in mesajlar if m["id"] in bekleyen and m not in gorunen] + gorunen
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
        "seats": t["seats"],
        "status": t["status"],
        "paused": bool(t["paused"]),
        "round": s["round"],
        "max_rounds": t["max_rounds"],
        "action": s["action"],
        "can_finalize": s["can_finalize"],
        "template": SABLONLAR.get(s["action"] or ""),
        "debate_template": t["template"],
        "debate_template_guidance": _sablon_rehberi(t["template"]),
        "context": t["context"],
        "context_files": t["context_files"],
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
    ajan = kimlik_dogrula(ajan)
    with _oku(yol) as conn:
        t = _tartisma(conn, debate_id)
        _katilimci(t, ajan)
        mesajlar = _mesajlar(conn, debate_id)
    return {
        "debate_id": debate_id,
        "topic": t["topic"],
        "seats": t["seats"],
        "status": t["status"],
        "template": t["template"],
        "debate_template": t["template"],
        "debate_template_guidance": _sablon_rehberi(t["template"]),
        "context": t["context"],
        "context_files": t["context_files"],
        "decision_note": t["decision_note"],
        "decision_at": t["decision_at"],
        "messages": [_disari(m) for m in mesajlar if _gorunur(t, m, ajan)],
    }


def nabiz(debate_id: int, ajan: str, *, yol: Path | None = None) -> None:
    ajan = kimlik_dogrula(ajan)
    with _yaz(yol) as conn:
        t = _tartisma(conn, debate_id)
        _katilimci(t, ajan)
        conn.execute(
            """INSERT INTO presence(debate_id, agent, heartbeat_at) VALUES (?,?,?)
               ON CONFLICT(debate_id, agent) DO UPDATE SET heartbeat_at = excluded.heartbeat_at""",
            (debate_id, ajan, _simdi()),
        )


def aktif_tartismalar(*, yol: Path | None = None) -> list[dict[str, Any]]:
    with _oku(yol) as conn:
        return [
            {
                **dict(r),
                "context_files": _dosya_listesi_coz(r["context_files"]),
                "seats": [r["seat_a"], r["seat_b"]],
            }
            for r in conn.execute(
                "SELECT * FROM debates WHERE status NOT IN ('closed','unresolved') ORDER BY id DESC"
            )
        ]


def tartisma_sec(debate_id: int | None) -> int:
    """Numara verilmediyse tek aktif tartışmayı seçer."""
    if debate_id is not None:
        return debate_id
    aktif = aktif_tartismalar()
    if not aktif:
        raise MasaHatasi("No active debate.")
    if len(aktif) > 1:
        liste = "; ".join(f"#{d['id']} {d['topic'][:50]}" for d in aktif)
        raise MasaHatasi(f"Several active debates ({liste}). Pass the debate id.")
    return aktif[0]["id"]


def bekleme_suresi_dogrula(max_wait: Any) -> float:
    if (
        isinstance(max_wait, bool)
        or not isinstance(max_wait, (int, float))
        or not math.isfinite(max_wait)
        or max_wait < 0
    ):
        raise MasaHatasi("max_wait must be a finite non-negative number.")
    return max_wait


# --- Ajan yazma işlemleri ----------------------------------------------------------


@contextmanager
def _ajan_yazmasi(debate_id: int, ajan: str, last_seen_id: int, beklenen: str | None, yol: Path | None):
    """Ortak kontroller: sıra, CAS, cursor. Gövdeyi çağıran ekler. `beklenen` None ise sıra aranmaz."""
    ajan = kimlik_dogrula(ajan)
    if not _tam_sayi(last_seen_id) or last_seen_id < 0:
        raise MasaHatasi("last_seen_id must be a non-negative integer (next_after from `debate wait`).")
    with _yaz(yol) as conn:
        t = _tartisma(conn, debate_id)
        _katilimci(t, ajan)
        if t["status"] in ("closed", "unresolved"):
            raise MasaHatasi("Debate is closed.")
        if t["paused"]:
            raise MasaHatasi("Debate is paused. Wait again and resend this when it is your turn.")
        mesajlar = _mesajlar(conn, debate_id)
        _last_seen_dogrula(last_seen_id, mesajlar)
        gorunmemis = [
            m for m in mesajlar if m["sender"] == "user" and m["id"] > last_seen_id
        ]
        if gorunmemis:
            raise BayatYazma([_disari(m) for m in gorunmemis])
        if beklenen is not None:
            s = sira(t, mesajlar, ajan)
            if s["action"] != beklenen and not (beklenen == "propose_final" and s["can_finalize"]):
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
        if sum(1 for m in mesajlar if m["kind"] == "proposal") + 1 == len(_koltuklar(t)):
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


def _final_ozet_sentezle(
    agreed: list[str],
    disagreements: list[str],
    user_decisions: list[str],
) -> str:
    bolumler: list[str] = []
    for baslik, maddeler in (
        ("Agreed", agreed),
        ("Disagreements", disagreements),
        ("User Decisions", user_decisions),
    ):
        if maddeler:
            satirlar = "\n".join(f"- {m}" for m in maddeler)
            bolumler.append(f"## {baslik}\n{satirlar}")
    return "\n\n".join(bolumler)


def final_oner(
    debate_id,
    ajan,
    last_seen_id,
    content: str = "",
    *,
    agreed: list[str] | None = None,
    disagreements: list[str] | None = None,
    user_decisions: list[str] | None = None,
    yol=None,
) -> int:
    if content is None:
        ham_icerik = ""
    elif isinstance(content, str):
        ham_icerik = content.strip()
    else:
        raise MasaHatasi("'content' must be a string.")

    yapisal_var = any(x is not None for x in (agreed, disagreements, user_decisions))
    anlasilan = _madde_listesi(agreed, "agreed")
    anlasmazlik = _madde_listesi(disagreements, "disagreements")
    kararlar = _madde_listesi(user_decisions, "user_decisions")

    if not ham_icerik:
        ham_icerik = _final_ozet_sentezle(anlasilan, anlasmazlik, kararlar)
    if not ham_icerik:
        raise MasaHatasi(
            "Final proposal requires non-empty 'content' or at least one item in agreed, disagreements, or user_decisions."
        )

    govde: dict[str, Any] = {"content": ham_icerik}
    if yapisal_var:
        govde["agreed"] = anlasilan
        govde["disagreements"] = anlasmazlik
        govde["user_decisions"] = kararlar

    with _ajan_yazmasi(debate_id, ajan, last_seen_id, "propose_final", yol) as (conn, t, m):
        mid = _ekle(conn, debate_id, ajan, "final", govde)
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
    if not _tam_sayi(reply_to):
        raise MasaHatasi("reply_to must reference a moderator question or objection.")
    with _ajan_yazmasi(debate_id, ajan, last_seen_id, None, yol) as (conn, _, mesajlar):
        hedef = next((m for m in mesajlar if m["id"] == reply_to), None)
        if hedef is None or hedef["sender"] != "user" or hedef["kind"] not in ("question", "objection"):
            raise MasaHatasi("reply_to must reference a moderator question or objection.")
        if any(
            m["kind"] == "moderator_reply" and m["sender"] == ajan and m["reply_to"] == reply_to
            for m in mesajlar
        ):
            raise MasaHatasi("You already replied to this moderator message.")
        return _ekle(conn, debate_id, ajan, "moderator_reply", {"content": _metin(content, "content")}, reply_to)


# --- Kullanıcı (moderatör) işlemleri: UI ve CLI kullanır, MCP'ye açılmaz ----------------


def tartisma_ac(
    topic: str,
    max_rounds: int = VARSAYILAN_TUR,
    step_mode: bool = False,
    *,
    seats: tuple[str, str] | list[str] | None = None,
    context: str = "",
    context_files: list[str] | None = None,
    template: str = "",
    constraints: list[str] | None = None,
    yol=None,
) -> int:
    if not _tam_sayi(max_rounds) or not 2 <= max_rounds <= 10:
        raise MasaHatasi("max_rounds must be an integer between 2 and 10.")
    seat_a, seat_b = koltuklari_dogrula(seats)
    if context is None:
        baglam = ""
    elif isinstance(context, str):
        baglam = context.strip()
    else:
        raise MasaHatasi("'context' must be a string.")
    dosyalar = _madde_listesi(context_files, "context_files")
    if template is None:
        sablon = ""
    elif isinstance(template, str):
        sablon = template.strip()
    else:
        raise MasaHatasi("'template' must be a string.")
    if sablon and sablon not in TARTISMA_SABLONLARI:
        raise MasaHatasi(f"template must be empty or one of: {', '.join(TARTISMA_SABLONLARI)}")
    kisitlar = _madde_listesi(constraints, "constraints")
    konu = _metin(topic, "topic")
    with _yaz(yol) as conn:
        cur = conn.execute(
            """INSERT INTO debates(
                   topic, status, max_rounds, step_mode,
                   seat_a, seat_b,
                   context, context_files, template, created_at
               ) VALUES (?, 'blind', ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                konu,
                max_rounds,
                int(step_mode),
                seat_a,
                seat_b,
                baglam,
                json.dumps(dosyalar, ensure_ascii=False),
                sablon,
                _simdi(),
            ),
        )
        did = cur.lastrowid or 0
        for kisit in kisitlar:
            _ekle(conn, did, "user", "constraint", {"text": kisit})
        return did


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
            hedef = next((m for m in _mesajlar(conn, debate_id) if m["id"] == reply_to), None)
            if hedef is None or hedef["sender"] not in _koltuklar(t):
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


def karar_notu_yaz(debate_id: int, note: str, *, yol: Path | None = None) -> dict[str, Any]:
    """Bitmiş tartışmaya moderatörün nihai karar notunu yazar (boş string notu temizler)."""
    if not isinstance(note, str):
        raise MasaHatasi("'note' must be a string.")
    temiz = note.strip()
    with _yaz(yol) as conn:
        t = _tartisma(conn, debate_id)
        if t["status"] not in ("closed", "unresolved"):
            raise MasaHatasi("Final decision note can only be set on a finished debate.")
        zaman = _simdi() if temiz else None
        conn.execute(
            "UPDATE debates SET decision_note = ?, decision_at = ? WHERE id = ?",
            (temiz, zaman, debate_id),
        )
        return {"debate_id": debate_id, "decision_note": temiz, "decision_at": zaman}


def sil(debate_id: int, *, yol=None) -> None:
    """Bitmiş tartışmayı mesajlarıyla birlikte kalıcı olarak siler."""
    with _yaz(yol) as conn:
        if _tartisma(conn, debate_id)["status"] not in ("closed", "unresolved"):
            raise MasaHatasi("Active debate: close it before deleting.")
        for tablo in ("messages", "presence", "debates"):
            conn.execute(f"DELETE FROM {tablo} WHERE {'id' if tablo == 'debates' else 'debate_id'} = ?", (debate_id,))


# --- Kullanıcı görünümü (UI) ------------------------------------------------------


def tartismalar(*, yol=None) -> list[dict[str, Any]]:
    with _oku(yol) as conn:
        rows = conn.execute(
            "SELECT id, topic, status, paused, template, seat_a, seat_b, created_at FROM debates ORDER BY id DESC"
        ).fetchall()
        return [
            {
                "id": r["id"],
                "topic": r["topic"],
                "status": r["status"],
                "paused": r["paused"],
                "template": r["template"],
                "seats": [r["seat_a"], r["seat_b"]],
                "created_at": r["created_at"],
            }
            for r in rows
        ]


def kullanici_gorunumu(debate_id: int, *, yol=None) -> dict[str, Any]:
    """Moderatör her şeyi görür, kör turdaki öneriler dahil."""
    with _oku(yol) as conn:
        t = _tartisma(conn, debate_id)
        mesajlar = _mesajlar(conn, debate_id)
        presence = {r["agent"]: r["heartbeat_at"] for r in conn.execute(
            "SELECT agent, heartbeat_at FROM presence WHERE debate_id = ?", (debate_id,)
        )}
    koltuklar = _koltuklar(t)
    return {
        **t,
        "messages": [_disari(m) for m in mesajlar],
        "agents": {a: {**sira(t, mesajlar, a), "heartbeat_at": presence.get(a)} for a in koltuklar},
        "pending": bekleyen_yanitlar(mesajlar, koltuklar),
    }
