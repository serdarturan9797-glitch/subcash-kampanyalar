"""python -m unittest testler.test_fiyat_yayin   (internet gerekmez)"""
import unittest

from toplayici import fiyat_yayin as y
from toplayici import fiyatlar as f


def kat(fiyat=22990, **ek):
    return {"surum": 1, "servisler": [{"id": "Max", "ad": "Max", "paketler": [{"ad": "Standart", "donem": "month", "fiyat": fiyat, "tarih": "2026-11", "not": "", **ek}]}]}


def oneri(durum, yeni, web=None, ios=None, **ek):
    return [{"id": "Max", "paketler": [dict(ad="Standart", donem="month", durum=durum, yeni=yeni, web=web, app_store=ios, neden="", **ek)]}]


def isle(k, o, kararlar=None, otomatik=False):
    yeni, u, b = y.isle(k, o, {"otomatik": otomatik, "kararlar": kararlar or {}}, "2026-12")
    return yeni["servisler"][0]["paketler"][0], u, b


K = "Max|standart.month"


class Yayin(unittest.TestCase):
    def test_ayni_adla_iki_paket_olmaz(self):
        from toplayici.katalog_kontrol import kontrol
        k = kat(); k["servisler"][0]["paketler"].append({"ad": "standart", "donem": "year", "fiyat": 229900})
        self.assertTrue(any("iki paket" in h for h in kontrol(k, None, {})))

    def test_turkce_adli_paket_magazadaki_adla_eslesir(self):
        s = {"id": "X", "ad": "X", "paketler": [{"ad": "1 Haftalık Abonelik", "okuma_adi": "1-Week Subscription (App Store TR)", "yer": "app_store",
                                                 "donem": "week", "fiyat": 22999}]}
        r = f.karsilastir(s, {"app_store": [["1-Week Subscription", 22999]]})
        self.assertEqual(("AYNI", []), (r["paketler"][0]["durum"], r["yeni_paketler"]))

    def test_gormezden_gelinen_yeni_paket_raporlanmaz(self):
        s = {"id": "Max", "ad": "Max", "paketler": []}
        ok = {"app_store": [["Zorlu Paket Aylık", 12345], ["Başka Paket Aylık", 22345]]}
        ilk = f.karsilastir(s, ok)["yeni_paketler"]
        self.assertEqual(2, len(ilk))
        eski, f.GORMEZDEN = f.GORMEZDEN, __import__("os").path.join(__import__("tempfile").mkdtemp(), "g.json")
        try:
            open(f.GORMEZDEN, "w", encoding="utf-8").write('{"Max": [["Zorlu Paket Aylık", "month"]]}')
            self.assertEqual(["Başka Paket Aylık"], [p["ad"] for p in f.karsilastir(s, ok)["yeni_paketler"]])
        finally:
            f.GORMEZDEN = eski

    def test_kimlik_sabit_kalir(self):
        s = kat()["servisler"][0]; y.kimlik_ver(s)
        self.assertEqual("standart.month", s["paketler"][0]["kimlik"])
        s["paketler"][0]["ad"] = "Standard Plus"; y.kimlik_ver(s)
        self.assertEqual("standart.month", s["paketler"][0]["kimlik"])

    def test_ayni_fiyat_tarihi_tazeler(self):
        p, u, b = isle(kat(), oneri("AYNI", 22990, web=22990, ios=22990))
        self.assertEqual(("2026-12", 22990, [], []), (p["tarih"], p["fiyat"], u, b)); self.assertNotIn("yerler", p)

    def test_okunamayan_eski_tarihle_kalir(self):
        p, _, b = isle(kat(), oneri("OKUNAMADI", None))
        self.assertEqual(("2026-11", 22990, []), (p["tarih"], p["fiyat"], b))

    def test_onaysiz_degisiklik_girmez(self):
        p, u, b = isle(kat(), oneri("DEGISTI", 25990, web=25990, teyit=True))
        self.assertEqual((22990, "2026-11", 0, 1), (p["fiyat"], p["tarih"], len(u), len(b)))

    def test_kabul_yalniz_o_fiyat_icin(self):
        o = oneri("DEGISTI", 25990, web=25990)
        p, u, _ = isle(kat(), o, {K: {"karar": "kabul", "fiyat": 25990}})
        self.assertEqual((25990, "2026-12", [{"fiyat": 22990, "degisti": "2026-12"}], 1), (p["fiyat"], p["tarih"], p["gecmis"], len(u)))
        p, u, b = isle(kat(), o, {K: {"karar": "kabul", "fiyat": 24990}})
        self.assertEqual((22990, 0, 1), (p["fiyat"], len(u), len(b)))

    def test_yok_say(self):
        p, u, b = isle(kat(), oneri("SUPHELI", 4999999, ios=4999999), {K: {"karar": "yok_say", "fiyat": 4999999}})
        self.assertEqual((22990, [], []), (p["fiyat"], u, b)); self.assertNotIn("yerler", p)

    def test_yok_say_belirsiz_fiyat(self):
        self.assertEqual([], isle(kat(), oneri("SUPHELI", None), {K: {"karar": "yok_say", "fiyat": None}})[2])
        self.assertEqual(1, len(isle(kat(), oneri("SUPHELI", 25990, ios=25990), {K: {"karar": "yok_say", "fiyat": None}})[2]))

    def test_otomatik_ikinci_okuma_ister(self):
        self.assertEqual(22990, isle(kat(), oneri("DEGISTI", 25990, web=25990), otomatik=True)[0]["fiyat"])
        self.assertEqual(25990, isle(kat(), oneri("DEGISTI", 25990, web=25990, teyit=True), otomatik=True)[0]["fiyat"])
        self.assertEqual(22990, isle(kat(), oneri("SUPHELI", 25990, ios=25990), otomatik=True)[0]["fiyat"])

    def test_farkli_yer_ayri_ayni_yer_tek(self):
        p, _, b = isle(kat(), oneri("AYNI", 22990, web=22990, ios=25990))
        self.assertEqual((22990, {"app_store": {"fiyat": 25990, "tarih": "2026-12"}}, 0), (p["fiyat"], p["yerler"], len(b)))
        p, _, _ = isle(kat(yerler={"app_store": {"fiyat": 25990, "tarih": "2026-11"}}), oneri("AYNI", 22990, web=22990, ios=22990))
        self.assertNotIn("yerler", p)

    def test_kaynagi_belirsiz_fiyat_iki_yer_gibi_yazilmaz(self):
        p, _, b = isle(kat(), oneri("SUPHELI", 25990, ios=25990))
        self.assertEqual(1, len(b)); self.assertNotIn("yerler", p)

    def test_ayri_tutulan_app_store_fiyati_yeniden_sorulmaz(self):
        s = {"id": "Max", "ad": "Max", "paketler": [{"ad": "Standart", "donem": "month", "fiyat": 22990, "tarih": "2026-11", "not": "",
                                                      "yerler": {"app_store": {"fiyat": 25990, "tarih": "2026-11"}}}]}
        r = f.sonuc_cikar(s, {"app_store": [("Standard Monthly", 27990)]})
        p, _, b = isle({"surum": 1, "servisler": [s]}, [r])
        self.assertEqual((22990, "2026-11", 27990, []), (p["fiyat"], p["tarih"], p["yerler"]["app_store"]["fiyat"], b))

    def test_akla_yatmayan_magaza_fiyati_yazilmaz(self):
        self.assertNotIn("yerler", isle(kat(), oneri("SUPHELI", 4999999, ios=4999999))[0])

    def test_elle_google_play(self):
        p, _, _ = isle(kat(), oneri("OKUNAMADI", None), {K: {"karar": "elle", "google_play": 24990, "tarih": "2026-12"}})
        self.assertEqual((22990, {"google_play": {"fiyat": 24990, "tarih": "2026-12"}}), (p["fiyat"], p["yerler"]))

    def test_gecmis_birikir_ve_yerde_de_tutulur(self):
        p = {"ad": "x", "donem": "month", "fiyat": 100_00, "yerler": {"app_store": {"fiyat": 130_00, "tarih": "2026-11"}}}
        y._degistir(p, 110_00, "2026-12"); y._degistir(p, 120_00, "2027-01"); y._yer(p, "app_store", 150_00, "2027-01")
        self.assertEqual([110_00, 100_00], [g["fiyat"] for g in p["gecmis"]])
        self.assertEqual([{"fiyat": 130_00, "degisti": "2027-01"}], p["yerler"]["app_store"]["gecmis"])

    def test_eksik_okuma_anlasilir(self):
        k = {"A": {"app_store": 1, "web": [1]}, "B": {"app_store": 2}, "C": {}}
        self.assertEqual(1.0, y.okuma_orani({"A": {"app_store": [1], "web": [1]}, "B": {"app_store": [1]}}, k))
        self.assertLess(y.okuma_orani({"A": {"app_store": [], "hata": {"web": "x"}}, "B": {"app_store": [1]}}, k), y.EN_AZ_OKUMA)

    def test_web_hic_okunmadiysa_katalog_degismez(self):
        k = {str(i): {"app_store": i + 1} for i in range(9)} | {"W": {"web": [1]}}
        self.assertEqual(0.0, y.okuma_orani({str(i): {"app_store": [1]} for i in range(9)}, k))

    def test_fiyat_bildirimi_islenir(self):
        import datetime, json, tempfile, os
        from toplayici import bildirimler as bl
        csv = "Zaman damgası,Bildirim no,Tür,Kampanya adı,Paket,Dönem,Doğru fiyat,Ödeme yeri,Açıklama\n1,SB-ABCDEF,Fiyat yanlış,Exxen,Reklamsız,Aylık,399,Web,site\n"
        eski_k, eski_d = bl.KOK, bl.DOSYA
        with tempfile.TemporaryDirectory() as t:
            from pathlib import Path
            bl.KOK = Path(t); bl.DOSYA = Path(t) / "veri" / "bildirim.json"
            try:
                d = bl.isle({"kampanyalar": []}, csv, datetime.date(2026, 12, 21))
                self.assertEqual("alindi", d["durumlar"]["SB-ABCDEF"]["durum"])
                b = json.loads((Path(t) / "veri" / "fiyat" / "bildirilen.json").read_text(encoding="utf-8"))["SB-ABCDEF"]
                self.assertEqual(("Exxen", "Reklamsız", "399", "Web"), (b["baslik"], b["paket"], b["fiyat"], b["yer"]))
            finally:
                bl.KOK, bl.DOSYA = eski_k, eski_d

    def test_girdi_degismez(self):
        k = kat(); isle(k, oneri("AYNI", 22990, web=22990))
        self.assertEqual(kat(), k)

    def test_ikinci_okuma_farkliysa_sorulur(self):
        s = {"id": "Max", "ad": "Max", "paketler": [{"ad": "Standart", "donem": "month", "fiyat": 22990, "not": ""}]}
        w = lambda x: {"web": [{"ad": "Standart", "donem": "month", "fiyat": x}]}
        self.assertEqual("SUPHELI", f.sonuc_cikar(s, {**w(25990), "ikinci": w(22990)})["paketler"][0]["durum"])
        self.assertTrue(f.sonuc_cikar(s, {**w(25990), "ikinci": w(25990)})["paketler"][0]["teyit"])


if __name__ == "__main__":
    unittest.main()
