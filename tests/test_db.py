import re
import sqlite3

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


def test_silinince_numara_yeniden_kullanilmaz(yol):
    ids = [db.tartisma_ac(f"konu {i}", yol=yol) for i in range(3)]
    assert ids == [1, 2, 3]
    for did in ids:
        db.kapat(did, yol=yol)
    db.sil(2, yol=yol)
    assert db.tartisma_ac("orta silindi", yol=yol) == 4  # ortadaki boşluk doldurulmaz
    db.kapat(4, yol=yol)
    db.sil(4, yol=yol)
    db.sil(3, yol=yol)
    assert db.tartisma_ac("sondan silindi", yol=yol) == 5  # sondan silinen de yeniden kullanılmaz
    db.kapat(5, yol=yol)
    db.sil(1, yol=yol)
    db.sil(5, yol=yol)
    assert db.tartisma_ac("hepsi silindi", yol=yol) == 6  # tümü silinse de sayaç geri inmez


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


def test_adim_modu_her_tur_sonunda_duraklatir(yol):
    did = db.tartisma_ac("konu", step_mode=True, yol=yol)
    db.oneri_gonder(did, "claude", 0, ONERI, yol=yol)
    db.oneri_gonder(did, "gemini", 0, ONERI, yol=yol)
    assert db.durum(did, "claude", 0, yol=yol)["paused"]  # kör tur bitti
    db.duraklat(did, False, yol=yol)
    db.arguman_gonder(did, "claude", 0, "a", "kismen", yol=yol)
    assert not db.durum(did, "claude", 0, yol=yol)["paused"]  # tur yarıda
    db.arguman_gonder(did, "gemini", 0, "b", "kismen", yol=yol)
    assert db.durum(did, "claude", 0, yol=yol)["paused"]  # tur bitti


def test_last_seen_id_ust_sinir_ve_bool_reddedilir(yol):
    did = db.tartisma_ac("konu", yol=yol)
    # Mesaj yokken en büyük id 0'dır: 1, -1, True, False reddedilir.
    for gecersiz in (True, False, -1, 1, 999):
        with pytest.raises(db.MasaHatasi) as e:
            db.oneri_gonder(did, "claude", gecersiz, ONERI, yol=yol)
        assert not isinstance(e.value, db.BayatYazma)

    oneri_id = db.oneri_gonder(did, "claude", 0, ONERI, yol=yol)
    db.oneri_gonder(did, "gemini", 0, ONERI, yol=yol)
    soru_id = db.moderator_yaz(did, "question", "neden?", yol=yol)

    # moderatore_yanit da bool, negatif ve max_id üstünü reddetmeli.
    for gecersiz in (True, False, -1, soru_id + 1, 9999):
        with pytest.raises(db.MasaHatasi) as e:
            db.moderatore_yanit(did, "claude", gecersiz, soru_id, "yanıt", yol=yol)
        assert not isinstance(e.value, db.BayatYazma)

    # reply_to için bool reddedilmeli (mesaj 1 olsa bile True == 1 eşleşmemeli).
    assert oneri_id == 1
    with pytest.raises(db.MasaHatasi):
        db.moderator_yaz(did, "objection", "itiraz", reply_to=True, yol=yol)
    with pytest.raises(db.MasaHatasi):
        db.moderatore_yanit(did, "claude", soru_id, True, "yanıt", yol=yol)

    db.moderatore_yanit(did, "claude", soru_id, soru_id, "yanıt", yol=yol)
    db.moderatore_yanit(did, "gemini", soru_id, soru_id, "yanıt", yol=yol)
    after = _bekle(yol, did, "claude")["next_after"]
    with pytest.raises(db.MasaHatasi):
        db.arguman_gonder(did, "claude", after, "a", "kismen", reply_to=True, yol=yol)
    with pytest.raises(db.MasaHatasi):
        db.arguman_gonder(did, "claude", after + 10, "a", "kismen", yol=yol)
    with pytest.raises(db.MasaHatasi):
        db.tartisma_ac("konu", max_rounds=True, yol=yol)


def test_moderatore_yanit_duraklatilmis_tartismada_reddedilir(yol):
    did = db.tartisma_ac("konu", yol=yol)
    _kor_tur(yol, did)
    soru = db.moderator_yaz(did, "question", "neden?", yol=yol)
    db.duraklat(did, True, yol=yol)
    with pytest.raises(db.MasaHatasi, match="paused.*Wait again.*resend") as e:
        db.moderatore_yanit(did, "claude", soru, soru, "çünkü", yol=yol)
    assert not isinstance(e.value, db.BayatYazma)

    db.duraklat(did, False, yol=yol)
    assert db.moderatore_yanit(did, "claude", soru, soru, "çünkü", yol=yol) > soru


def test_duraklatmada_gorulen_soru_devam_edince_yeniden_verilir(yol):
    did = db.tartisma_ac("konu", yol=yol)
    _kor_tur(yol, did)
    db.duraklat(did, True, yol=yol)
    soru = db.moderator_yaz(did, "question", "neden?", yol=yol)
    ilk = _bekle(yol, did, "claude", soru - 1)
    assert ilk["state"] == "moderator" and [m["id"] for m in ilk["messages"]] == [soru]

    db.duraklat(did, False, yol=yol)
    d = _bekle(yol, did, "claude", ilk["next_after"])
    assert d["action"] == "moderator_reply" and d["next_after"] == soru
    assert [m["id"] for m in d["messages"]] == [soru]
    db.moderatore_yanit(did, "claude", soru, soru, "çünkü", yol=yol)
    assert _bekle(yol, did, "claude", soru)["messages"] == []


def test_sqlite_sinirini_asan_numara_bulunamadi_der(yol):
    did = db.tartisma_ac("konu", yol=yol)
    for is_ in (lambda: db.kullanici_gorunumu(2**63, yol=yol), lambda: db.kapat(-(10**30), yol=yol)):
        with pytest.raises(db.MasaHatasi, match="Debate not found"):
            is_()
    with pytest.raises(db.MasaHatasi, match="must target an agent message"):
        db.moderator_yaz(did, "objection", "x", reply_to=2**63, yol=yol)


def test_adim_modu_reddedilen_erken_finalde_tur_sonunda_duraklatir(yol):
    did = db.tartisma_ac("konu", max_rounds=4, step_mode=True, yol=yol)
    _kor_tur(yol, did)
    assert _bekle(yol, did, "claude")["paused"]
    db.duraklat(did, False, yol=yol)

    # 2. tur
    _konus(yol, did, "claude")
    _konus(yol, did, "gemini")
    assert _bekle(yol, did, "claude")["paused"]
    db.duraklat(did, False, yol=yol)

    # 3. tur: claude argüman, gemini (2. konuşmacı) erken final önerir; claude reddedince tur bitti -> duraklar.
    _konus(yol, did, "claude")
    db.final_oner(did, "gemini", _bekle(yol, did, "gemini")["next_after"], "özet", yol=yol)
    assert _reddet(yol, did, "claude") == "debating"
    assert _bekle(yol, did, "claude")["paused"] is True

    # 4. tur: devam ettirilince claude (1. konuşmacı) erken final önerir; gemini reddedince tur yarım -> duraklamaz.
    db.duraklat(did, False, yol=yol)
    db.final_oner(did, "claude", _bekle(yol, did, "claude")["next_after"], "özet 2", yol=yol)
    assert _reddet(yol, did, "gemini") == "debating"
    g = _bekle(yol, did, "gemini")
    assert g["paused"] is False and g["action"] == "post_argument" and g["round"] == 4


def test_tur_sayaci_duraklatma_moderator_yaniti_ve_kapamada_dusmez(yol):
    did = db.tartisma_ac("konu", max_rounds=4, yol=yol)
    _kor_tur(yol, did)
    _konus(yol, did, "claude")
    _konus(yol, did, "gemini")
    assert _bekle(yol, did, "claude")["round"] == 3

    # Duraklatılınca round 3 olarak kalmalı.
    db.duraklat(did, True, yol=yol)
    assert _bekle(yol, did, "claude")["round"] == 3
    assert _bekle(yol, did, "gemini")["round"] == 3
    gorunum = db.kullanici_gorunumu(did, yol=yol)
    assert gorunum["agents"]["claude"]["round"] == 3
    assert gorunum["agents"]["gemini"]["round"] == 3

    # Moderatör sorusu / itirazı beklenirken de round 3 kalmalı.
    db.duraklat(did, False, yol=yol)
    arg = db.arguman_gonder(did, "claude", _bekle(yol, did, "claude")["next_after"], "a", "kismen", yol=yol)
    db.moderator_yaz(did, "objection", "neden?", reply_to=arg, yol=yol)
    c = _bekle(yol, did, "claude")
    g = _bekle(yol, did, "gemini")
    assert c["action"] == "moderator_reply" and c["round"] == 3
    assert g["action"] is None and g["round"] == 3

    # Kapanınca da round 3 kalmalı.
    db.kapat(did, yol=yol)
    assert _bekle(yol, did, "claude")["round"] == 3

    # Kör turda kapatılan tartışmada round 1 olmalı.
    did2 = db.tartisma_ac("kör kapanan", yol=yol)
    db.kapat(did2, yol=yol)
    assert _bekle(yol, did2, "claude")["round"] == 1


def test_kapali_ve_duraklatilmis_tartisma_bayat_yazma_yerine_masa_hatasi_verir(yol):
    did = db.tartisma_ac("konu", yol=yol)
    _kor_tur(yol, did)
    eski = _bekle(yol, did, "claude")["next_after"]
    soru = db.moderator_yaz(did, "question", "kısıtlı soru", yol=yol)

    db.duraklat(did, True, yol=yol)
    with pytest.raises(db.MasaHatasi, match="paused") as e1:
        db.arguman_gonder(did, "claude", eski, "a", "kismen", yol=yol)
    assert not isinstance(e1.value, db.BayatYazma)
    with pytest.raises(db.MasaHatasi, match="paused") as e2:
        db.moderatore_yanit(did, "claude", eski, soru, "yanıt", yol=yol)
    assert not isinstance(e2.value, db.BayatYazma)

    db.kapat(did, yol=yol)
    with pytest.raises(db.MasaHatasi, match="closed") as e3:
        db.arguman_gonder(did, "claude", eski, "a", "kismen", yol=yol)
    assert not isinstance(e3.value, db.BayatYazma)
    with pytest.raises(db.MasaHatasi, match="closed") as e4:
        db.moderatore_yanit(did, "claude", eski, soru, "yanıt", yol=yol)
    assert not isinstance(e4.value, db.BayatYazma)


def test_kapat_duraklatmayi_temizler_ve_duraklat_kapaliyi_reddeder(yol):
    did = db.tartisma_ac("konu", yol=yol)
    db.duraklat(did, True, yol=yol)
    db.kapat(did, yol=yol)
    t = db.kullanici_gorunumu(did, yol=yol)
    assert t["status"] == "unresolved" and t["paused"] == 0

    with pytest.raises(db.MasaHatasi, match="already finished"):
        db.duraklat(did, True, yol=yol)
    with pytest.raises(db.MasaHatasi, match="already finished"):
        db.duraklat(did, False, yol=yol)


def test_yetim_presence_engellenir_ve_silinen_idye_sizmaz(yol):
    # Olmayan tartışmaya nabız atılamaz.
    with pytest.raises(db.MasaHatasi, match="Debate not found"):
        db.nabiz(999, "claude", yol=yol)
    with db._oku(yol) as conn:
        assert conn.execute("SELECT COUNT(*) FROM presence").fetchone()[0] == 0
        fks = conn.execute("PRAGMA foreign_key_list(presence)").fetchall()
        assert any(r["table"] == "debates" and r["on_delete"] == "CASCADE" for r in fks)

    did = db.tartisma_ac("konu", yol=yol)
    db.nabiz(did, "claude", yol=yol)
    db.kapat(did, yol=yol)
    db.sil(did, yol=yol)
    with pytest.raises(db.MasaHatasi, match="Debate not found"):
        db.nabiz(did, "claude", yol=yol)

    # Yeni tartışma silinen ID'yi yeniden kullanmaz ve eski heartbeat sızmaz.
    did2 = db.tartisma_ac("yeni", yol=yol)
    assert did2 == did + 1
    assert db.kullanici_gorunumu(did2, yol=yol)["agents"]["claude"]["heartbeat_at"] is None


def test_yaz_transaction_baslamadan_hata_olursa_rollback_maskelemez(yol, monkeypatch):
    db.tartisma_ac("konu", yol=yol)
    engel = sqlite3.connect(yol, isolation_level=None)
    engel.execute("BEGIN EXCLUSIVE")
    try:
        gercek_baglan = db._baglan

        def hizli_baglan(p=None):
            c = gercek_baglan(p)
            c.execute("PRAGMA busy_timeout=10")
            return c

        monkeypatch.setattr(db, "_baglan", hizli_baglan)
        with pytest.raises(sqlite3.OperationalError) as e:
            with db._yaz(yol):
                pass
        assert "locked" in str(e.value).lower()
        assert "cannot rollback" not in str(e.value).lower()
    finally:
        engel.execute("ROLLBACK")
        engel.close()


def test_okuma_arasina_giren_yazma_karisik_durum_uretmez(yol, monkeypatch):
    did = db.tartisma_ac("konu", yol=yol)
    _kor_tur(yol, did)
    for ajan in ("claude", "gemini"):
        _konus(yol, did, ajan)
    son = _bekle(yol, did, "claude")["next_after"]
    gercek = db._mesajlar

    def araya_yaz(conn, debate_id):
        # Tartışma satırı okundu; mesajlar okunmadan claude final öneriyor.
        monkeypatch.setattr(db, "_mesajlar", gercek)
        db.final_oner(did, "claude", son, "özet", yol=yol)
        return gercek(conn, debate_id)

    monkeypatch.setattr(db, "_mesajlar", araya_yaz)
    once = _bekle(yol, did, "gemini")
    assert (once["state"], once["action"]) == ("wait", None)
    assert _bekle(yol, did, "gemini")["action"] == "respond_final"


def test_eski_sema_step_mode_migrasyonu_ve_user_version(yol):
    # Eski sürüm (v0): step_mode yok, presence FK yok, yetim presence satırı var.
    ham = sqlite3.connect(yol)
    ham.executescript(
        """
        CREATE TABLE debates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            topic TEXT NOT NULL,
            status TEXT NOT NULL,
            paused INTEGER NOT NULL DEFAULT 0,
            max_rounds INTEGER NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            debate_id INTEGER NOT NULL REFERENCES debates(id),
            sender TEXT NOT NULL,
            kind TEXT NOT NULL,
            body TEXT NOT NULL,
            reply_to INTEGER REFERENCES messages(id),
            created_at TEXT NOT NULL
        );
        CREATE TABLE presence (
            debate_id INTEGER NOT NULL,
            agent TEXT NOT NULL,
            last_seen_id INTEGER NOT NULL DEFAULT 0,
            heartbeat_at TEXT,
            PRIMARY KEY (debate_id, agent)
        );
        INSERT INTO debates(id, topic, status, paused, max_rounds, created_at)
        VALUES (1, 'eski konu', 'blind', 0, 4, '2026-01-01T00:00:00Z');
        INSERT INTO presence(debate_id, agent, last_seen_id, heartbeat_at)
        VALUES (99, 'claude', 5, '2026-01-01T00:00:00Z');
        """
    )
    ham.commit()
    ham.close()

    liste = db.tartismalar(yol=yol)
    assert len(liste) == 1 and liste[0]["topic"] == "eski konu"

    with db._oku(yol) as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == db.SEMA_SURUMU
        assert conn.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
        sutunlar = {r[1] for r in conn.execute("PRAGMA table_info(debates)")}
        assert "step_mode" in sutunlar
        assert conn.execute("SELECT step_mode FROM debates WHERE id = 1").fetchone()[0] == 0
        # Yetim presence satırı migrasyonda temizlenmiş olmalı.
        assert conn.execute("SELECT COUNT(*) FROM presence WHERE debate_id = 99").fetchone()[0] == 0

    # Eski DB'de FK olmasa bile nabiz() olmayan tartışmayı reddetmeli.
    with pytest.raises(db.MasaHatasi, match="Debate not found"):
        db.nabiz(99, "claude", yol=yol)


def test_tartismalar_ve_kullanici_gorunumu_arayuz_alanlari(yol):
    iso_utc = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
    did = db.tartisma_ac("konu", yol=yol)

    liste = db.tartismalar(yol=yol)
    assert len(liste) == 1
    assert set(liste[0]) == {"id", "topic", "status", "paused", "template", "seats", "created_at"}
    assert liste[0]["status"] == "blind" and liste[0]["paused"] == 0 and liste[0]["template"] == ""
    assert liste[0]["seats"] == ["claude", "gemini"]
    assert iso_utc.match(liste[0]["created_at"])

    db.duraklat(did, True, yol=yol)
    assert db.tartismalar(yol=yol)[0]["paused"] == 1
    db.duraklat(did, False, yol=yol)
    assert db.tartismalar(yol=yol)[0]["paused"] == 0

    db.oneri_gonder(did, "claude", 0, ONERI, yol=yol)
    db.moderator_yaz(did, "question", "neden?", yol=yol)
    gorunum = db.kullanici_gorunumu(did, yol=yol)
    assert len(gorunum["messages"]) == 2
    for m in gorunum["messages"]:
        assert isinstance(m["created_at"], str) and iso_utc.match(m["created_at"])


def test_sema_v2_migrasyonu_yeni_sutunlari_ekler(yol):
    # v2 veritabanı: step_mode var, yeni v3 sütunları yok.
    ham = sqlite3.connect(yol)
    ham.executescript(
        """
        CREATE TABLE debates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            topic TEXT NOT NULL,
            status TEXT NOT NULL,
            paused INTEGER NOT NULL DEFAULT 0,
            step_mode INTEGER NOT NULL DEFAULT 0,
            max_rounds INTEGER NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            debate_id INTEGER NOT NULL REFERENCES debates(id),
            sender TEXT NOT NULL,
            kind TEXT NOT NULL,
            body TEXT NOT NULL,
            reply_to INTEGER REFERENCES messages(id),
            created_at TEXT NOT NULL
        );
        CREATE TABLE presence (
            debate_id INTEGER NOT NULL,
            agent TEXT NOT NULL,
            last_seen_id INTEGER NOT NULL DEFAULT 0,
            heartbeat_at TEXT,
            PRIMARY KEY (debate_id, agent),
            FOREIGN KEY (debate_id) REFERENCES debates(id) ON DELETE CASCADE
        );
        INSERT INTO debates(id, topic, status, paused, step_mode, max_rounds, created_at)
        VALUES (1, 'v2 konusu', 'closed', 0, 1, 4, '2026-01-01T00:00:00Z');
        PRAGMA user_version = 2;
        """
    )
    ham.commit()
    ham.close()

    g = db.kullanici_gorunumu(1, yol=yol)
    assert g["topic"] == "v2 konusu"
    assert g["step_mode"] == 1
    assert g["context"] == ""
    assert g["context_files"] == []
    assert g["template"] == ""
    assert g["decision_note"] == ""
    assert g["decision_at"] is None

    with db._oku(yol) as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == db.SEMA_SURUMU
        sutunlar = {r[1] for r in conn.execute("PRAGMA table_info(debates)")}
        assert {"context", "context_files", "template", "decision_note", "decision_at"} <= sutunlar


def test_tartisma_ac_baglam_sablon_dosya_ve_kisitlar(yol):
    did = db.tartisma_ac(
        "Veri deposu seçimi",
        max_rounds=3,
        step_mode=True,
        context="  Tek sunucuda çalışan yerel araç.  ",
        context_files=["  masa/db.py ", "docs/DECISIONS.md"],
        template="architecture",
        constraints=[" Sıfır dış bağımlılık ", "Windows uyumlu olmalı"],
        yol=yol,
    )

    gorunum = db.kullanici_gorunumu(did, yol=yol)
    assert gorunum["context"] == "Tek sunucuda çalışan yerel araç."
    assert gorunum["context_files"] == ["masa/db.py", "docs/DECISIONS.md"]
    assert gorunum["template"] == "architecture"
    assert gorunum["decision_note"] == ""
    assert gorunum["decision_at"] is None
    assert [m["kind"] for m in gorunum["messages"]] == ["constraint", "constraint"]
    assert [m["body"]["text"] for m in gorunum["messages"]] == [
        "Sıfır dış bağımlılık",
        "Windows uyumlu olmalı",
    ]

    # Ajan görünümleri: durum() hem tur kuralını (template) hem tartışma şablonunu + bağlamı verir.
    d = db.durum(did, "claude", yol=yol)
    assert d["template"] == db.SABLONLAR["submit_proposal"]
    assert d["debate_template"] == "architecture"
    assert d["debate_template_guidance"] == db.TARTISMA_SABLONLARI["architecture"]["guidance"]
    assert d["context"] == "Tek sunucuda çalışan yerel araç."
    assert d["context_files"] == ["masa/db.py", "docs/DECISIONS.md"]
    assert [c["text"] for c in d["constraints"]] == ["Sıfır dış bağımlılık", "Windows uyumlu olmalı"]

    g = db.gecmis(did, "claude", yol=yol)
    assert g["template"] == "architecture"
    assert g["context"] == "Tek sunucuda çalışan yerel araç."
    assert g["context_files"] == ["masa/db.py", "docs/DECISIONS.md"]

    aktif = db.aktif_tartismalar(yol=yol)
    assert aktif[0]["context_files"] == ["masa/db.py", "docs/DECISIONS.md"]
    assert db.tartismalar(yol=yol)[0]["template"] == "architecture"

    # Tüm bilinen şablonlar kabul edilir.
    for sablon in ("", "architecture", "critique", "tradeoff"):
        tid = db.tartisma_ac(f"konu-{sablon}", template=sablon, yol=yol)
        assert db.kullanici_gorunumu(tid, yol=yol)["template"] == sablon


def test_tartisma_ac_dogrulama_hatalari(yol):
    with pytest.raises(db.MasaHatasi, match="template"):
        db.tartisma_ac("konu", template="unknown", yol=yol)
    with pytest.raises(db.MasaHatasi, match="template"):
        db.tartisma_ac("konu", template=123, yol=yol)  # type: ignore[arg-type]
    with pytest.raises(db.MasaHatasi, match="context"):
        db.tartisma_ac("konu", context=123, yol=yol)  # type: ignore[arg-type]
    with pytest.raises(db.MasaHatasi, match="context_files"):
        db.tartisma_ac("konu", context_files=["ok.py", ""], yol=yol)
    with pytest.raises(db.MasaHatasi, match="context_files"):
        db.tartisma_ac("konu", context_files="masa/db.py", yol=yol)  # type: ignore[arg-type]
    with pytest.raises(db.MasaHatasi, match="constraints"):
        db.tartisma_ac("konu", constraints=["  "], yol=yol)


def test_final_oner_eski_ve_yapisal_uc_parca(yol):
    # 1. Yalnızca yapısal alanlar verilince content otomatik sentezlenir.
    did = db.tartisma_ac("konu", max_rounds=2, yol=yol)
    _kor_tur(yol, did)
    _konus(yol, did, "claude")
    _konus(yol, did, "gemini")

    c = _bekle(yol, did, "claude")
    mid = db.final_oner(
        did,
        "claude",
        c["next_after"],
        agreed=["SQLite WAL modu kalsın"],
        disagreements=["Polling mi SSE mi"],
        user_decisions=["Tarayıcı destek hedefi"],
        yol=yol,
    )
    govde = next(m for m in db.kullanici_gorunumu(did, yol=yol)["messages"] if m["id"] == mid)["body"]
    assert govde["agreed"] == ["SQLite WAL modu kalsın"]
    assert govde["disagreements"] == ["Polling mi SSE mi"]
    assert govde["user_decisions"] == ["Tarayıcı destek hedefi"]
    assert "## Agreed" in govde["content"] and "SQLite WAL modu kalsın" in govde["content"]
    assert "## Disagreements" in govde["content"] and "Polling mi SSE mi" in govde["content"]
    assert "## User Decisions" in govde["content"] and "Tarayıcı destek hedefi" in govde["content"]

    # 2. Hem açık content hem yapısal alanlar verilince ikisi de korunur.
    did2 = db.tartisma_ac("konu 2", max_rounds=2, yol=yol)
    _kor_tur(yol, did2)
    _konus(yol, did2, "claude")
    _konus(yol, did2, "gemini")
    c2 = _bekle(yol, did2, "claude")
    mid2 = db.final_oner(
        did2,
        "claude",
        c2["next_after"],
        "Özel özet metni",
        agreed=["Madde A"],
        yol=yol,
    )
    govde2 = next(m for m in db.kullanici_gorunumu(did2, yol=yol)["messages"] if m["id"] == mid2)["body"]
    assert govde2 == {
        "content": "Özel özet metni",
        "agreed": ["Madde A"],
        "disagreements": [],
        "user_decisions": [],
    }

    # 3. Eski biçim (yalnızca content) geriye uyumlu kalır.
    did3 = db.tartisma_ac("konu 3", max_rounds=2, yol=yol)
    _kor_tur(yol, did3)
    _konus(yol, did3, "claude")
    _konus(yol, did3, "gemini")
    c3 = _bekle(yol, did3, "claude")

    # Boş içerik ve boş listeler reddedilir.
    with pytest.raises(db.MasaHatasi):
        db.final_oner(did3, "claude", c3["next_after"], "", yol=yol)
    with pytest.raises(db.MasaHatasi):
        db.final_oner(did3, "claude", c3["next_after"], "", agreed=[], disagreements=[], user_decisions=[], yol=yol)
    with pytest.raises(db.MasaHatasi):
        db.final_oner(did3, "claude", c3["next_after"], agreed=[""], yol=yol)
    with pytest.raises(db.MasaHatasi):
        db.final_oner(did3, "claude", c3["next_after"], 123, yol=yol)  # type: ignore[arg-type]

    mid3 = db.final_oner(did3, "claude", c3["next_after"], "Klasik özet", yol=yol)
    govde3 = next(m for m in db.kullanici_gorunumu(did3, yol=yol)["messages"] if m["id"] == mid3)["body"]
    assert govde3 == {"content": "Klasik özet"}


def test_karar_notu_yaz_yalnizca_bitmis_tartismada_calisir(yol):
    iso_utc = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")

    with pytest.raises(db.MasaHatasi, match="Debate not found"):
        db.karar_notu_yaz(999, "not", yol=yol)

    did = db.tartisma_ac("konu", max_rounds=2, yol=yol)
    # blind
    with pytest.raises(db.MasaHatasi, match="finished"):
        db.karar_notu_yaz(did, "erken not", yol=yol)
    # debating
    _kor_tur(yol, did)
    with pytest.raises(db.MasaHatasi, match="finished"):
        db.karar_notu_yaz(did, "erken not", yol=yol)
    # final_proposed
    _konus(yol, did, "claude")
    _konus(yol, did, "gemini")
    db.final_oner(did, "claude", _bekle(yol, did, "claude")["next_after"], "özet", yol=yol)
    with pytest.raises(db.MasaHatasi, match="finished"):
        db.karar_notu_yaz(did, "erken not", yol=yol)

    # closed -> yazılabilir
    db.final_yanitla(did, "gemini", _bekle(yol, did, "gemini")["next_after"], True, yol=yol)
    sonuc = db.karar_notu_yaz(did, "  Öneri A seçildi.  ", yol=yol)
    assert sonuc["debate_id"] == did
    assert sonuc["decision_note"] == "Öneri A seçildi."
    assert iso_utc.match(sonuc["decision_at"])

    gorunum = db.kullanici_gorunumu(did, yol=yol)
    assert gorunum["decision_note"] == "Öneri A seçildi."
    assert gorunum["decision_at"] == sonuc["decision_at"]
    assert db.gecmis(did, "claude", yol=yol)["decision_note"] == "Öneri A seçildi."

    # Boş string ile temizlenir
    temiz = db.karar_notu_yaz(did, "   ", yol=yol)
    assert temiz == {"debate_id": did, "decision_note": "", "decision_at": None}
    assert db.kullanici_gorunumu(did, yol=yol)["decision_at"] is None

    # unresolved -> yazılabilir
    did2 = db.tartisma_ac("kapanan", yol=yol)
    db.kapat(did2, yol=yol)
    sonuc2 = db.karar_notu_yaz(did2, "Manuel karar", yol=yol)
    assert sonuc2["decision_note"] == "Manuel karar" and iso_utc.match(sonuc2["decision_at"])

    # Geçersiz tip reddedilir
    with pytest.raises(db.MasaHatasi, match="string"):
        db.karar_notu_yaz(did2, 42, yol=yol)  # type: ignore[arg-type]


def test_sema_v3_check_kisitli_migrasyon_ve_ozel_koltuk(yol):
    # Gerçekçi v3 DB: claude/gemini CHECK kısıtları, mevcut mesajlar (reply_to dahil) ve presence satırları.
    ham = sqlite3.connect(yol)
    ham.executescript(
        """
        CREATE TABLE debates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            topic TEXT NOT NULL,
            status TEXT NOT NULL,
            paused INTEGER NOT NULL DEFAULT 0,
            step_mode INTEGER NOT NULL DEFAULT 0,
            max_rounds INTEGER NOT NULL,
            context TEXT NOT NULL DEFAULT '',
            context_files TEXT NOT NULL DEFAULT '[]',
            template TEXT NOT NULL DEFAULT '',
            decision_note TEXT NOT NULL DEFAULT '',
            decision_at TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            debate_id INTEGER NOT NULL REFERENCES debates(id),
            sender TEXT NOT NULL CHECK(sender IN ('user', 'claude', 'gemini')),
            kind TEXT NOT NULL,
            body TEXT NOT NULL,
            reply_to INTEGER REFERENCES messages(id),
            created_at TEXT NOT NULL
        );
        CREATE INDEX messages_debate ON messages(debate_id, id);
        CREATE TABLE presence (
            debate_id INTEGER NOT NULL,
            agent TEXT NOT NULL CHECK(agent IN ('claude', 'gemini')),
            last_seen_id INTEGER NOT NULL DEFAULT 0,
            heartbeat_at TEXT,
            PRIMARY KEY (debate_id, agent),
            FOREIGN KEY (debate_id) REFERENCES debates(id) ON DELETE CASCADE
        );
        INSERT INTO debates(id, topic, status, paused, step_mode, max_rounds, created_at)
        VALUES (1, 'v3 konusu', 'debating', 0, 0, 4, '2026-01-01T00:00:00Z');
        INSERT INTO messages(id, debate_id, sender, kind, body, reply_to, created_at)
        VALUES
            (10, 1, 'claude', 'proposal', '{"proposal":"A","assumptions":"a","risks":"r","falsification":"f","sources":[]}', NULL, '2026-01-01T00:01:00Z'),
            (11, 1, 'gemini', 'proposal', '{"proposal":"B","assumptions":"a","risks":"r","falsification":"f","sources":[]}', NULL, '2026-01-01T00:02:00Z'),
            (12, 1, 'user', 'objection', '{"text":"neden A?"}', 10, '2026-01-01T00:03:00Z');
        INSERT INTO presence(debate_id, agent, last_seen_id, heartbeat_at)
        VALUES
            (1, 'claude', 10, '2026-01-01T00:01:00Z'),
            (1, 'gemini', 11, '2026-01-01T00:02:00Z');
        PRAGMA user_version = 3;
        """
    )
    ham.commit()
    ham.close()

    g = db.kullanici_gorunumu(1, yol=yol)
    assert g["topic"] == "v3 konusu"
    assert g["seats"] == ["claude", "gemini"]
    assert g["seat_a"] == "claude" and g["seat_b"] == "gemini"
    assert [m["id"] for m in g["messages"]] == [10, 11, 12]
    assert g["messages"][2]["reply_to"] == 10
    assert g["messages"][0]["created_at"] == "2026-01-01T00:01:00Z"
    assert g["agents"]["claude"]["heartbeat_at"] == "2026-01-01T00:01:00Z"
    assert g["agents"]["gemini"]["heartbeat_at"] == "2026-01-01T00:02:00Z"

    with db._oku(yol) as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == db.SEMA_SURUMU
        assert db.SEMA_SURUMU == 4
        sutunlar = {r[1] for r in conn.execute("PRAGMA table_info(debates)")}
        assert {"seat_a", "seat_b"} <= sutunlar
        idx = [r["name"] for r in conn.execute("PRAGMA index_list(messages)")]
        assert "messages_debate" in idx
        msg_sql = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'messages'"
        ).fetchone()["sql"]
        pres_sql = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'presence'"
        ).fetchone()["sql"]
        assert "CHECK" not in msg_sql.upper()
        assert "CHECK" not in pres_sql.upper()

    # Aynı migre edilmiş veritabanında özel koltuklu tartışma sorunsuz çalışmalı.
    did2 = db.tartisma_ac("ozel konu", seats=("codex", "deepseek"), yol=yol)
    db.nabiz(did2, "codex", yol=yol)
    mid = db.oneri_gonder(did2, "codex", 0, ONERI, yol=yol)
    assert mid > 12
    assert db.kullanici_gorunumu(did2, yol=yol)["seats"] == ["codex", "deepseek"]


def test_ozel_koltuk_tam_yasam_dongusu(yol):
    did = db.tartisma_ac(
        "Mimari seçim",
        max_rounds=3,
        seats=("codex", "deepseek"),
        constraints=["No vendor lock-in"],
        yol=yol,
    )

    assert db.tartismalar(yol=yol)[0]["seats"] == ["codex", "deepseek"]
    assert db.aktif_tartismalar(yol=yol)[0]["seats"] == ["codex", "deepseek"]
    gorunum = db.kullanici_gorunumu(did, yol=yol)
    assert gorunum["seats"] == ["codex", "deepseek"]
    assert set(gorunum["agents"]) == {"codex", "deepseek"}
    assert set(gorunum["pending"]) == {"codex", "deepseek"}

    c0 = _bekle(yol, did, "codex")
    assert c0["seats"] == ["codex", "deepseek"]
    assert c0["action"] == "submit_proposal"
    assert db.gecmis(did, "codex", yol=yol)["seats"] == ["codex", "deepseek"]

    # Kör tur: codex yazar, deepseek göremez; deepseek yazınca ikisi de görür.
    db.oneri_gonder(did, "codex", c0["next_after"], ONERI, yol=yol)
    d0 = _bekle(yol, did, "deepseek")
    assert not any(m["kind"] == "proposal" for m in d0["messages"])
    db.oneri_gonder(did, "deepseek", d0["next_after"], ONERI, yol=yol)

    d1 = _bekle(yol, did, "deepseek", d0["next_after"])
    assert any(m["kind"] == "proposal" and m["from"] == "codex" for m in d1["messages"])

    # 2. tur: codex -> deepseek
    c1 = _bekle(yol, did, "codex")
    assert c1["action"] == "post_argument"
    arg_codex = db.arguman_gonder(did, "codex", c1["next_after"], "Codex arg", "kismen", yol=yol)

    # Moderatör itirazı: codex'e itiraz deepseek'i kilitler.
    itiraz = db.moderator_yaz(did, "objection", "Kanıt nerede?", reply_to=arg_codex, yol=yol)
    assert db.kullanici_gorunumu(did, yol=yol)["pending"] == {"codex": [itiraz], "deepseek": []}
    assert _bekle(yol, did, "deepseek")["action"] is None
    db.moderatore_yanit(did, "codex", _bekle(yol, did, "codex")["next_after"], itiraz, "Benchmark eklendi", yol=yol)

    # Deepseek 2. tur argümanını yazar.
    d2 = _bekle(yol, did, "deepseek")
    assert d2["action"] == "post_argument"
    db.arguman_gonder(did, "deepseek", d2["next_after"], "Deepseek arg", "karsiyim", yol=yol)

    # Moderatör sorusu: ikisi de yanıtlamalı.
    soru = db.moderator_yaz(did, "question", "Maliyet?", yol=yol)
    assert db.kullanici_gorunumu(did, yol=yol)["pending"] == {"codex": [soru], "deepseek": [soru]}
    db.moderatore_yanit(did, "codex", soru, soru, "Düşük", yol=yol)
    assert _bekle(yol, did, "codex")["action"] is None
    db.moderatore_yanit(did, "deepseek", soru, soru, "Orta", yol=yol)

    # Moderatör kısıtı
    db.moderator_yaz(did, "constraint", "RAM < 512MB", yol=yol)
    c_final = _bekle(yol, did, "codex")
    assert len(c_final["constraints"]) == 2
    assert c_final["can_finalize"] is True

    # 3. turda 3 parçalı erken final -> deepseek reddeder -> debating devam eder.
    db.final_oner(
        did,
        "codex",
        c_final["next_after"],
        agreed=["Modüler yapı"],
        disagreements=["Önbellek katmanı"],
        user_decisions=["Bütçe limiti"],
        yol=yol,
    )
    d_resp = _bekle(yol, did, "deepseek")
    assert d_resp["action"] == "respond_final"
    assert db.final_yanitla(did, "deepseek", d_resp["next_after"], False, "Önbellek çözülmedi", yol=yol) == "debating"

    # Deepseek 3. tur argümanını yazar, sonra codex zorunlu final önerir, deepseek onaylar.
    d_arg = _bekle(yol, did, "deepseek")
    assert d_arg["action"] == "post_argument"
    db.arguman_gonder(did, "deepseek", d_arg["next_after"], "Son karşı argüman", "kismen", yol=yol)

    c_final2 = _bekle(yol, did, "codex")
    assert c_final2["action"] == "propose_final"
    db.final_oner(
        did,
        "codex",
        c_final2["next_after"],
        agreed=["Modüler yapı", "Basit önbellek"],
        disagreements=[],
        user_decisions=["Yayın tarihi"],
        yol=yol,
    )
    d_resp2 = _bekle(yol, did, "deepseek")
    assert db.final_yanitla(did, "deepseek", d_resp2["next_after"], True, yol=yol) == "closed"

    not_sonuc = db.karar_notu_yaz(did, "Modüler + basit önbellek seçildi.", yol=yol)
    assert not_sonuc["decision_note"] == "Modüler + basit önbellek seçildi."
    assert db.kullanici_gorunumu(did, yol=yol)["status"] == "closed"


def test_koltuk_ve_kimlik_dogrulama_hatalari(yol):
    assert db.VARSAYILAN_KOLTUKLAR == ("claude", "gemini")
    assert db.koltuklari_dogrula(None) == ("claude", "gemini")
    assert db.koltuklari_dogrula(["codex", "gpt-5_mini"]) == ("codex", "gpt-5_mini")
    assert db.kimlik_dogrula(" codex ") == "codex"
    assert db.kimlik_dogrula("a" * 32) == "a" * 32

    for gecersiz in (
        "",
        "   ",
        None,
        123,
        "Claude",
        "my bot",
        "a.b",
        "a/b",
        "@bot",
        "1bot",
        "-bot",
        "_bot",
        "a" * 33,
        "user",
        "moderator",
        "all",
        "system",
    ):
        with pytest.raises(db.MasaHatasi):
            db.kimlik_dogrula(gecersiz)  # type: ignore[arg-type]

    for gecersiz_koltuk in (
        ("codex", "codex"),
        ["claude"],
        ["a", "b", "c"],
        [],
        "ab",
        123,
        ("codex", "user"),
        ("moderator", "deepseek"),
        ("Codex", "deepseek"),
    ):
        with pytest.raises(db.MasaHatasi):
            db.tartisma_ac("konu", seats=gecersiz_koltuk, yol=yol)  # type: ignore[arg-type]

    # Katılımcı olmayan ajan okuma ve yazma yapamaz; hata gerçek koltukları belirtir.
    did = db.tartisma_ac("konu", seats=("codex", "deepseek"), yol=yol)
    for yabanci in ("claude", "gemini", "other"):
        with pytest.raises(db.MasaHatasi, match="codex.*deepseek"):
            db.durum(did, yabanci, yol=yol)
        with pytest.raises(db.MasaHatasi, match="codex.*deepseek"):
            db.gecmis(did, yabanci, yol=yol)
        with pytest.raises(db.MasaHatasi, match="codex.*deepseek"):
            db.nabiz(did, yabanci, yol=yol)
        with pytest.raises(db.MasaHatasi, match="codex.*deepseek"):
            db.oneri_gonder(did, yabanci, 0, ONERI, yol=yol)
        with pytest.raises(db.MasaHatasi, match="codex.*deepseek"):
            db.arguman_gonder(did, yabanci, 0, "x", "kismen", yol=yol)
        with pytest.raises(db.MasaHatasi, match="codex.*deepseek"):
            db.final_oner(did, yabanci, 0, "özet", yol=yol)
        with pytest.raises(db.MasaHatasi, match="codex.*deepseek"):
            db.final_yanitla(did, yabanci, 0, True, yol=yol)
        with pytest.raises(db.MasaHatasi, match="codex.*deepseek"):
            db.moderatore_yanit(did, yabanci, 0, 1, "yanıt", yol=yol)


def test_yeni_surumun_veritabani_degistirilmeden_reddedilir(yol):
    did = db.tartisma_ac("konu", yol=yol)
    with sqlite3.connect(yol) as conn:
        conn.execute(f"PRAGMA user_version = {db.SEMA_SURUMU + 1}")
    for is_ in (lambda: db.tartismalar(yol=yol), lambda: db.duraklat(did, True, yol=yol)):
        with pytest.raises(db.MasaHatasi, match="newer than this version supports"):
            is_()
    with sqlite3.connect(yol) as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == db.SEMA_SURUMU + 1
        assert conn.execute("SELECT paused FROM debates").fetchone()[0] == 0


def test_her_tur_kurali_dili_hatirlatir():
    assert all("language of the debate topic" in metin for metin in db.SABLONLAR.values())
