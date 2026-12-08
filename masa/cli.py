"""`debate` komutu.

Ajanlar için:   debate wait [id] [--after N]   debate history [id]
Kullanıcı için: debate ui | debate open "topic" | debate intervene [id] question|objection|constraint "text" [--reply-to N]
                debate pause|resume|close [id] | debate delete id | debate active

`debate wait` arka planda çalıştırılmak içindir: sıra gelince ya da moderatör yazınca JSON basıp
sonlanır, ajanı uyandırır. Beklerken token harcanmaz.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time

from . import db


def _yazdir(veri) -> None:
    print(json.dumps(veri, ensure_ascii=False, indent=1))


def _kimlik(arg: str | None) -> str:
    kimlik = arg or os.environ.get("DEBATE_IDENTITY")
    if not kimlik:
        raise db.MasaHatasi("No identity: pass --identity claude|gemini or set DEBATE_IDENTITY.")
    return kimlik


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


def bekle(debate_id: int, kimlik: str, after: int | None, en_fazla: float, aralik: float = 1.0) -> dict:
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
            return d
        if simdi >= bitis:
            # Sonsuza kadar asılı kalmasın; ajan isterse aynı --after ile tekrar başlatır.
            return {**d, "state": "timeout"}
        time.sleep(aralik)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # pyright: ignore  # Windows konsolu Türkçe karakterde patlamasın

    p = argparse.ArgumentParser(prog="debate")
    alt = p.add_subparsers(dest="komut", required=True)

    b = alt.add_parser("wait", help="Wait until it is your turn or the moderator writes (run in the background)")
    b.add_argument("id", type=int, nargs="?")
    b.add_argument("--after", type=int, help="next_after from the last debate wait output")
    b.add_argument("--identity")
    b.add_argument("--max-wait", type=float, default=1800, help="Seconds; then exits with state=timeout")

    g = alt.add_parser("history", help="The whole debate (read-only)")
    g.add_argument("id", type=int, nargs="?")
    g.add_argument("--identity")

    a = alt.add_parser("open", help="Open a new debate")
    a.add_argument("topic")
    a.add_argument("--rounds", type=int, default=db.VARSAYILAN_TUR)
    a.add_argument("--step", action="store_true", help="Pause after every round")

    r = alt.add_parser("intervene", help="Step in as the moderator")
    r.add_argument("id", type=int, nargs="?")
    r.add_argument("kind", choices=db.MODERATOR_TURLERI)
    r.add_argument("text")
    r.add_argument("--reply-to", type=int)

    for ad in ("pause", "resume", "close"):
        alt.add_parser(ad).add_argument("id", type=int, nargs="?")
    # Kalıcı silme: numara zorunlu, "tek aktif tartışma" tahmini yapılmaz.
    alt.add_parser("delete", help="Permanently delete a finished debate").add_argument("id", type=int)
    alt.add_parser("active", help="List the active debates")
    u = alt.add_parser("ui", help="Open the moderator UI in the browser")
    u.add_argument("--port", type=int, default=8765)
    u.add_argument("--no-browser", action="store_true", help="Do not open the browser automatically")

    x = p.parse_args(argv)
    try:
        if x.komut == "wait":
            _yazdir(bekle(_id(x.id), _kimlik(x.identity), x.after, x.max_wait))
        elif x.komut == "history":
            _yazdir(db.gecmis(_id(x.id), _kimlik(x.identity)))
        elif x.komut == "open":
            _yazdir({"debate_id": db.tartisma_ac(x.topic, x.rounds, x.step)})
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
        elif x.komut == "ui":
            from . import ui

            ui.calistir(x.port, not x.no_browser)
    except db.MasaHatasi as e:
        _yazdir({"error": str(e)})
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
