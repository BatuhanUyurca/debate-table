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


def test_kor_turda_moderatore_yanit_da_gizli_sonra_bir_kez_teslim(yol):
    did = db.tartisma_ac("konu", yol=yol)
    oneri = db.oneri_gonder(did, "claude", 0, ONERI, yol=yol)
    itiraz = db.moderator_yaz(did, "objection", "neden X?", reply_to=oneri, yol=yol)
    yanit = db.moderatore_yanit(did, "claude", itiraz, itiraz, "çünkü X", yol=yol)

    g = _bekle(yol, did, "gemini")
    assert yanit not in [m["id"] for m in g["messages"]]
    assert yanit not in [m["id"] for m in db.gecmis(did, "gemini", yol=yol)["messages"]]

    db.oneri_gonder(did, "gemini", g["next_after"], ONERI, yol=yol)
    g = _bekle(yol, did, "gemini", g["next_after"])
    assert {oneri, yanit} <= {m["id"] for m in g["messages"]}
    tekrar = _bekle(yol, did, "gemini", g["next_after"])
    assert not {oneri, yanit} & {m["id"] for m in tekrar["messages"]}


def test_yazan_ajan_nabiz_da_gonderir(yol):
    did = db.tartisma_ac("konu", yol=yol)
    db.oneri_gonder(did, "claude", 0, ONERI, yol=yol)
    assert db.kullanici_gorunumu(did, yol=yol)["agents"]["claude"]["heartbeat_at"]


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


def _konus(yol, did, ajan):
    db.arguman_gonder(did, ajan, _bekle(yol, did, ajan)["next_after"], "x", "kismen", yol=yol)


def _reddet(yol, did, ajan):
    return db.final_yanitla(did, ajan, _bekle(yol, did, ajan)["next_after"], False, "hayır", yol=yol)


def test_erken_final_reddi_kalan_turu_yemez_ikinci_konusan(yol):
    # 4 tur, claude ilk konuşan. Gemini 3. turda final önerir: 4. tur yine oynanmalı.
    did = db.tartisma_ac("konu", max_rounds=4, yol=yol)
    _kor_tur(yol, did)
    for ajan in ("claude", "gemini", "claude"):
        _konus(yol, did, ajan)
    db.final_oner(did, "gemini", _bekle(yol, did, "gemini")["next_after"], "özet", yol=yol)
    assert _reddet(yol, did, "claude") == "debating"
    c = _bekle(yol, did, "claude")
    assert (c["action"], c["round"]) == ("post_argument", 4)
    _konus(yol, did, "claude")
    _konus(yol, did, "gemini")
    assert _bekle(yol, did, "claude")["action"] == "propose_final"


def test_son_turda_final_reddi_ikinci_konusanin_sirasini_yemez(yol):
    # 4 tur, claude 4. turda final önerir: gemini'nin 4. tur konuşması kalmalı.
    did = db.tartisma_ac("konu", max_rounds=4, yol=yol)
    _kor_tur(yol, did)
    for ajan in ("claude", "gemini", "claude", "gemini"):
        _konus(yol, did, ajan)
    db.final_oner(did, "claude", _bekle(yol, did, "claude")["next_after"], "özet", yol=yol)
    assert _reddet(yol, did, "gemini") == "debating"
    g = _bekle(yol, did, "gemini")
    assert (g["action"], g["round"]) == ("post_argument", 4)
    _konus(yol, did, "gemini")
    db.final_oner(did, "claude", _bekle(yol, did, "claude")["next_after"], "özet 2", yol=yol)
    assert _reddet(yol, did, "gemini") == "unresolved"


def test_kapat_bitmis_tartismanin_sonucunu_degistirmez(yol):
    did = db.tartisma_ac("konu", max_rounds=2, yol=yol)
    _kor_tur(yol, did)
    _konus(yol, did, "claude")
    _konus(yol, did, "gemini")
    db.final_oner(did, "claude", _bekle(yol, did, "claude")["next_after"], "özet", yol=yol)
    db.final_yanitla(did, "gemini", _bekle(yol, did, "gemini")["next_after"], True, yol=yol)
    with pytest.raises(db.MasaHatasi):
        db.kapat(did, yol=yol)
    assert db.tartismalar(yol=yol)[0]["status"] == "closed"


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


def test_silinince_numara_sayaci_geri_iner(yol):
    ids = [db.tartisma_ac(f"konu {i}", yol=yol) for i in range(3)]
    assert ids == [1, 2, 3]
    for did in ids:
        db.kapat(did, yol=yol)
    db.sil(2, yol=yol)
    assert db.tartisma_ac("orta silindi", yol=yol) == 4  # ortadaki boşluk doldurulmaz
    db.kapat(4, yol=yol)
    db.sil(4, yol=yol)
    db.sil(3, yol=yol)
    assert db.tartisma_ac("sondan silindi", yol=yol) == 2
    db.kapat(2, yol=yol)
    db.sil(1, yol=yol)
    db.sil(2, yol=yol)
    assert db.tartisma_ac("hepsi silindi", yol=yol) == 1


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
