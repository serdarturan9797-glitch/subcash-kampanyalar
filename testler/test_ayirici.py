"""Kampanya cümlelerinin okunması: ödeme yeri, iade günü, tarih, menüsü karışmış sayfa. Cümleler gerçek kampanya sayfalarından.

Çalıştırma: python -m unittest discover -s testler -t ."""
import datetime
import unittest
from unittest import mock

from toplayici import ayirici as a
from toplayici import kaynaklar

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


class AmazonPrime(unittest.TestCase):
    def test_butun_yazilislari_tek_servistir(self):
        for s in ("Amazon Prime", "Prime Video", "Amazon Prime Video", "AMAZON PRIME", "AmazonPrime", "PrimeVideo", "AmazonPrimeVideo", "Iyzico/AmazonPrimeTR", "primevideo.com"):
            self.assertEqual(["Amazon Prime"], a.servisler(a.kucuk(s + " üyelik ödemesi")), s)

    def test_baska_prime_degildir(self):
        for s in ("Amazon alışverişi", "Türk Telekom Prime tarifesi"):
            self.assertEqual([], a.servisler(a.kucuk(s)), s)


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


class TanitimFiyati(unittest.TestCase):
    def test_ilk_aylar_ucuz_paket_iade_degildir(self):
        o = oku("Kampanya Fiyatı", "İlk 3 Fatura Dönemi", "199", "TL/AY", "Son 9 Fatura Dönemi", "299", "TL/AY", "Ücret iade edilmez.",
                "Kampanya dâhilindeki faydaların %80 ve %100 kullanımları bittiğinde bilgilendirmesi yapılacak mı?", baslik="TV+ Avantajlı Aylık Paket")["odul"]
        self.assertEqual(("INDIRIM", None), (o["tur"], o["oran"]))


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


class YilSonu(unittest.TestCase):
    """Yıl yazmayan tarih bugüne en yakın yıldadır; "15 Aralık - 15 Ocak" iki yıla yayılır (2026-12-26'da bulundu)."""

    def gun(self, bugun, c):
        b = "Netflix üyeliğinde %50 nakit iade"
        k = a.ayir({"kurum": "Deneme", "url": "https://x.y/k", "baslik": b, "metin": b + "\n" + c}, datetime.date.fromisoformat(bugun))
        return k["donem"]["baslangic"], k["donem"]["bitis"], k["bitti"]

    def test_yil_yazmayan_aralik(self):
        for bugun, c, bek in (
                ("2026-12-28", "1 - 31 Ocak", ("2027-01-01", "2027-01-31", False)),
                ("2026-12-28", "15 Aralık - 15 Ocak", ("2026-12-15", "2027-01-15", False)),
                ("2027-01-04", "15 Aralık - 15 Ocak", ("2026-12-15", "2027-01-15", False)),
                ("2026-12-28", "15 Aralık - 15 Ocak 2027", ("2026-12-15", "2027-01-15", False)),
                ("2026-12-28", "15 Aralık 2026 - 15 Ocak", ("2026-12-15", "2027-01-15", False)),
                ("2026-12-28", "1 Aralık - 31 Aralık", ("2026-12-01", "2026-12-31", False)),
                ("2027-01-04", "1 Aralık - 31 Aralık", ("2026-12-01", "2026-12-31", True)),
                ("2027-01-04", "1 Ocak - 31 Mart", ("2027-01-01", "2027-03-31", False)),
                ("2026-07-10", "1 - 31 Temmuz", ("2026-07-01", "2026-07-31", False)),
                ("2026-12-28", "31 Ocak'a kadar geçerlidir.", (None, "2027-01-31", False))):
            self.assertEqual(bek, self.gun(bugun, c), (bugun, c))

    def test_olmayan_gun_calismayi_durdurmaz(self):
        self.assertEqual(("2026-11-01", "2026-11-30", False), self.gun("2026-11-10", "1 - 31 Kasım"))
        self.assertEqual("2026-11-30", self.gun("2026-11-10", "Kampanya 01.11.2026 - 31.11.2026 tarihleri arasında geçerlidir.")[1])
        self.assertIsNone(self.gun("2026-11-10", "Kampanya bitiş tarihi: 31.13.2026")[1])

    def test_ters_tarih_yayina_cikmaz(self):
        k = a.ayir({"kurum": "Deneme", "url": "https://x.y/k", "baslik": "Netflix'te %50 nakit iade", "metin": "Kampanya 15.12.2027 - 15.01.2027 tarihleri arasında geçerlidir."}, BUGUN)
        self.assertEqual(([], 1), (a.denetle([k])[0], len(a.denetle([k])[1])))


class Servisler(unittest.TestCase):
    """KURALLAR 50: kampanya yalnız bankanın "geçerli" dediği servise bağlanır. Cümleler gerçek sayfalardan."""

    def srv(self, c, baslik="Dijital platform harcamalarına %50 iade!"):
        return set(oku(c, baslik=baslik)["servisler"])

    def test_bitisik_yazilan_adlar(self):
        self.assertEqual({"Netflix", "Amazon Prime", "Disney+", "Exxen", "tabii", "MUBI", "TOD", "S Sport+"}, self.srv(
            "Ödül kazanımları, kampanya dijital yayın platformuna sahip (örneğin; Netflix, Iyzico/AmazonPrimeTR, DisneyPlus, Exxen, Tabii, Mubi, TodTV, Ssportplus vb ) işyerlerinde geçerlidir."))
        self.assertEqual({"ChatGPT", "Claude", "Midjourney", "Poe", "Gemini"}, self.srv(
            "Kampanya yapay zeka platformuna sahip (örneğin; Chatgbt, Claude, Ideogram, Midjourney, Nova, Poe, Gemini vb) işyerlerinde geçerlidir.", "Yapay Zekâ Harcamana %50 İade!"))

    def test_listedeki_max(self):
        self.assertEqual({"Fizy", "TV+", "Storytel", "Max", "Exxen", "GAİN", "TOD", "S Sport+", "MUBI", "Deezer"}, self.srv(
            "Paycell Kart ile Fizy, TV+, Storytel, Max, Exxen, GAIN, TOD, S Sport+, Mubi ve Deezer’da üyelik bedelinin ödenmesi durumunda kazanılacaktır."))
        self.assertNotIn("Max", self.srv("Netflix ve Spotify ödemelerinde geçerlidir. Çekilişle iPhone 18 Pro Max, saat ve tablet kazan."))

    def test_x(self):
        self.assertEqual({"Instagram", "X Premium"}, self.srv("Instagram ve X’te yapılacak doğrulanmış hesap ödemelerinde geçerlidir.", "Instagram ve X’te anında %20 nakit iade!"))

    def test_sartta_gecen_servis_sayilmaz(self):
        self.assertEqual({"TOD"}, self.srv(
            "Kupon Kodu girişinde cep telefonu numarasının halihazırda herhangi bir DIGITURK uydu aboneliğine veya (güncel adıyla) beIN CONNECT platformu aboneliğine kayıtlı olmaması gerekmektedir.",
            "TOD Taraftar Paketiyle %50 iade"))
        self.assertEqual({"Tivibu"}, set(a.ayir({"kurum": "Türk Telekom", "url": "https://x.y/k", "baslik": "Prime Netflix Tarifeleri Tivibu GO Kampanyası", "metin": "Netflix Prime Tarifelerine gelenler Tivibu GO kazanıyor."}, BUGUN)["servisler"]))

    def test_menudeki_ad_sayilmaz(self):
        k = oku("Ebeveyn güvenlik uygulaması 12 ay hediye!", "• Sınırsız ChatGPT", baslik="FindMyKids'de 12 ay hediye abonelik")
        self.assertEqual([], k["servisler"]); self.assertEqual([], a.denetle([k])[0])

    def test_alt_alta_liste_sayilir(self):
        self.assertEqual({"Netflix", "Spotify", "Exxen"}, set(oku("Geçerli platformlar:", "• Netflix", "• Spotify", "• Exxen", baslik="Dijital platformlarda %50 iade")["servisler"]))

    def test_kod_girilen_magaza_magaza_kampanyasi_degil(self):
        k = oku("https://hbrturkiye.com üzerinden yapacağınız alışverişlerde ve Google Play uygulamasında İndirim Kodu bölümüne, aldığınız kodu girerek indirimden faydalanabilirsiniz.", baslik="Harvard Business Review Dijital aboneliklerde %20 indirim fırsatı!")
        self.assertEqual([], k["magaza_kampanyasi"])

    def test_servisi_belirsiz(self):
        k = oku("Seçili platformlarda yapacağınız harcamalara iade verilir.", baslik="Dijital platformlarda %50 nakit iade")
        self.assertTrue(k["servis_belirsiz"]); self.assertEqual(1, len(a.denetle([k])[0]))
        self.assertFalse(oku()["servis_belirsiz"])


class IlkKez(unittest.TestCase):
    def test_baska_urunun_yeni_musterisi_sayilmaz(self):
        self.assertFalse(oku("YENİ MÜŞTERİLERE ÖZEL %37,00 FAİZ CEPTETEB VADELİ HESAP’TA")["uygunluk"]["yeni_musteri"])
        self.assertTrue(oku("Kampanya yalnızca Aralık ayında ilk kez Tami kart alan yeni müşterilere özeldir.")["uygunluk"]["yeni_musteri"])

    def test_ilk_uyelik_odemesi_bir_kezdir(self):
        l = oku("Hediye para, ilk Instagram Plus üyeliği ödemesinde otomatik olarak kullanılacaktır.", "Kampanya her ay yenilenir.", baslik="Instagram Plus'ın %50'si bizden!")["limitler"]
        self.assertTrue(l["musteri_basina_bir_kez"]); self.assertEqual("KAMPANYA", l["yenilenme"])


class HarcamaKademesi(unittest.TestCase):
    """İş Bankası yapay zekâ (Aralık 2026): özet %10 diyor, koşullar iki basamak. Koşullar esas, düşük basamak sayılır (sahibinin kararı)."""
    OZET = "Seçili platformlardan yapacağınız 400 TL ve üzeri harcamalarınıza %10 azami 250 TL’ye Varan MaxiPuan kazanma fırsatı!"
    KADEME = "1 Aralık 2026 – 3 Ocak 2027 tarihleri arasında yapacağınız 500 TL – 1.499 TL arası ilk yapay zeka harcamanıza 100 TL, 1.500 TL ve üzeri harcamanıza 250 TL MaxiPuan kazanma fırsatı!"
    ILK = "Kampanyaya 2026 yılında ilgili işyerlerinin herhangi birinden ilk defa yapılacak işlem dahil edilecektir."
    TAVAN = "Bir müşteri kampanyadan en fazla 250 TL MaxiPuan kazanabilir."

    def test_kosuldaki_kademe_ozetteki_yuzdeyi_gecer(self):
        k = oku(self.OZET, self.KADEME, self.ILK, self.TAVAN, baslik="Yapay Zeka Ödemenize MaxiPuan!")
        self.assertEqual(("SABIT", None, 100), (k["odul"]["deger_tipi"], k["odul"]["oran"], k["odul"]["tutar"]))
        self.assertEqual((500, 100, True), (k["limitler"]["en_az_harcama"], k["limitler"]["toplam_tavan"], k["limitler"]["ilk_harcama"]))

    def test_alt_sinir_dusuk_basamaktan_gelir(self):
        # N Kolay dijital oyun: ödül 200 TL (düşük basamak) iken alt sınır 4.500 TL (yüksek basamak) yazılıyordu
        k = oku("Toplam 2.000 TL- 3.499 TL arasındaki harcamaya 200 TL, 3.500 TL- 4.499 TL arasındaki harcamaya 400 TL, 4.500 TL ve üzerindeki harcamaya 500 TL iade kazanırsın.",
                "Her müşteri kampanyadan yalnızca bir defa faydalanabilir ve en fazla 500 TL iade kazanabilir.", baslik="Dijital oyun harcamana 500 TL’ye varan iade!")
        self.assertEqual((200, 2000), (k["odul"]["tutar"], k["limitler"]["en_az_harcama"]))
        self.assertTrue(k["limitler"]["musteri_basina_bir_kez"])   # iki ödemeye 200 + 200 TL yazılmasın

    def test_kademe_yoksa_yuzde_kalir(self):
        k = oku(self.OZET, self.TAVAN, baslik="Yapay Zeka Ödemenize MaxiPuan!")
        self.assertEqual(("YUZDE", 10, 400, 250), (k["odul"]["deger_tipi"], k["odul"]["oran"], k["limitler"]["en_az_harcama"], k["limitler"]["toplam_tavan"]))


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


class GecmisDonem(unittest.TestCase):
    """Maximum, süren kampanyanın altına aynı başlıkla eski dönemlerini de yazıyor ("Geçmiş Kampanyalarımız")."""
    URL = "https://www.maximum.com.tr/kampanyalar/yapay-zeka-odemenize-maxipuan"
    KOSUL = ("<p>{} tarihleri arasında Maximum Kart’ınızla ChatGPT (OpenAI), Claude ve Google Gemini aboneliğinize yapacağınız {}</p>"
             "<p>Ödül kullanımı: Kampanya müşteri bazındadır. Bir müşteri kampanyadan en fazla 250 TL MaxiPuan kazanabilir.</p>")
    BASLIK = "Yapacağınız İlk Yapay Zeka Ödemenize {}MaxiPuan!"

    def sayfa(self, gecmis, suren=True, sekme=None):
        h = "<h2>2026 Yılında " + self.BASLIK.format("250 TL’ye Varan ") + "</h2>"
        eski = "".join(f"<div>01 {ay} 2026 {h[4:-5]}</div>" + self.KOSUL.format(f"1-{gun} {ay} 2026", "400 TL ve üzeri harcamalarınıza %10 MaxiPuan!")
                       for ay, gun in (("Kasım", 30), ("Ağustos", 31)))
        html = ("<title>" + (sekme or self.BASLIK.format("")) + " | Maximum</title><ul><li>BİREYSEL</li></ul>" + h
                + (self.KOSUL.format("1 Aralık 2026 – 3 Ocak 2027", "1.500 TL ve üzeri harcamanıza 250 TL MaxiPuan!") if suren
                   else "<p>Kampanya Bulunamadı.</p><p>Güncel kampanyalara buradan ulaşabilirsiniz.</p>")
                + ("<h3>Geçmiş Kampanyalarımız</h3>" + eski if gecmis else "") + "<div>Maximum Özellikler</div><p>Maximum Mobil</p>")
        with mock.patch.object(kaynaklar, "getir", return_value=html):
            return kaynaklar.Maximum().oku(self.URL, None)

    def test_suren_donem_okunur(self):
        d = self.sayfa(True)
        self.assertIn("3 Ocak 2027", d["metin"])
        self.assertNotIn("Ağustos", d["metin"]); self.assertNotIn("Kasım", d["metin"])
        k = a.ayir(d, BUGUN)
        self.assertEqual(("2026-12-01", "2027-01-03", False), (k["donem"]["baslangic"], k["donem"]["bitis"], k["bitti"]))

    def test_yalniz_gecmisi_kalan_kampanya_bitmis_sayilir(self):
        self.assertTrue(a.ayir(self.sayfa(True, suren=False), BUGUN)["bitti"])
        self.assertTrue(a.ayir(self.sayfa(True, suren=False, sekme="Maximum’dan Yapay Zeka Fırsatı"), BUGUN)["bitti"])  # sekme adı sayfada geçmiyor

    def test_gecmisi_olmayan_sayfa_degismez(self):
        self.assertEqual(self.sayfa(False)["metin"], self.sayfa(True)["metin"])


if __name__ == "__main__":
    unittest.main()
