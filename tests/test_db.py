import pytest

from masa import db

ONERI = {
    "proposal": "X yap",
    "assumptions": "A",
    "risks": "R",
    "falsification": "F",
    "sources": [],
}


@pytest.fixture
def yol(tmp_path):
    return tmp_path / "masa.db"


def _bekle(yol, did, ajan, after=None):
    return db.durum(did, ajan, after, yol=yol)


def _kor_tur(yol, did):
    for ajan in ("claude", "gemini"):
        db.oneri_gonder(did, ajan, _bekle(yol, did, ajan)["next_after"], ONERI, yol=yol)


def test_kor_turda_karsi_oneri_gizli_ve_kacirilmaz(yol):
    did = db.tartisma_ac("konu", yol=yol)
    db.oneri_gonder(did, "claude", 0, ONERI, yol=yol)
    kisit = db.moderator_yaz(did, "constraint", "bütçe 0", yol=yol)

    g = _bekle(yol, did, "gemini")
    assert [m["kind"] for m in g["messages"]] == ["constraint"]
    assert g["next_after"] == kisit  # gizli önerinin id'si geçildi

    db.oneri_gonder(did, "gemini", g["next_after"], ONERI, yol=yol)
    g = _bekle(yol, did, "gemini", g["next_after"])
    # Yine de kör tur bitince karşı öneri teslim edilir, bir kez.
    assert any(m["kind"] == "proposal" and m["from"] == "claude" for m in g["messages"])
    tekrar = _bekle(yol, did, "gemini", g["next_after"])
    assert not any(m["kind"] == "proposal" for m in tekrar["messages"])


def test_sira_donusumlu_ve_final_zorunlu(yol):
    did = db.tartisma_ac("konu", max_rounds=2, yol=yol)
    _kor_tur(yol, did)
    c = _bekle(yol, did, "claude")
    assert c["action"] == "post_argument" and not c["can_finalize"]
    assert _bekle(yol, did, "gemini")["state"] == "wait"

    db.arguman_gonder(did, "claude", c["next_after"], "a", "kismen", yol=yol)
    g = _bekle(yol, did, "gemini")
    db.arguman_gonder(did, "gemini", g["next_after"], "b", "karsiyim", yol=yol)

    c = _bekle(yol, did, "claude")
    assert c["action"] == "propose_final"
    with pytest.raises(db.MasaHatasi):
        db.arguman_gonder(did, "claude", c["next_after"], "c", "kismen", yol=yol)
    db.final_oner(did, "claude", c["next_after"], "özet", yol=yol)

    g = _bekle(yol, did, "gemini")
    assert g["action"] == "respond_final"
    assert db.final_yanitla(did, "gemini", g["next_after"], True, yol=yol) == "closed"
    assert _bekle(yol, did, "claude")["state"] == "finished"


def test_red_son_turda_uzlasmazlikla_biter(yol):
    did = db.tartisma_ac("konu", max_rounds=2, yol=yol)
    _kor_tur(yol, did)
    for ajan in ("claude", "gemini"):
        db.arguman_gonder(did, ajan, _bekle(yol, did, ajan)["next_after"], "x", "kismen", yol=yol)
    db.final_oner(did, "claude", _bekle(yol, did, "claude")["next_after"], "özet", yol=yol)
    with pytest.raises(db.MasaHatasi):  # gerekçesiz red olmaz
        db.final_yanitla(did, "gemini", _bekle(yol, did, "gemini")["next_after"], False, yol=yol)
    sonuc = db.final_yanitla(
        did, "gemini", _bekle(yol, did, "gemini")["next_after"], False, "katılmıyorum", yol=yol
    )
    assert sonuc == "unresolved"


def test_cas_bayat_yazmayi_reddeder(yol):
    did = db.tartisma_ac("konu", yol=yol)
    _kor_tur(yol, did)
    eski = _bekle(yol, did, "claude")["next_after"]
    db.moderator_yaz(did, "constraint", "bütçe 0", yol=yol)
    with pytest.raises(db.BayatYazma) as e:
        db.arguman_gonder(did, "claude", eski, "a", "kismen", yol=yol)
    assert e.value.yeni[0]["body"]["text"] == "bütçe 0"


def test_cift_gonderim_tur_kontroluyle_reddedilir(yol):
    did = db.tartisma_ac("konu", yol=yol)
    _kor_tur(yol, did)
    after = _bekle(yol, did, "claude")["next_after"]
    db.arguman_gonder(did, "claude", after, "a", "kismen", yol=yol)
    with pytest.raises(db.MasaHatasi):
        db.arguman_gonder(did, "claude", after, "a", "kismen", yol=yol)


def test_itiraz_ikisini_uyandirir_yalnizca_hedef_yanitlar_ve_tur_kilitlenir(yol):
    did = db.tartisma_ac("konu", yol=yol)
    _kor_tur(yol, did)
    after = _bekle(yol, did, "claude")["next_after"]
    arg = db.arguman_gonder(did, "claude", after, "a", "kismen", yol=yol)

    gemini_after = _bekle(yol, did, "gemini")["next_after"]  # gemini'nin sırası
    itiraz = db.moderator_yaz(did, "objection", "bu yanlış", reply_to=arg, yol=yol)

    c = _bekle(yol, did, "claude", after)
    assert c["state"] == "your_turn" and c["action"] == "moderator_reply"
    g = _bekle(yol, did, "gemini", gemini_after)
    assert g["state"] == "moderator" and g["action"] is None  # uyanır ama kilitli

    # Uyanma döngüsü yok: gemini gördüğü id ile tekrar beklerse hazır değil.
    assert _bekle(yol, did, "gemini", g["next_after"])["ready"] is False

    db.moderatore_yanit(did, "claude", c["next_after"], itiraz, "haklısın", yol=yol)
    g = _bekle(yol, did, "gemini", g["next_after"])
    assert g["action"] == "post_argument"


def test_soruya_ikisi_de_yanit_vermeli(yol):
    did = db.tartisma_ac("konu", yol=yol)
    _kor_tur(yol, did)
    soru = db.moderator_yaz(did, "question", "neden?", yol=yol)
    for ajan in ("claude", "gemini"):
        assert _bekle(yol, did, ajan)["action"] == "moderator_reply"
    db.moderatore_yanit(did, "claude", soru, soru, "çünkü", yol=yol)
    assert _bekle(yol, did, "claude")["action"] is None  # gemini yanıtlamadan tur ilerlemez
    db.moderatore_yanit(did, "gemini", soru, soru, "çünkü", yol=yol)
    assert _bekle(yol, did, "claude")["action"] == "post_argument"


def test_sil_yalnizca_bitmis_tartismayi_siler(yol):
    did = db.tartisma_ac("konu", yol=yol)
    db.oneri_gonder(did, "claude", 0, ONERI, yol=yol)
    with pytest.raises(db.MasaHatasi):
        db.sil(did, yol=yol)
    db.kapat(did, yol=yol)
    db.sil(did, yol=yol)
    assert db.tartismalar(yol=yol) == []
    with pytest.raises(db.MasaHatasi):
        db.kullanici_gorunumu(did, yol=yol)


def test_kaynak_dogrulamasi(yol):
    did = db.tartisma_ac("konu", yol=yol)
    with pytest.raises(db.MasaHatasi):
        db.oneri_gonder(did, "claude", 0, {**ONERI, "sources": [{"note": "ref yok"}]}, yol=yol)


def test_cursor_yazinca_ilerler_kurtarma_icin(yol):
    did = db.tartisma_ac("konu", yol=yol)
    _kor_tur(yol, did)
    after = _bekle(yol, did, "claude")["next_after"]
    db.arguman_gonder(did, "claude", after, "a", "kismen", yol=yol)
    # after verilmeden (yeni oturum) sunucu cursor'ından devam eder.
    assert _bekle(yol, did, "claude")["next_after"] >= after
