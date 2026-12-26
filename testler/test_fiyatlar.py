"""python -m unittest testler.test_fiyatlar   (internet gerekmez)"""
import unittest

from toplayici import fiyatlar as f
from toplayici import magaza as m


def kat(*p, ad="Max"):
    return {"id": ad, "ad": ad, "paketler": [dict(ad=a, donem=d, fiyat=x, **{"not": n}) for a, d, x, n in p]}


def durum(s, o):
    return [(p["durum"], p["yeni"]) for p in f.karsilastir(s, o)["paketler"]]


class Magaza(unittest.TestCase):
    def test_kurus(self):
        self.assertEqual([259999, 129900, 6000, 109900, 25990, None], [m.kurus(x) for x in ("2.599,99", "1,299.00", "60", "1.099", "259,9", "x")])

    def test_yalniz_tl(self):
        self.assertEqual([11500, 25990], m.tl_bul("₺115/ay, $9.99, 12 €, 259,90 TL"))

    def test_app_store_satirlari(self):
        h = '<div class="text-pair x"><span>Pro &amp; Co</span> <span>₺1.919,99</span></div><div class="text-pair x"><span>US</span> <span>$5.99</span></div>'
        self.assertEqual([("Pro & Co", 191999)], m.app_store(h))

    def test_play_baska_uygulamanin_araligini_almaz(self):
        self.assertIsNone(m.google_play('["Öğe başına ₺0,59-₺51.100,00",[0]]', "com.netflix.mediaclient"))

    def test_donem(self):
        self.assertEqual(["year", "month", "week", "diger", "diger", None],
                         [m.donem_addan(x) for x in ("Pro - Yearly", "Aylık Premium", "One Week", "6 months", "Lifetime", "Premium")])


class Karsilastirma(unittest.TestCase):
    def test_oranla_donem(self):
        net, b = f.satirlari_coz([("Standard", 25990), ("Standard", 259999)], "Max")
        self.assertEqual({"month": [25990], "year": [259999]}, {d: e["fiyatlar"] for (_, d), e in net.items()})
        self.assertEqual([], b)

    def test_belirsiz_donem_tahmin_edilmez(self):
        net, b = f.satirlari_coz([("Super", 120999), ("Super", 32999), ("Super", 13999)], "Duolingo")
        self.assertEqual({}, net); self.assertEqual(3, len(b))

    def test_kredi_paket_sayilmaz(self):
        self.assertEqual(({}, []), f.satirlari_coz([("Canva Credit", 11999), ("Nice Tip", 5999)], "Canva"))

    def test_web_kesin_degisim(self):
        s = kat(("Standart", "month", 22990, ""))
        self.assertEqual([("DEGISTI", 25990)], durum(s, {"web": [{"ad": "Standart", "donem": "month", "fiyat": 25990}]}))

    def test_yalniz_app_store_farkliysa_sorulur(self):
        s = kat(("Standart", "month", 22990, ""))
        self.assertEqual("SUPHELI", durum(s, {"app_store": [("Standard", 25990), ("Standard", 259999)]})[0][0])

    def test_web_ayni_app_store_farkli_zam_degildir(self):
        s = kat(("Standart", "month", 22990, ""))
        r = f.karsilastir(s, {"web": [{"ad": "Standart", "donem": "month", "fiyat": 22990}], "app_store": [("Standard Monthly", 25990)]})["paketler"][0]
        self.assertEqual(("AYNI", 22990, 25990), (r["durum"], r["web"], r["app_store"]))

    def test_web_degisti_app_store_eski_kaldi(self):
        s = kat(("Standart", "month", 22990, ""))
        self.assertEqual([("DEGISTI", 25990)], durum(s, {"web": [{"ad": "Standart", "donem": "month", "fiyat": 25990}], "app_store": [("Standard Monthly", 22990)]}))

    def test_iki_fiyattan_biri_eskiyse_dogrulanir(self):
        s = kat(("Pro", "month", 9999, ""), ad="Canva")
        self.assertEqual([("AYNI", 9999)], durum(s, {"app_store": [("Canva Pro - Monthly", 23999), ("Canva Pro - Monthly", 9999)]}))

    def test_iki_yeni_fiyat_sorulur(self):
        s = kat(("Pro", "month", 5999, ""), ad="Canva")
        self.assertEqual([("SUPHELI", None)], durum(s, {"app_store": [("Canva Pro - Monthly", 23999), ("Canva Pro - Monthly", 9999)]}))

    def test_asiri_degisim_sorulur(self):
        s = kat(("Starter (App Store TR)", "month", 44999, ""), ad="HeyGen")
        self.assertEqual("SUPHELI", durum(s, {"app_store": [("Starter Monthly", 4999999)]})[0][0])

    def test_okunamayan_kalkti_sayilmaz(self):
        self.assertEqual([("OKUNAMADI", None)], durum(kat(("Standart", "month", 22990, "")), {"hata": {"web": "403"}}))

    def test_yeni_paket(self):
        r = f.karsilastir(kat(("Standart", "month", 25990, "")), {"app_store": [("Standard Monthly", 25990), ("Premium Monthly", 34990)]})
        self.assertEqual([("Premium Monthly", [34990])], [(p["ad"], p["fiyatlar"]) for p in r["yeni_paketler"]])

    def test_yuvarlama_farki_degisim_degil(self):
        self.assertEqual([("AYNI", 198000)], durum(kat(("Classic (yıllık)", "year", 198000, ""), ad="MUBI"), {"app_store": [("MUBI Classic Yearly", 197999)]}))

    def test_fiyatsiz_paket_yalniz_app_store_sorulur(self):
        s = kat(("Pro", "month", None, ""), ad="VEED")
        self.assertEqual([("SUPHELI", 249999)], durum(s, {"app_store": [("Pro (Monthly)", 249999)]}))

    def test_web_ve_magaza_cok_farkliysa_sorulur(self):
        s = kat(("Premium", "month", None, ""), ad="MyFitnessPal")
        self.assertEqual("SUPHELI", durum(s, {"web": [{"ad": "Premium", "donem": "month", "fiyat": 2699}], "app_store": [("Premium Monthly", 89999)]})[0][0])

    def test_dakikali_abonelik_kredi_sayilmaz(self):
        net, _ = f.satirlari_coz([("300 Minutes (Monthly)", 49999), ("660 Credits", 59999)], "Transkriptor")
        self.assertEqual([[49999]], [e["fiyatlar"] for e in net.values()])

    def test_bolunmus_fiyat(self):
        self.assertEqual(4999, f.web_oku("Paket\nAylık\n49\n,99 TL", [{"ad": "P", "donem": "month", "desen": r"Aylık ([\d.,]+) TL"}])[0][0]["fiyat"])

    def test_web_deseni_iki_fiyat_bulursa_almaz(self):
        p = [{"ad": "Standart", "donem": "month", "desen": r"Standart plan: Ayda ([\d.,]+) TL"}]
        self.assertEqual(38999, f.web_oku("Standart plan: Ayda 389,99 TL", p)[0][0]["fiyat"])
        self.assertEqual([], f.web_oku("Standart plan: Ayda 389,99 TL Standart plan: Ayda 1,99 TL", p)[0])


class Yayinci(unittest.TestCase):
    """Adı benzeyen başka uygulamanın fiyatı okunmaz (2026-12-26: Higgsfield'i "Felix Lindner" yayınlıyordu)."""
    APP = '<script>{"author":{"@type":"Organization","name":"%s","url":"https://apps.apple.com/tr/developer/x/id1"}}</script>'
    PLAY = '<a href="/store/apps/dev?id=57"><span>%s</span></a>'

    def test_yayinci_okunur(self):
        self.assertEqual("Higgsfield, Inc.", m.yayinci(self.APP % "Higgsfield, Inc."))
        self.assertEqual("Box", m.yayinci(self.PLAY % "Box"))
        self.assertIsNone(m.yayinci("<html></html>"))

    def test_yanlis_yayinci_hata(self):
        k = {"yayinci": {"app_store": "Higgsfield, Inc."}}
        with self.assertRaises(ValueError):
            f.dogru_uygulama(self.APP % "Felix Lindner", k, "app_store")
        for ad in ("Higgsfield, Inc.", "HIGGSFIELD INC"):
            f.dogru_uygulama(self.APP % ad, k, "app_store")
        f.dogru_uygulama("<html></html>", k, "app_store")   # okunamadı: engellemez
        f.dogru_uygulama(self.APP % "Felix Lindner", {}, "app_store")

    def test_her_kaynagin_yayincisi_yazili(self):
        import json
        with open(f.KAYNAKLAR, encoding="utf-8") as d:
            kay = json.load(d)
        self.assertEqual([], [(s, y) for s, k in kay.items() for y in ("app_store", "google_play") if k.get(y) and not (k.get("yayinci") or {}).get(y)])


class ResmiKaynak(unittest.TestCase):
    """Sahibinin kuralı (2026-12-26): fiyat yalnız servisin kendi sitesinden ya da mağazadan, Türkiye fiyatı; haber ve karşılaştırma sitesi olmaz."""
    # sitesi başka adreste duran servislerin yine kendi firmasına ait adresleri
    AYNI_FIRMA = {"Amazon Prime": "amazon.com.tr", "Max": "hbomax.com", "iCloud+": "apple.com", "OneDrive": "microsoft.com"}

    @staticmethod
    def alan(adres):
        from urllib.parse import urlparse
        p = urlparse(adres if "//" in adres else "https://" + adres).netloc.lower().removeprefix("www.").split(".")
        return ".".join(p[-3:]) if len(p) > 2 and len(p[-1]) == 2 and p[-2] in ("com", "net", "org", "gov") else ".".join(p[-2:])

    def test_web_kaynagi_servisin_kendi_sitesi(self):
        import json
        import os
        with open(f.KAYNAKLAR, encoding="utf-8") as d:
            kay = json.load(d)
        with open(os.path.join(f.KOK, "servisler.json"), encoding="utf-8") as d:
            site = {s["id"]: s.get("site") or "" for s in json.load(d)["servisler"]}
        yabanci = [(s, w["url"]) for s, k in kay.items() for w in k.get("web") or []
                   if self.alan(w["url"]) not in (self.alan(site.get(s, "")), self.AYNI_FIRMA.get(s))]
        self.assertEqual([], yabanci)


if __name__ == "__main__":
    unittest.main()
