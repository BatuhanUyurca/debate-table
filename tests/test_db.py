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
    with pytest.raises(db.MasaHatasi, match="paused") as e:
        db.moderatore_yanit(did, "claude", soru, soru, "çünkü", yol=yol)
    assert not isinstance(e.value, db.BayatYazma)

    db.duraklat(did, False, yol=yol)
    assert db.moderatore_yanit(did, "claude", soru, soru, "çünkü", yol=yol) > soru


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

    # Aynı ID yeniden kullanıldığında eski heartbeat sızmamalı.
    did2 = db.tartisma_ac("yeni", yol=yol)
    assert did2 == did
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
