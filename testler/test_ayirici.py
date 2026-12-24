"""Kampanya cümlelerinin okunması: ödeme yeri, iade günü, tarih, menüsü karışmış sayfa. Cümleler gerçek kampanya sayfalarından.

Çalıştırma: python -m unittest discover -s testler -t ."""
import datetime
import unittest

from toplayici import ayirici as a

BUGUN = datetime.date(2026, 12, 24)


def oku(*satirlar, baslik="Netflix üyeliğinde %50 nakit iade"):
    return a.ayir({"kurum": "Deneme", "url": "https://x.y/k", "baslik": baslik, "metin": "\n".join((baslik, "Kampanya 01.12.2026 - 31.12.2026 tarihleri arasında geçerlidir.") + satirlar)}, BUGUN)


def yer(c, **ek):
    return oku(c, **ek)["kanal"]["kanallar"]


def iade(c):
    o = oku(c)["odeme"]
    return o["tip"], o["tarih"] or o["gun"], o["is_gunu"]


def tarih(c, baslik="Netflix üyeliğinde %50 nakit iade"):
    k = a.ayir({"kurum": "Deneme", "url": "https://x.y/k", "baslik": baslik, "metin": baslik + "\n" + c}, BUGUN)
    return k["donem"]["baslangic"], k["donem"]["bitis"], k["bitti"]


class OdemeYeri(unittest.TestCase):
    def test_gecersiz_sayilan_magaza_gecerli_yazilmaz(self):
        for c in ("Diğer platformlar (ör: iTunes, Google Play, Apple TV vb.) aracılığıyla yapılan harcamalar kampanyaya dahil değildir.",
                  "• Google Play Store ve App Store üzerinden yapılan harcamalar kampanyaya dahil değildir.",
                  "İndirim App Store ve Play Store üzerinden gerçekleştirilecek üyeliklerde geçerli değildir.",
                  "• app store, google play veya appgallery üzerinden yapılan ödemelerde geçerli değildir",
                  "App Store ve Google Play Store üzerinden gerçekleştirilen üyeliklerde kullanılamaz",
                  "• App Store, Google Play Store, AppGallery gibi uygulama mağazaları üzerinden yapılan ödemeler kampanya kapsamında değildir."):
            self.assertEqual(["direct"], yer(c), c)

    def test_istisna_sorulur(self):
        k = oku("• App Store, Google Play Store gibi uygulama mağazaları üzerinden yapılan ödemeler kampanya kapsamında değildir. "
                "Tabii ödemeleri istisna kapsamında olup, yalnızca Google Play Store üzerinden gerçekleştirilen ödemeler kampanya kapsamındadır.")
        self.assertEqual(["direct"], k["kanal"]["kanallar"])
        self.assertTrue(any("istisna" in x for x in k["kontrol"]))

    def test_dahil_olan_magaza_servisin_sitesini_kapatmaz(self):
        self.assertEqual(["direct", "app_store", "google_play"], yer("• Google Play Store ve App Store üzerinden yapılan harcamalar kampanyaya dahildir."))

    def test_magazadan_odeme(self):
        self.assertEqual(["app_store"], yer("Ödeme işleminin App Store üzerinden Turkcell faturasına yansıtılarak yapılması gerekmektedir."))
        k = oku(baslik="Google Play'de %50 indirim")
        self.assertEqual((["google_play"], ["google_play"]), (k["kanal"]["kanallar"], k["magaza_kampanyasi"]))

    def test_adi_gecen_magaza_odeme_yeri_degil(self):
        for c in ("App Store'da indir. Bu sayfa yeni pencerede açılacaktır.",
                  "• Tamamı veya bir kısmı Google Play bakiyesiyle ödenen işlemler kampanyaya dahil değildir."):
            self.assertEqual([], yer(c), c)


class IadeGunu(unittest.TestCase):
    def test_ertesi_ayin_gunu(self):
        self.assertEqual(("ERTESI_AY_GUNU", 7, False), iade("• Kazanılan iadeler bir sonraki ayın 7. gününde Vadesiz TL hesabınıza yatırılır."))
        self.assertEqual(("ERTESI_AY_GUNU", 15, True), iade("• Kampanya ödül yüklemeleri ödemenin yapıldığı ayı takiben her ayın 15. İş gününde yapılacaktır."))
        self.assertEqual(("ERTESI_AY_GUNU", 1, True), iade("• Kazanılan nakit ödüller ilgili ayın kapanışını takip eden 1 iş günü içerisinde cari hesabınıza aktarılacaktır."))
        self.assertEqual(("ERTESI_AY_GUNU", None, False), iade("• Kazanılan ödül tutarı, işlem yapılan ayı takip eden ay içerisinde ödül hesabınıza yüklenecektir."))

    def test_harcamadan_sonra(self):
        self.assertEqual(("HARCAMADAN_SONRA", 5, True), iade("• Kampanyadan kazanılan nakit iadeler 5 iş gününde kredi kartına yansıtılacaktır."))
        self.assertEqual(("HARCAMADAN_SONRA", 30, False), iade("Para iadesi en geç 30 gün sonra ilgili banka tarafından hesaba yansıtılacaktır."))
        self.assertEqual(("HARCAMADAN_SONRA", 2, True), iade("400 TL indirim işlem anında sepete yansımaktadır. %20 iade tutarı ise kartın bağlı olduğu hesaba en geç 2 iş günü içinde yansır."))

    def test_belli_gun(self):
        self.assertEqual(("SABIT_TARIH", "2027-01-15", False), iade("• Kazanılan ParafParalar asıl karta 15.01.2027 tarihine kadar yansıtılacaktır."))
        self.assertEqual(("SABIT_TARIH", "2027-01-14", False), iade("• Kazanılan Worldpuan'lar 14 Ocak 2027 tarihine kadar kredi kartınıza yüklenecek olup, bir gün sonra kullanılabilir olacaktır."))

    def test_hemen(self):
        self.assertEqual("HEMEN", iade("Harcamanın %25'i hesabına anında nakit olarak geçer.")[0])

    def test_iade_gunu_olmayan_cumleler(self):
        for c in ("Harcanan tutarın %50'si oranında indirim iade olarak sağlanacaktır.",
                  "Hediye para Hediye Dünyam alanından görüntülenebilir.",
                  "Kapatılan kartın aynı gün içerisinde yenilenmesi durumunda kampanya yenilenen karta otomatik olarak aktarılır.",
                  "Kullanılmayan puanlar yükleme tarihinden 15 gün sonra geri alınacaktır.",
                  "Kazanılan her hediye para 35 gün geçerlidir."):
            self.assertIsNone(iade(c)[0], c)


class Tarih(unittest.TestCase):
    def test_tek_haneli_gun(self):
        self.assertEqual(("2026-12-01", "2027-01-03", False), tarih("Kampanya 01.12.2026 - 3.01.2027 tarihleri arasında geçerlidir."))
        self.assertEqual(("2026-03-02", "2026-03-31", True), tarih("Kampanya 2.03.2026 – 31.03.2026 tarihleri arasında geçerlidir."))

    def test_oteki_yazimlar(self):
        self.assertEqual(("2026-04-15", "2026-05-15", True), tarih("• Kampanya 15 Nisan 2026 ve 15 Mayıs 2026 tarihleri arasında geçerlidir."))
        self.assertEqual("2026-12-31", tarih("Kampanya, 31 Aralık 2026 saat 23:59’da sona erecektir.")[1])
        self.assertEqual("2026-12-31", tarih("Kampanya bitiş tarihi: 31.12.2026")[1])

    def test_sayfa_bitti_diyor(self):
        self.assertTrue(tarih("Bu Kampanya Sona Ermiştir")[2])
        self.assertTrue(tarih("Kampanya Süresi Dolmuştur")[2])
        self.assertFalse(tarih("Deneme süresi sona erdikten sonra ücret alınır.")[2])


class AsilMetin(unittest.TestCase):
    CUMLE = "Kampanya kapsamında bir müşteri aylık olarak en fazla 300 TL, kampanya süresince en fazla 3.600 TL puan kazanabilir ({})."

    def test_menu_ve_cerez_kosul_sayilmaz(self):
        menu = [f"Menü {i}" for i in range(40)]
        b = "Dijital Platformlarda %50 Puan Fırsatı!"
        m = "\n".join([b, "Çerez Ayarları", *menu, b, "Kampanya Detayları:", *(self.CUMLE.format(i) for i in range(4)), *menu])
        r = a.asil_metin(b, m)
        self.assertNotIn("Menü", r)
        self.assertNotIn("Çerez", r)
        self.assertEqual(4, r.count("3.600 TL"))

    def test_temiz_metin_degismez(self):
        m = "\n".join(["Başlık", *(self.CUMLE.format(i) for i in range(20))])
        self.assertEqual(m, a.asil_metin("Başlık", m))


if __name__ == "__main__":
    unittest.main()
