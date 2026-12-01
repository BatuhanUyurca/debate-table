"""`masa` komutu.

Ajanlar için:   masa bekle [id] [--after N]   masa gecmis [id]
Kullanıcı için: masa ui | masa ac "konu" | masa araya [id] soru|itiraz|kisit "metin" [--reply-to N]
                masa duraklat|devam|kapat [id] | masa aktif

`masa bekle` arka planda çalıştırılmak içindir: sıra gelince ya da moderatör yazınca JSON basıp
sonlanır, ajanı uyandırır. Beklerken token harcanmaz.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time

from . import db

MODERATOR_TURU = {"soru": "question", "itiraz": "objection", "kisit": "constraint"}


def _yazdir(veri) -> None:
    print(json.dumps(veri, ensure_ascii=False, indent=1))


def _kimlik(arg: str | None) -> str:
    kimlik = arg or os.environ.get("MASA_KIMLIK")
    if not kimlik:
        raise db.MasaHatasi("Kimlik yok: --kimlik claude|gemini ver ya da MASA_KIMLIK ayarla.")
    return kimlik


def _id(arg: int | None) -> int:
    if arg is not None:
        return arg
    aktif = db.aktif_tartisma()
    if aktif is None:
        raise db.MasaHatasi("Aktif tartışma yok.")
    return aktif["id"]


def bekle(debate_id: int, kimlik: str, after: int | None, en_fazla: float, aralik: float = 1.0) -> dict:
    bitis = time.monotonic() + en_fazla
    son_nabiz = 0.0
    while True:
        d = db.durum(debate_id, kimlik, after)
        if d["ready"]:
            return d
        simdi = time.monotonic()
        if simdi - son_nabiz >= 15:
            db.nabiz(debate_id, kimlik)
            son_nabiz = simdi
        if simdi >= bitis:
            # Sonsuza kadar asılı kalmasın; ajan isterse aynı --after ile tekrar başlatır.
            return {**d, "state": "timeout"}
        time.sleep(aralik)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # pyright: ignore  # Windows konsolu Türkçe karakterde patlamasın

    p = argparse.ArgumentParser(prog="masa")
    alt = p.add_subparsers(dest="komut", required=True)

    b = alt.add_parser("bekle", help="Sıra gelene ya da moderatör yazana kadar bekle (arka planda çalıştır)")
    b.add_argument("id", type=int, nargs="?")
    b.add_argument("--after", type=int, help="Son masa bekle çıktısındaki next_after")
    b.add_argument("--kimlik")
    b.add_argument("--en-fazla", type=float, default=1800, help="Saniye; sonra state=timeout ile çıkar")

    g = alt.add_parser("gecmis", help="Tartışmanın tamamı (salt okunur)")
    g.add_argument("id", type=int, nargs="?")
    g.add_argument("--kimlik")

    a = alt.add_parser("ac", help="Yeni tartışma aç")
    a.add_argument("konu")
    a.add_argument("--tur", type=int, default=db.VARSAYILAN_TUR)
    a.add_argument("--adim", action="store_true", help="Her turdan sonra duraklat")

    r = alt.add_parser("araya", help="Moderatör olarak araya gir")
    r.add_argument("id", type=int, nargs="?")
    r.add_argument("tur", choices=list(MODERATOR_TURU))
    r.add_argument("metin")
    r.add_argument("--reply-to", type=int)

    for ad in ("duraklat", "devam", "kapat"):
        alt.add_parser(ad).add_argument("id", type=int, nargs="?")
    alt.add_parser("aktif")
    u = alt.add_parser("ui", help="Moderatör arayüzünü tarayıcıda aç")
    u.add_argument("--port", type=int, default=8765)
    u.add_argument("--acma", action="store_true", help="Tarayıcıyı otomatik açma")

    x = p.parse_args(argv)
    try:
        if x.komut == "bekle":
            _yazdir(bekle(_id(x.id), _kimlik(x.kimlik), x.after, x.en_fazla))
        elif x.komut == "gecmis":
            _yazdir(db.gecmis(_id(x.id), _kimlik(x.kimlik)))
        elif x.komut == "ac":
            _yazdir({"debate_id": db.tartisma_ac(x.konu, x.tur, x.adim)})
        elif x.komut == "araya":
            _yazdir({"message_id": db.moderator_yaz(_id(x.id), MODERATOR_TURU[x.tur], x.metin, x.reply_to)})
        elif x.komut in ("duraklat", "devam"):
            db.duraklat(_id(x.id), x.komut == "duraklat")
            _yazdir({"ok": True})
        elif x.komut == "kapat":
            db.kapat(_id(x.id))
            _yazdir({"ok": True})
        elif x.komut == "aktif":
            _yazdir(db.aktif_tartisma())
        elif x.komut == "ui":
            from . import ui

            ui.calistir(x.port, not x.acma)
    except db.MasaHatasi as e:
        _yazdir({"error": str(e)})
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
