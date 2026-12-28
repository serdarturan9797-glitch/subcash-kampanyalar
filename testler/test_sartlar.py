"""Kampanyanın ön şartı (SubCash KURALLAR 55): hangi cümle şarttır, uygulamada hangi soru çıkar, hangi şart "aynı şart"tır.
Cümleler gerçek kampanya sayfalarından. Çalıştırma: python -m unittest discover -s testler -t ."""
import datetime
import json
import unittest

from toplayici import ayirici as a
from toplayici import sartlar as s

BUGUN = datetime.date(2026, 12, 28)


def oku(*satirlar, kurum="Deneme", kod="k", baslik="Netflix üyeliğinde %50 nakit iade"):
    k = a.ayir({"kurum": kurum, "url": "https://x.y/" + kod, "baslik": baslik, "metin": "\n".join((baslik, "Kampanya 01.12.2026 - 31.12.2026 tarihleri arasında geçerlidir.") + satirlar)}, BUGUN)
    return k["uygunluk"]


def sorular(*c, **ek):
    return [s["soru"] for s in oku(*c, **ek)["sartlar"]]


def kimlik(*c, **ek):
    return [s["kimlik"] for s in oku(*c, **ek)["sartlar"]]


PAPARA = "Kazanmak için {} aylarında Papara Card ile toplamda en az {} TL harcama yapman gerekir."
UPTION = ("Kampanyadan yalnızca son 90 gün içinde en az bir yurt dışı para gönder-al veya toplam 30.000 ₺ ve üzeri giden EFT-FAST işlemi yapanlar yararlanabilir. "
          "Kart işleminden önceki son 90 güne bakılır ve şartlara uygun işlemi/işlemleri olan müşterilere nakit iade yapılır.")


class Taninan(unittest.TestCase):
    def test_harcama(self):
        self.assertEqual(["Papara Card ile iki ayda toplam en az 750 TL harcıyor musun?"], sorular(PAPARA.format("Kasım ve Aralık", "750"), kurum="Papara"))

    def test_ay_adi_degisince_ayni_sart_tutar_degisince_baska(self):
        k = [kimlik(PAPARA.format(*x), kurum="Papara") for x in (("Kasım ve Aralık", "750"), ("Aralık ve Ocak", "750"), ("Aralık ve Ocak", "1.000"))]
        self.assertEqual(k[0], k[1])
        self.assertNotEqual(k[1], k[2])

    def test_para_gonderme(self):
        self.assertEqual(["Son 90 günde yurt dışı para transferi yaptın mı ya da toplam en az 30.000 TL EFT/FAST gönderdin mi?"], sorular(UPTION, kurum="Uption"))
        self.assertEqual(kimlik(UPTION, kurum="Uption", kod="spotify"), kimlik(UPTION, kurum="Uption", kod="disney"))

    def test_ekstre(self):
        for c, tl in (("Kampanyadan yararlanmak için kesilmiş olan son Hadi Black Kredi Kartı ekstresinin en az 10.000 TL tutarında olması gerekmektedir.", "10.000"),
                      ("1 Ocak 2026 tarihinden itibaren Kampanyamızdan yararlanmak için ilgili CEPTETEB Dijital Kredi Kartı’na ait kesilmiş son ekstrenin en az 25.000 TL olması gerekmektedir.", "25.000")):
            self.assertEqual([f"Kartının son ekstresi en az {tl} TL mi?"], sorular(c))

    def test_uyelik_duzeyi(self):
        self.assertEqual(["“Ayın Enparalısı” mısın?"], sorular("Kampanyadan yararlanmak için Ayın Enparalısı olmanız yeterli!", "Kampanyadan yararlanmak için harcama yaptığınız ayın sonuna kadar \"Ayın Enparalısı\" olmanız gerekir.", kurum="Enpara"))
        self.assertEqual(["N Kolay Extra’lı mısın?"], sorular("Kampanya Haziran 2025 ve sonrasında, N Kolay Extra’lı olan müşteriler için geçerlidir.", kurum="N Kolay"))

    def test_ogrenci_ve_aylik_harcama(self):
        s = sorular("2003 yılı veya sonrasında doğmuş olmanız ve sistemlerimizdeki çalışma durumunuzun “Öğrenci” olarak gözükmesi,",
                    "Ay boyunca Enpara Kredi Kartı veya Encard’ınız ile yapacağınız toplam harcamaların en az 7.500 TL olması,", kurum="Enpara")
        self.assertEqual(["Enpara’da öğrenci olarak mı kayıtlısın?", "Enpara kartınla ayda toplam en az 7.500 TL harcıyor musun?"], s)

    def test_yakin_zamanda_alisveris(self):
        self.assertEqual(["Son 3 ayda bu bankanın kartıyla en az bir alışveriş yaptın mı?"], sorular(
            "5) Bankamatik Kartı ya da kredi kartı ile kampanyaya katılım tarihinden önceki son 3 aylık dönemde en az bir adet alışveriş işlemi bulunan müşterilerimize link gönderilecektir."))

    def test_kimlik_dogrulama(self):
        self.assertEqual(["Tami’de kimlik doğrulamanı tamamladın mı?"], sorular("Kampanyadan yararlanılabilmesi için müşterinin kimlik doğrulama sürecini tamamlamış olması gerekmektedir.", kurum="Tami"))
        self.assertEqual(["Vodafone Pay’de hesap doğrulamanı tamamladın mı?"], sorular(
            "Kampanyadan Vodafone Pay uygulaması üzerinden kampanya döneminde harcama yapan ve Hesap Doğrulama işlemini başarılı bir şekilde tamamlamış kullanıcılar yararlanabilir.", kurum="Vodafone Pay"))

    def test_uygulamada_gorene_ozel_yalniz_o_kampanyadir(self):
        c = "Kampanya kişiye özeldir. Yalnızca Paycell uygulamasında görüntüleyen kullanıcılar katılabilir."
        self.assertEqual(["Bu kampanyayı Paycell uygulamasında görüyor musun?"], sorular(c, kurum="Paycell"))
        self.assertNotEqual(kimlik(c, kurum="Paycell", kod="a"), kimlik(c, kurum="Paycell", kod="b"))


class Taninmayan(unittest.TestCase):
    """Türü tanınmayan şartta tahmin yok: bankanın kendi cümlesi sorulur."""
    def test_bankanin_cumlesi(self):
        for c in ("Marka faydası aktif Storytel aboneliği olmayan ve son 6 ayda benzer bir Storytel kampanyasından yararlanmamış kullanıcılar için geçerlidir.",
                  "Paket sadece Turkcell Ailem üyelerine özeldir.",
                  "Kampanyadan yalnızca Trendyol Plus ve Shell ClubSmart üyeleri yararlanabilir.",
                  "Kampanyadan Prime Netflix tarifelerindeki müşteriler faydalanabilir.",
                  "Kampanyadan yararlanabilmek için Hayat Finans banka kartına sahip olmanız ve yakınınıza en az 1 adet Biz Kart tanımlamış olmanız gerekmektedir.",
                  "Kampanyadan faydalanabilmek için, kampanyaya katılmadan önce açık rıza tercihlerinin açık olması ve en az bir ticari elektronik ileti izninin verilmiş olması gereklidir."):
            s = oku(c)["sartlar"]
            self.assertEqual(1, len(s), c)
            self.assertEqual(("DIGER", "Bu şartı sağlıyor musun?", c), (s[0]["tur"], s[0]["soru"], s[0]["cumle"]))


class SartDegil(unittest.TestCase):
    def test_sure_yazisi(self):
        for c in ("Son 5 Gün", "SON 125 GÜN", "Son 3 gün!"):
            self.assertEqual(([], None), (oku(c)["sartlar"], oku(c)["on_kosul"]), c)

    def test_her_kampanyada_gecen_cumleler(self):
        for c in ("Kampanya kişiye özeldir.", "Kampanyaya katılım koşulu bulunmamaktadır.", "Kampanyadan her müşteri en fazla 1 kez yararlanabilir.",
                  "Kampanyadan yararlanabilmek için harcama yapmadan önce PeP mobil üzerinden ”KAMPANYAYA KATIL” butonuna tıklanması gerekmektedir.",
                  "Kampanyadan yararlanabilmek için ödeme işleminin App Store üzerinden Turkcell faturasına yansıtılarak yapılması gerekmektedir.",
                  "Avantajdan yararlanabilmek için bir Google hesabı gereklidir.",
                  "Kampanyadan yararlanılabilmesi için minimum 250 TL’lik satın alma yapılması gerekmektedir.",
                  "Hediye paranın geçerlilik süresi 2 haftadır.",
                  "Kampanya kapsamında tek seferde yapılan 400 TL ve üzeri harcamalarda geçerlidir."):
            self.assertEqual([], oku(c)["sartlar"], c)

    def test_kendi_sorusu_olan_iki_kez_sorulmaz(self):
        """Yeni müşteri, ilk abonelik ve operatör ayrı sorulur."""
        for c in ("Kampanya yalnızca Aralık ayında ilk kez Tami kart alan yeni müşterilere özeldir.",
                  "Yalnızca yeni Google Play Müzik, YouTube Premium ve YouTube Music Premium müşterileri yararlanabilir.",
                  "Kampanyadan yalnızca faturalı ve faturasız TT Mobil bireysel müşterileri faydalanabilir.",
                  "Paketten aktif tüm Vodafone Bireysel Faturalı, Faturasız ve Kurumsal mobil tüm tarifelerdeki aboneler ücretsiz olarak yararlanabilir.",
                  "Kampanyadan sadece ON Dijital müşterileri faydalanabilir."):
            self.assertEqual([], oku(c)["sartlar"], c)

    def test_menu_yazisi(self):
        self.assertEqual([], oku("Otomatik Ödeme Talimatı", "65 Yaş ve Üzerine Özel Süper65", "16 Yaş Altına Özel İlk Hattım")["sartlar"])


def supheli(*c, bakilan=(), **ek):
    k = a.ayir({"kurum": "Deneme", "url": "https://x.y/k", "baslik": "Netflix üyeliğinde %50 nakit iade", "metin": "\n".join(("Netflix üyeliğinde %50 nakit iade",) + c)}, BUGUN)
    return [x["cumle"] for x in s.bakilacaklar([k], {s.iz(b) for b in bakilan})]


class Bakilacak(unittest.TestCase):
    """Şart olabilecek ama tanınmayan cümle sessizce geçilmez: raporda ve bildirimde "bakılacak" olur."""
    VIP = "Kampanyadan yalnızca Altın Kulüp seviyesindeki müşterilerimiz yararlanabilir."

    def test_tanimadigi_cumle_yazilir(self):
        for c in (self.VIP, "Kampanyaya katılmak için maaşını bankamızdan alman gerekir.", "Hesabında en az 5.000 TL bakiye bulunması gerekmektedir.",
                  "Bu avantaj otomatik ödeme talimatı veren müşterilerimize özeldir."):
            self.assertEqual([c], supheli(c), c)

    def test_taninan_sart_yazilmaz(self):
        self.assertEqual([], supheli(UPTION))
        self.assertEqual([], supheli(PAPARA.format("Kasım ve Aralık", "750")))

    def test_taninan_sartin_baska_sozle_yinelenmesi_yazilmaz(self):
        self.assertEqual([], supheli("Kampanyadan yararlanmak için Ayın Enparalısı olmanız yeterli!", "Harcama yaptığınız her ay, ayın son gününe kadar “Ayın Enparalısı” olmanız yeterli."))

    def test_cumlesiyle_sorulacak_sarta_da_bir_kez_bakilir(self):
        c = "Paket sadece Turkcell Ailem üyelerine özeldir."
        self.assertEqual([c], supheli(c))
        self.assertEqual([], supheli(c, bakilan=[c]))

    def test_bakilan_cumle_yeni_ayda_yeniden_cikmaz(self):
        eski = "31 Aralık 2026 tarihine kadar yalnızca Altın Kulüp seviyesindeki müşterilerimiz yararlanabilir."
        self.assertEqual([], supheli("31 Ocak 2027 tarihine kadar yalnızca Altın Kulüp seviyesindeki müşterilerimiz yararlanabilir.", bakilan=[eski]))

    def test_tutari_degisen_cumleye_yeniden_bakilir(self):
        c = "Hesabında en az {} TL bakiye bulunması gerekmektedir."
        self.assertEqual([c.format("9.000")], supheli(c.format("9.000"), bakilan=[c.format("5.000")]))

    def test_her_sayfada_gecen_cumle_yazilmaz(self):
        for c in ("Kampanya kişiye özeldir.", "Kampanyaya katılım koşulu bulunmamaktadır.", "Banka kampanya koşullarında değişiklik yapma hakkını saklı tutar.",
                  "Bir müşteri kampanyadan en fazla 1 kez yararlanabilir.", "Kampanya yalnızca servisin web sitesinden yapılan ödemelerde geçerlidir.",
                  "İptal ve iade edilen işlemler için nakit iade geri alınır.", "Kampanya 01.12.2026 - 31.12.2026 tarihleri arasında geçerlidir."):
            self.assertEqual([], supheli(c), c)

    def test_bugunku_listenin_hepsine_bakildi(self):
        """28 Aralık 2026'da listedeki her şüpheli cümle okundu; dosya bozulursa hepsi yeniden çıkar."""
        self.assertGreater(len(s.bakilanlar()), 40)

    def test_ayni_cumle_bir_kez(self):
        k = a.ayir({"kurum": "Deneme", "url": "https://x.y/k", "baslik": "Netflix üyeliğinde %50 nakit iade", "metin": "Netflix üyeliğinde %50 nakit iade\n" + self.VIP}, BUGUN)
        b = s.bakilacaklar([k, {**k, "id": "deneme:baska"}], set())
        self.assertEqual([(self.VIP, 2)], [(x["cumle"], x["kampanya_sayisi"]) for x in b])


class EskiUygulama(unittest.TestCase):
    def test_on_kosul_durur(self):
        """Eski sürüm yalnız on_kosul'u okur: ilk şartın cümlesi orada kalır."""
        c = PAPARA.format("Kasım ve Aralık", "750")
        self.assertEqual(c, oku(c, kurum="Papara")["on_kosul"])

    def test_yazilabilir(self):
        json.dumps(oku(UPTION), ensure_ascii=False)


if __name__ == "__main__":
    unittest.main()
