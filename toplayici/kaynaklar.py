"""Kurum başına bir okuyucu. Her biri kampanya sayfalarının listesini ve her sayfanın başlığını + koşul metnini verir.
Yeni kurum eklemek: aynı kalıpta bir sınıf yazıp KAYNAKLAR listesine koymak."""
import html as _html
import re

from .ortak import Tarayici, arasi, getir, linkler, metne


def _baslik(html: str) -> str:
    m = re.search(r"<h1\b[^>]*>(.*?)</h1>", html, re.S | re.I) or re.search(r"<title>(.*?)</title>", html, re.S | re.I)
    t = re.sub(r"<[^>]+>", " ", m.group(1)) if m else ""
    t = _html.unescape(t)
    t = re.split(r"\s+[|–-]\s+(?:Paycell|Tami|TKPAY|UPTION|Papara)\b", t)[0]
    return re.sub(r"\s+", " ", t).strip()


class Kaynak:
    kurum = ""      # kartın kurum adı, SubCash'teki kart / kampanya sağlayıcısıyla aynı yazım
    kok = ""
    liste_adresi = ""
    desen = ""
    bas: list[str] = []
    son: list[str] = []
    tarayiciyla = False  # ayrıntı sayfası JavaScript ile doluyorsa (ya da düz isteği geri çeviriyorsa) gizli Chrome'la okunur

    def adresler(self, tarayici: Tarayici) -> list[str]:
        return linkler(getir(self.liste_adresi), self.desen, self.kok)

    def html(self, url: str, tarayici: Tarayici) -> str:
        return tarayici.icerik(url) if self.tarayiciyla else getir(url)

    def oku(self, url: str, tarayici: Tarayici) -> dict:
        h = self.html(url, tarayici)
        b = _baslik(h)
        m = metne(h)
        # başlık hem sekme adında hem sayfada geçer: menüyü atlamak için sayfadaki (son) geçişinden başla
        if b and not self.bas:
            i = m.rfind(b[:30], 0, max(len(m) * 2 // 3, 1))
            if i > 0:
                m = m[i:]
        return {"kurum": self.kurum, "url": url, "baslik": b, "metin": arasi(m, self.bas, self.son)}


class Papara(Kaynak):
    kurum = "Papara"
    kok = "https://www.papara.com"
    liste_adresi = "https://www.papara.com/cashback-lp"
    desen = r"/cashback/[a-z0-9-]+"
    son = ["Papara Hesabı Aç", "Anında nakit kazanabileceğin markalar"]

    def oku(self, url: str, tarayici: Tarayici) -> dict:
        h = getir(url)
        b = _baslik(h)
        m = metne(h)
        i = m.find("• " + b)  # sayfa yolu ("• Cashback • Platform Cashback") hemen ardından kampanya başlar
        govde = arasi(m[i + len(b) + 2:] if i >= 0 else m, None, self.son)
        # sayfanın altındaki, bütün kampanyalara ortak şart ("Kazanmak için … en az 750 TL harcama yapman gerekir")
        ortak = re.search(r"Kazanmak için[^.\n]*gerekir\.", m)
        if ortak:
            govde += "\n" + ortak.group(0)
        return {"kurum": self.kurum, "url": url, "baslik": b, "metin": (b + "\n" + govde).strip()}


class Paycell(Kaynak):
    kurum = "Paycell"
    kok = "https://paycell.com.tr"
    liste_adresi = "https://paycell.com.tr/kampanyalar"
    desen = r"/kampanyalar/[a-z0-9-]+"
    bas = ["Kampanyaya Kimler", "Kampanya Geçerlilik", "Kampanyaya Dahil"]
    son = ["İlginizi Çekebilecek", "Geçerlilik Tarihi\n"]

    def adresler(self, tarayici: Tarayici) -> list[str]:
        # liste 7 sayfa ve sayfalar yalnız tıklamayla açılıyor
        sayfa = tarayici.sayfa()
        try:
            sayfa.goto(self.liste_adresi, wait_until="domcontentloaded", timeout=60000)
            sayfa.wait_for_timeout(3000)
            hepsi: list[str] = []
            for n in range(1, 30):
                for h in sayfa.eval_on_selector_all('a[href^="/kampanyalar/"]', "els=>els.map(e=>e.getAttribute('href'))"):
                    u = self.kok + h
                    if u not in hepsi:
                        hepsi.append(u)
                sonraki = sayfa.locator('nav[aria-label="Kampanya sayfalama"] a', has_text=re.compile(rf"^{n + 1}$"))
                if sonraki.count() == 0:
                    break
                sonraki.first.click()
                sayfa.wait_for_timeout(2000)
            return hepsi
        finally:
            sayfa.close()

    def oku(self, url: str, tarayici: Tarayici) -> dict:
        d = super().oku(url, tarayici)
        d["metin"] = (d["baslik"] + "\n" + d["metin"]).strip()
        return d


class Tami(Kaynak):
    kurum = "Tami"
    kok = "https://www.tami.com.tr"
    liste_adresi = "https://www.tami.com.tr/kampanyalar/tami-kart"
    desen = r"/kampanya/[a-z0-9-]+"
    bas = ["Kampanya Detayları"]
    son = ["Benzer Kampanyalar", "Tami'yi Tanıyalım"]
    tarayiciyla = True

    def oku(self, url: str, tarayici: Tarayici) -> dict:
        d = super().oku(url, tarayici)
        d["metin"] = (d["baslik"] + "\n" + d["metin"]).strip()
        return d


class Uption(Kaynak):
    kurum = "Uption"
    kok = "https://www.uption.com.tr"
    liste_adresi = "https://www.uption.com.tr/kampanyalar?tab=tab-link4"
    desen = r"/en-son-kampanyalar/[a-z0-9-]+"
    son = ["Uygulamayı İndir", "\niOS\n"]
    tarayiciyla = True


class Tkpay(Kaynak):
    kurum = "TKPAY"
    kok = "https://tkpay.com"
    liste_adresi = "https://tkpay.com/tr/all-campaigns"
    desen = r"/tr/campaign/[a-z0-9-]+"
    son = ["Süresi Dolmuş", "Benzer Kampanyalar"]

    def adresler(self, tarayici: Tarayici) -> list[str]:
        # liste JavaScript ile yükleniyor; "Daha Fazla Yükle" ile kalanlar açılıyor
        sayfa = tarayici.sayfa()
        try:
            sayfa.goto(self.liste_adresi, wait_until="domcontentloaded", timeout=60000)
            sayfa.wait_for_timeout(5000)
            for _ in range(10):
                d = sayfa.get_by_text("Daha Fazla Yükle")
                if d.count() == 0 or not d.first.is_visible():
                    break
                d.first.click()
                sayfa.wait_for_timeout(2000)
            return linkler(sayfa.content(), self.desen, self.kok)
        finally:
            sayfa.close()


KAYNAKLAR = [Papara(), Paycell(), Tami(), Uption(), Tkpay()]
