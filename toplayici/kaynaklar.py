"""Kurum başına bir okuyucu. Her biri kampanya sayfalarının listesini ve her sayfanın başlığını + koşul metnini verir.
Yeni kurum eklemek: aynı kalıpta bir sınıf yazıp KAYNAKLAR listesine koymak."""
import html as _html
import re

from .ayirici import MAGAZALAR, TAKMA, _latin, kucuk
from .ortak import Tarayici, arasi, baglantilar, getir, linkler, metne


def _baslik(html: str, sekmeden: bool = False) -> str:
    t = ""
    sira = [r"<h1\b[^>]*>(.*?)</h1>", r"<title>(.*?)</title>"]
    for d in (sira[::-1] if sekmeden else sira):  # h1 boşsa sekme adı
        m = re.search(d, html, re.S | re.I)
        t = re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", m.group(1)))).strip() if m else ""
        if t:
            break
    t = t.split(" | ")[0]  # "Kampanya | Kategori | Banka"
    t = re.split(r"\s+[–-]\s+(?:Paycell|Tami|TKPAY|UPTION|Papara)\b", t)[0]
    return t.strip()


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


# ---------------------------------------------------------------- bankalar
# Bankaların yüzlerce kampanyası var (çoğu market, giyim, taksit). Hepsini açmamak için ön süzgeç:
# listede bağlantının adresinde ya da yazısında abonelik izi olanlar açılır; asıl karar yine ayırıcıda.
ON_SOZ = sorted({_latin(a) for al in TAKMA.values() for a in al} | {m for ml in MAGAZALAR.values() for m in ml}
                | {"dijital", "platform", "abonelik", "uyelik", "üyelik", "muzik", "müzik", "oyun", "film", "dizi",
                   "yapay zeka", "yapay zekâ", "video", "eglence", "eğlence", "icerik", "içerik", "yayin", "yayın"})


# kısa sözcükler (tod, psn, oyun…) başka sözcüklerin içinde geçmesin ("oyuncak") diye iki yandan,
# uzunlar yalnız baştan sınırlı (Türkçe ek alabilir: "netflixte", "spotify'da")
_HARF = "a-z0-9çğıöşü"
_ON_DESEN = [re.compile(rf"(?<![{_HARF}]){re.escape(x)}" + (rf"(?![{_HARF}])" if len(x) <= 4 else "")) for x in ON_SOZ]


def aday(metin: str) -> bool:
    t = _latin(kucuk(re.sub(r"[-_/.]", " ", metin)))
    return any(d.search(t) for d in _ON_DESEN) or bool(re.search(r"(?<![a-z])max\s+(?:üyeli|uyeli|aboneli)", t))


_GENEL_SON = re.compile(r"\n(?:Benzer Kampanyalar|Diğer Kampanyalar|İlginizi Çekebilecek|İlginizi Çekebilir|İLGİNİZİ ÇEKEBİLECEK|"
                        r"Tüm Kampanyalar|Kampanyalara Dön|Son Ziyaret Edilen|Öne Çıkan Kampanyalar|Diğer Fırsatlar)")


def _madde_yogun(m: str, b: str, uzunluk: int = 6000) -> str:
    """Bitiş işareti bilinmeyen sitede asıl içerik: başlığın geçtiği yerlerden, ardından en çok madde (•) ve koşul sözcüğü
    gelen geçiş; oradan ilk genel bitiş başlığına ("Benzer Kampanyalar"…) ya da en çok `uzunluk` karaktere kadar."""
    anahtar = b[:30]
    en, en_puan = -1, -1
    i = m.find(anahtar)
    while i >= 0:
        parca = m[i:i + 3500]
        puan = parca.count("\n• ") * 3 + len(re.findall(r"(?i)kampanya|koşul|geçerli|tarih", parca))
        if puan > en_puan:
            en, en_puan = i, puan
        i = m.find(anahtar, i + len(anahtar))
    if en < 0:
        return ""
    parca = m[en:en + uzunluk]
    k = _GENEL_SON.search(parca, 150)
    return (parca[:k.start()] if k else parca).strip()


class Banka(Kaynak):
    liste_adresleri: list[str] = []   # birden çok liste sayfası (boşsa liste_adresi)
    kategori_deseni = ""              # ilk liste sayfasındaki kategori / sayfa bağlantıları da gezilir
    liste_tarayiciyla = False         # liste JavaScript ile doluyorsa
    daha_fazla = ""                   # "Daha Fazla Göster" düğmesinin yazısı (düzenli ifade)
    on_suzgec = True
    gecmis = ""                       # bitmiş dönemlerin başladığı satır; süren dönem varken oradan sonrası okunmaz
    haric = ""                        # desene uyan ama kampanya olmayan (kategori) sayfalar
    baslik_sekmeden = False           # h1 kampanya adı değil de kategori adıysa sekme adından al
    tiklama_bekleme = 1800            # "Daha Fazla" tıklamasından sonra bekleme (ms); yavaş sitelerde uzun
    liste_basligi = ""                # biten kampanya liste sayfasına yönleniyorsa o sayfanın başlığı: atlanır

    def liste_html(self, url: str, tarayici: Tarayici) -> str:
        if not self.liste_tarayiciyla:
            return getir(url)
        s = tarayici.sayfa()
        try:
            s.goto(url, wait_until="domcontentloaded", timeout=60000)
            s.wait_for_timeout(4000)
            bos = 0
            for _ in range(80 if self.daha_fazla else 0):
                d = s.get_by_text(re.compile(self.daha_fazla))
                gorunen = [i for i in range(min(d.count(), 6)) if d.nth(i).is_visible()]
                if not gorunen:
                    # düğme yükleme sırasında bir süre gizlenebiliyor: iki kez daha bekle
                    bos += 1
                    if bos > 3:
                        break
                    s.wait_for_timeout(self.tiklama_bekleme + 1500)
                    continue
                bos = 0
                # çerez bandına tıklamamak için düğmenin kendisine doğrudan tıklanır
                d.nth(gorunen[0]).evaluate("e => e.click()")
                s.wait_for_timeout(self.tiklama_bekleme)
            return s.content()
        finally:
            s.close()

    def adresler(self, tarayici: Tarayici) -> list[str]:
        listeler = list(self.liste_adresleri or [self.liste_adresi])
        hepsi: dict[str, str] = {}
        i = 0
        while i < len(listeler):
            h = self.liste_html(listeler[i], tarayici)
            if self.kategori_deseni and i == 0:
                listeler += [u for u in linkler(h, self.kategori_deseni, self.kok) if u not in listeler]
            for u, t in baglantilar(h, self.desen, self.kok).items():
                hepsi[u] = (hepsi.get(u, "") + " " + t).strip()
            i += 1
        if self.haric:
            hepsi = {u: t for u, t in hepsi.items() if not re.search(self.haric, u)}
        secilen = [u for u, t in hepsi.items() if not self.on_suzgec or aday(u.rstrip("/").rsplit("/", 1)[-1] + " " + t)]
        self.listede = len(hepsi)
        print(f"  {self.kurum}: listede {len(hepsi)} kampanya, ön süzgeçten {len(secilen)} geçti", flush=True)
        return secilen

    def oku(self, url: str, tarayici: Tarayici) -> dict:
        h = self.html(url, tarayici)
        b = _baslik(h, self.baslik_sekmeden)
        if self.liste_basligi and re.fullmatch(self.liste_basligi, b):
            return None  # kampanya kalkmış, site liste sayfasını gösteriyor
        m = metne(h)
        k = m.find("\n" + self.gecmis) if self.gecmis else -1
        if k >= 0 and "\nKampanya Bulunamadı" not in m[:k]:  # süren dönem yoksa eskisi okunur, kampanya "bitti" sayılır
            m = m[:k + 1] + self.son[0]  # aşağıdaki "en son geçiş" eski dönemi seçmesin; asıl metin yine bitiş işaretiyle kapanır
        metin = ""
        if self.bas:
            metin = arasi(m, self.bas, self.son)
        elif b and not self.son:
            metin = _madde_yogun(m, b)
        elif b:
            # Başlık sayfada birkaç kez geçer (sekme adı, menü, asıl içerik, "benzer kampanyalar").
            # Asıl içerik: ardından bir bitiş işareti gelen en son geçiş.
            anahtar = b[:30]
            i = m.rfind(anahtar)
            while i >= 0 and not metin:
                j = min([k for k in (m.find(x, i + len(anahtar)) for x in self.son) if k >= 0], default=-1)
                if j - i > 150:
                    metin = m[i:j].strip()
                i = m.rfind(anahtar, 0, i)
        if not metin:
            metin = arasi(m, None, self.son)
        if b and not metin.startswith(b[:30]):
            metin = (b + "\n" + metin).strip()
        return {"kurum": self.kurum, "url": url, "baslik": b, "metin": metin}


class Bonus(Banka):
    son = ['İLGİNİZİ ÇEKEBİLECEK DİĞER KAMPANYALAR', 'YENİLENEN BONUSFLAŞ']
    kurum = "Bonus"
    kok = "https://www.bonus.com.tr"
    liste_adresi = "https://www.bonus.com.tr/kampanyalar"
    desen = r"/kampanyalar/[a-z0-9-]+"


class Maximum(Banka):
    son = ['Maximum Özellikler\n']
    gecmis = "Geçmiş Kampanyalarımız\n"  # altında aynı kampanyanın bitmiş dönemleri, aynı başlıkla
    kurum = "Maximum"
    kok = "https://www.maximum.com.tr"
    liste_adresi = "https://www.maximum.com.tr/kampanyalar"
    haric = r"kampanyalari$"  # "Spor Kampanyaları" gibi kategori sayfaları
    baslik_sekmeden = True     # h1 çoğu zaman kategori adı
    liste_basligi = r".*Kampanyaları"  # "Bireysel Kart Kampanyaları": kalkmış kampanyanın yönlendiği liste
    desen = r"(?:https://www\.maximum\.com\.tr)?/kampanyalar/[a-z0-9-]+"


class World(Banka):
    son = ['Öne Çıkan Kampanyalar', '\nTüm Kampanyalar\n', 'WORLD DÜNYASI']
    kurum = "World"
    kok = "https://www.worldcard.com.tr"
    liste_adresi = "https://www.worldcard.com.tr/kampanyalar"
    desen = r"(?:https://www\.worldcard\.com\.tr)?/kampanyalar/[a-z0-9-]+"
    liste_tarayiciyla = True
    daha_fazla = r"^\s*Daha Fazla Göster\s*$"
    tiklama_bekleme = 4000  # GitHub sunucusunda liste geç doluyor


class Axess(Banka):
    son = ['Limit artırım talebinizi', 'Detaylı Bilgi İçin Tıklayın']
    kurum = "Axess"
    kok = "https://www.axess.com.tr"
    liste_adresi = "https://www.axess.com.tr/axess/kampanyalar"
    desen = r"/axess/kampanyalar/[a-z0-9-]+"
    liste_tarayiciyla = True
    daha_fazla = r"^\s*Daha Fazlasını Göster\s*$"


class Qnb(Banka):
    son = ['Önceki Kampanya\n', 'Tüm Kampanyalar\nSonraki', 'Ürün ve Hizmet Ücretleri']
    kurum = "QNB"
    kok = "https://www.qnbcard.com.tr"
    liste_adresi = "https://www.qnbcard.com.tr/kampanyalar"
    desen = r"/kampanyalar/[a-z0-9-]+-\d+"
    liste_tarayiciyla = True
    daha_fazla = r"^\s*Daha Fazla Göster\s*$"


class VakifBank(Banka):
    son = ['İlginizi Çekebilecek Kampanyalar', 'VakıfBank Web Siteleri']
    kurum = "VakıfBank"
    kok = "https://www.vakifkart.com.tr"
    liste_adresi = "https://www.vakifkart.com.tr/kampanyalar"
    kategori_deseni = r"/kampanyalar/sayfa/\d+"
    desen = r"/kampanyalar/[a-z0-9-]+-\d+"


class Enpara(Banka):
    son = ['Hakkımızda Enparalılar', 'Kişisel Verilerin Korunması Güvenlik']
    kurum = "Enpara"
    kok = "https://www.enpara.com"
    liste_adresi = "https://www.enpara.com/kampanyalar"
    desen = r"/?kampanyalar/[a-z0-9-]+"


class VodafonePay(Banka):
    # cüzdan: kampanya sayısı az, hepsi açılır (abonelik seçimini ayırıcı yapar)
    son = ['\nTemsilciliklerimiz\n', '\nSite Haritası\n']
    kurum = "Vodafone Pay"
    kok = "https://www.vodafonepay.com.tr"
    liste_adresi = "https://www.vodafonepay.com.tr/kampanyalar"
    kategori_deseni = r"/kampanyalar\?kategori=[a-z0-9-]+"
    desen = r"(?:https://www\.vodafonepay\.com\.tr)?/?kampanyalar/[a-z0-9-]+"
    on_suzgec = False

    def oku(self, url: str, tarayici: Tarayici) -> dict:
        k = super().oku(url, tarayici)
        m = k["metin"]
        # "Kampanya Detay" bloğu girişin aynısı (açılır kutu); "Devamını Oku" düğme yazısı
        m = re.sub(r"\nKampanya Detay\n.*?\nDevamını Oku(?=\n)", "", m, count=1, flags=re.S)
        m = re.sub(r"\nDevamını Oku(?=\n|$)", "", m)
        m = re.sub(r"\nKampanya Tarihi\n(\S+)\n-\n(\S+)", r"\nKampanya Tarihi: \1 - \2", m)
        k["metin"] = m.strip()
        return k


class KuveytTurk(Banka):
    kurum = "Kuveyt Türk"
    kok = "https://www.kuveytturk.com.tr"
    liste_adresi = "https://www.kuveytturk.com.tr/kampanyalar/kendim-icin/kart-kampanyalari"
    desen = r"/kampanyalar/kendim-icin/kart-kampanyalari/[a-z0-9-]+"
    liste_tarayiciyla = True
    daha_fazla = r"^\s*Daha Fazla Yükle\s*$"


class Fibabanka(Banka):
    kurum = "Fibabanka"
    kok = "https://www.fibabanka.com.tr"
    liste_adresi = "https://www.fibabanka.com.tr/kampanyalar"
    desen = r"/kampanyalar/[a-z0-9-]+"
    liste_tarayiciyla = True
    daha_fazla = r"^\s*Daha Fazla Göster\s*$"


class Bankkart(Banka):
    son = ['Bankkart Mobil uygulaması iOS', 'Bankkart ile ilgili merak ettiğiniz']
    kurum = "Bankkart"
    kok = "https://www.bankkart.com.tr"
    liste_adresi = "https://www.bankkart.com.tr/kampanyalar"
    kategori_deseni = r"/kampanyalar/[a-z0-9-]+"
    desen = r"/kampanyalar/[a-z0-9-]+/[a-z0-9-]+"


class Paraf(Banka):
    # Halkbank; kampanya bağlantıları JavaScript ile ve "DAHA FAZLA" düğmesiyle geliyor
    son = ['\nPAYLAŞ\n', 'İlginizi Çeke']
    kurum = "Paraf"
    kok = "https://www.paraf.com.tr"
    liste_adresi = "https://www.paraf.com.tr/tr/kampanyalar.html"
    desen = r"(?:https://www\.paraf\.com\.tr)?/tr/kampanyalar/[a-z0-9-]+/[a-z0-9-]+\.html"
    liste_tarayiciyla = True
    daha_fazla = r"^\s*DAHA FAZLA\s*$"


class Hadi(Banka):
    # TOM Bank → Hadi Katılım Bankası; kampanyalar ayrı sitede
    son = ['\nİlginizi Çekebilir\n', '\nHadi Keşfet\n']
    kurum = "Hadi"
    kok = "https://tombankhadi.com"
    liste_adresi = "https://tombankhadi.com/hadi-kazan/kampanyalar"
    desen = r"(?:https://tombankhadi\.com)?/kampanyalar/[a-z0-9-]+"
    liste_tarayiciyla = True
    daha_fazla = r"^\s*Daha fazla göster\s*$"
    on_suzgec = False  # az kampanya: hepsi açılır
    liste_basligi = r".*GEÇMİŞ KAMPANYA.*"  # bitmiş kampanyanın sayfası açık kalıyor, başlığa "(GEÇMİŞ KAMPANYA)" ekleniyor


class Getirfinans(Banka):
    son = ['\ngetirfinanslı ol\n', "\ngetirfinans'ı indir"]
    kurum = "Getirfinans"
    kok = "https://www.getirfinans.com"
    liste_adresi = "https://www.getirfinans.com/kampanyalar/"
    desen = r"(?:https://www\.getirfinans\.com)?/kampanyalar/[a-z0-9-]+/?"
    liste_tarayiciyla = True
    daha_fazla = r"^\s*daha fazla göster\s*$"
    on_suzgec = False


class Istanbulkart(Banka):
    son = ['\n• Başvuru Merkezleri\n', "\nİstanbulkart Mobil'i İndir"]
    kurum = "İstanbulkart"
    kok = "https://www.istanbulkart.istanbul"
    liste_adresi = "https://www.istanbulkart.istanbul/kampanyalar"
    desen = r"/kampanyalar/detay\?id=\d+"
    liste_tarayiciyla = True
    tarayiciyla = True
    on_suzgec = False


class DenizBank(Banka):
    # DenizBank kart kampanyaları DenizKartım sitesinde (bağlantılar göreli: "kampanyalar/…")
    son = ['İLGİNİZİ ÇEKEBİLECEK DİĞER KAMPANYALAR', '\n• DENİZBANK KART DÜNYASI']
    kurum = "DenizBank"
    kok = "https://www.denizkartim.com"
    liste_adresleri = ["https://www.denizkartim.com/kampanyalar", "https://www.denizkartim.com/denizbank-kampanyalari"]
    desen = r"/?kampanyalar/[a-z0-9-]+"
    haric = r"/kampanyalar/(?:biten-kampanyalar|denizbank-kampanyalari)$"


class Turkcell(Banka):
    # operatör: dijital servis (TV+, BiP, GAME+, lifebox) ve marka kampanyaları
    son = ['\nİlginizi Çekebilecek', '\nDiğer Kampanyalar\n', '\nKampanyaya Katılmak İçin']
    kurum = "Turkcell"
    kok = "https://www.turkcell.com.tr"
    liste_adresleri = [
        "https://www.turkcell.com.tr/kampanyalar/dijital-servis-kampanyalari",
        "https://www.turkcell.com.tr/kampanyalar/dijital-servis-kampanyalari/tv-plus",
        "https://www.turkcell.com.tr/kampanyalar/dijital-servis-kampanyalari/bip",
        "https://www.turkcell.com.tr/kampanyalar/dijital-servis-kampanyalari/game-plus",
        "https://www.turkcell.com.tr/kampanyalar/dijital-servis-kampanyalari/lifebox",
        "https://www.turkcell.com.tr/kampanyalar/marka-kampanyalari/marka-kampanyalari",
    ]
    desen = r"(?:https://www\.turkcell\.com\.tr)?/kampanyalar/(?:dijital-servis-kampanyalari|marka-kampanyalari)/[a-z0-9-]+/[a-z0-9-]+"
    liste_tarayiciyla = True
    tarayiciyla = True
    # ön süzgeç açık: marka kampanyalarından (Mavi, Flo…) yalnız abonelik izi olanlar (fizy, YouTube…) açılır; BiP elenir

    def oku(self, url: str, tarayici: Tarayici) -> dict:
        # sayfa: menü + "• Başlık Başlık" yol satırı + asıl içerik + "Son Ziyaret Edilen Kampanyalar" + menü.
        # Asıl içerik, başlığın TEK BAŞINA durduğu ilk satırdan başlar.
        h = self.html(url, tarayici)
        b = _baslik(h)
        m = metne(h)
        for s in ("\nSon Ziyaret Edilen Kampanyalar", "\nKurumsal\nHakkımızda"):
            if s in m:
                m = m[:m.index(s)]
                break
        satirlar = m.split("\n")
        bas = next((i for i, x in enumerate(satirlar) if i > 0 and x.strip() == b.strip()), 0)
        return {"kurum": self.kurum, "url": url, "baslik": b, "metin": "\n".join(satirlar[bas:]).strip()}


# --- Kalan kurumlar (2026-12-03). Bitiş işareti (son) verilmeyenlerde asıl içerik _madde_yogun ile bulunur.
class KuveytTurk2(Banka):
    kurum = "Kuveyt Türk"
    kok = "https://www.kuveytturk.com.tr"
    liste_adresi = "https://www.kuveytturk.com.tr/kampanyalar/kendim-icin/kart-kampanyalari"
    desen = r"/kampanyalar/kendim-icin/kart-kampanyalari/[a-z0-9-]+"
    liste_tarayiciyla = True
    daha_fazla = r"^\s*Daha Fazla Yükle\s*$"
    on_suzgec = False


class TurkiyeFinans(Banka):
    # Happy Card kampanyaları ayrı sitede
    kurum = "Türkiye Finans"
    kok = "https://www.happycard.com.tr"
    liste_adresi = "https://www.happycard.com.tr/Pages/Ana-Sayfa.aspx"
    desen = r"/kampanyalar/Sayfalar/[A-Za-z0-9-]+\.aspx"
    on_suzgec = False
    # site ara sertifikayı göndermiyor: urllib doğrulayamıyor, Chrome tamamlayıp açıyor
    liste_tarayiciyla = True
    tarayiciyla = True


class Albaraka(Banka):
    kurum = "Albaraka Türk"
    kok = "https://www.albaraka.com.tr"
    liste_adresi = "https://www.albaraka.com.tr/tr/kampanyalar"
    desen = r"/tr/kampanyalar/detay/[a-z0-9-]+"
    liste_tarayiciyla = True
    tarayiciyla = True
    daha_fazla = r"^\s*Daha Fazla Kampanya Göster\s*$"
    on_suzgec = False


class VakifKatilim(Banka):
    kurum = "Vakıf Katılım"
    kok = "https://www.vakifkatilim.com.tr"
    liste_adresi = "https://www.vakifkatilim.com.tr/tr/kendim-icin/kampanyalar/"
    desen = r"/tr/kendim-icin/kampanyalar/detay/[a-z0-9-]+"
    liste_tarayiciyla = True
    tarayiciyla = True
    daha_fazla = r"^\s*Daha Fazla Kampanya Gör\s*$"
    on_suzgec = False


class ZiraatKatilim(Banka):
    kurum = "Ziraat Katılım"
    kok = "https://www.ziraatkatilim.com.tr"
    liste_adresi = "https://www.ziraatkatilim.com.tr/kart-kampanyalari/ziraat-katilim-avantajli-bankkart-kampanyalari"
    desen = r"(?:https://www\.ziraatkatilim\.com\.tr)?/kart-kampanyalari/[a-z0-9-]+"
    haric = r"ziraat-katilim-avantajli-bankkart-kampanyalari$"
    liste_tarayiciyla = True
    tarayiciyla = True
    on_suzgec = False


class EmlakKatilim(Banka):
    kurum = "Emlak Katılım"
    kok = "https://www.emlakkatilim.com.tr"
    liste_adresi = "https://www.emlakkatilim.com.tr/tr/bireysel/kampanyalar"
    desen = r"(?:https://www\.emlakkatilim\.com\.tr)?/(?:tr/)?bireysel/kampanyalar/[a-z0-9-]+"
    liste_tarayiciyla = True
    tarayiciyla = True
    on_suzgec = False


class DunyaKatilim(Banka):
    kurum = "Dünya Katılım"
    kok = "https://dunyakatilim.com.tr"
    liste_adresi = "https://dunyakatilim.com.tr/kampanyalar"
    desen = r"(?:https://dunyakatilim\.com\.tr)?/kampanyalar/[A-Za-z0-9-]+"
    liste_tarayiciyla = True
    tarayiciyla = True
    on_suzgec = False


class ZiraatDinamik(Banka):
    kurum = "Ziraat Dinamik"
    kok = "https://www.ziraatdinamik.com.tr"
    liste_adresi = "https://www.ziraatdinamik.com.tr/tr/kendim-icin/kampanyalar"
    desen = r"(?:https://www\.ziraatdinamik\.com\.tr)?/tr/kendim-icin/kampanyalar/[A-Za-z0-9_-]+"
    liste_tarayiciyla = True
    tarayiciyla = True


class Hsbc(Banka):
    kurum = "HSBC"
    kok = "https://www.hsbc.com.tr"
    liste_adresi = "https://www.hsbc.com.tr/kartlar-ve-krediler/kampanyalar/guncel-kampanyalar"
    desen = r"(?:https://www\.hsbc\.com\.tr)?/kartlar-ve-krediler/kampanyalar/guncel-kampanyalar/[a-z0-9-]+"
    liste_tarayiciyla = True
    tarayiciyla = True
    on_suzgec = False


class Odeabank(Banka):
    kurum = "Odeabank"
    kok = "https://www.odeabank.com.tr"
    liste_adresi = "https://www.odeabank.com.tr/kampanyalar"
    desen = r"(?:https://www\.odeabank\.com\.tr)?/kampanyalar/[a-z0-9-]+"
    liste_tarayiciyla = True
    tarayiciyla = True
    daha_fazla = r"^\s*Daha Fazla\s*$"
    on_suzgec = False


class Sekerbank(Banka):
    kurum = "Şekerbank"
    kok = "https://www.sekerbank.com.tr"
    liste_adresi = "https://www.sekerbank.com.tr/bireysel/kampanyalar/kart-kampanyalari"
    desen = r"(?:https://www\.sekerbank\.com\.tr)?/bireysel/kampanyalar/kart-kampanyalari/[a-z0-9-]+"
    liste_tarayiciyla = True
    tarayiciyla = True
    daha_fazla = r"^\s*Daha Fazla Görüntüle\s*$"


class Anadolubank(Banka):
    kurum = "Anadolubank"
    kok = "https://www.anadolubank.com.tr"
    liste_adresi = "https://www.anadolubank.com.tr/kampanyalar"
    desen = r"(?:https://www\.anadolubank\.com\.tr)?/kampanya/[a-z0-9-]+"
    liste_tarayiciyla = True
    tarayiciyla = True


class AlternatifBank(Banka):
    kurum = "Alternatif Bank"
    kok = "https://www.alternatifbank.com.tr"
    liste_adresi = "https://www.alternatifbank.com.tr/kampanyalar"
    desen = r"(?:https://www\.alternatifbank\.com\.tr)?/kampanyalar/[a-z0-9-]+"
    liste_tarayiciyla = True
    tarayiciyla = True
    daha_fazla = r"^\s*Daha Fazlası\s*$"
    on_suzgec = False


class AhlPay(Banka):
    kurum = "AHL Pay"
    kok = "https://www.ahlpay.com.tr"
    liste_adresi = "https://www.ahlpay.com.tr/kampanyalar"
    desen = r"(?:https://www\.ahlpay\.com\.tr)?/kampanya/[a-z0-9-]+"
    liste_tarayiciyla = True
    tarayiciyla = True


class Poca(Banka):
    kurum = "Poca"
    kok = "https://www.poca.com.tr"
    liste_adresi = "https://www.poca.com.tr/kampanyalar/"
    desen = r"(?:https://www\.poca\.com\.tr)?/kampanyalar/[a-z0-9-]+/?"
    liste_tarayiciyla = True
    tarayiciyla = True
    on_suzgec = False


class TurkTelekom(Banka):
    kurum = "Türk Telekom"
    kok = "https://bireysel.turktelekom.com.tr"
    liste_adresi = "https://bireysel.turktelekom.com.tr/mobil/kampanyalar"
    desen = r"(?:https://bireysel\.turktelekom\.com\.tr)?/mobil/kampanyalar/[a-z0-9-]+"


class VodafoneHat(Banka):
    kurum = "Vodafone"
    kok = "https://www.vodafone.com.tr"
    liste_adresi = "https://www.vodafone.com.tr/kampanyalar"
    desen = r"(?:https://www\.vodafone\.com\.tr)?/kampanyalar/[a-z0-9-]+"


class AmericanExpress(Banka):
    kurum = "American Express"
    kok = "https://www.americanexpress.com.tr"
    liste_adresleri = ["https://www.americanexpress.com.tr/", "https://www.americanexpress.com.tr/kampanyalar"]
    desen = r"(?:https://www\.americanexpress\.com\.tr)?/kampanyalar/[a-z0-9-]+"
    liste_tarayiciyla = True
    tarayiciyla = True
    daha_fazla = r"^\s*Daha Fazla Göster\s*$"
    on_suzgec = False


class Hopi(Banka):
    kurum = "Hopi"
    kok = "https://hopi.com.tr"
    liste_adresi = "https://hopi.com.tr/kampanyalar"
    desen = r"(?:https://hopi\.com\.tr)?/kampanya/[a-z0-9-]+/\d+"
    liste_tarayiciyla = True
    tarayiciyla = True


class MoneyKart(Banka):
    kurum = "Money Kart"
    kok = "https://www.money.com.tr"
    liste_adresi = "https://www.money.com.tr/mc/kampanyalara-bak/tum-kampanyalar/53"
    desen = r"(?:https://www\.money\.com\.tr)?/mc/money-kampanyalari/[a-z0-9-]+/\d+"
    liste_tarayiciyla = True
    tarayiciyla = True


class Zubizu(Banka):
    kurum = "Zubizu"
    kok = "https://www.zubizu.com"
    liste_adresi = "https://www.zubizu.com/kampanyalar"
    desen = r"(?:https://www\.zubizu\.com)?/kampanyalar/[a-z0-9-]+"
    liste_tarayiciyla = True
    tarayiciyla = True


class Opet(Banka):
    kurum = "Opet"
    kok = "https://www.opet.com.tr"
    liste_adresi = "https://www.opet.com.tr/kampanyalar"
    desen = r"(?:https://www\.opet\.com\.tr)?/kampanyalar/[A-Za-z0-9-]+"
    liste_tarayiciyla = True
    tarayiciyla = True
    daha_fazla = r"^\s*Daha Fazla Göster\s*$"


class Shell(Banka):
    kurum = "Shell"
    kok = "https://www.shell.com.tr"
    liste_adresi = "https://www.shell.com.tr/suruculer/shellden-avantajli-kampanyalar.html"
    desen = r"(?:https://www\.shell\.com\.tr)?/suruculer/shellden-avantajli-kampanyalar/[a-z0-9-]+\.html"
    liste_tarayiciyla = True
    tarayiciyla = True


class PetrolOfisi(Banka):
    kurum = "Petrol Ofisi"
    kok = "https://www.petrolofisi.com.tr"
    liste_adresi = "https://www.petrolofisi.com.tr/kampanyalar"
    desen = r"(?:https://www\.petrolofisi\.com\.tr)?/kampanyalar/[a-z0-9-]+"
    haric = r"/kampanyalar/biten-kampanyalar$"
    liste_tarayiciyla = True
    tarayiciyla = True


class TrendyolPlus(Kaynak):
    # Trendyol Plus üyelerine verilen abonelik avantajları; Trendyol'un sayfası JavaScript'le doluyor ve koşul yazmıyor,
    # koşullar avantajı veren servisin kendi sayfasında (Spotify'ın Trendyol Plus teklif sayfası)
    kurum = "Trendyol Plus"
    kok = "https://www.spotify.com"
    sayfalar = {"https://www.spotify.com/tr-tr/ppt/trendyol-plus": "Trendyol Plus üyelerine Spotify Premium ilk dört ay ücretsiz"}
    tarayiciyla = True
    son = ["\nNeden Premium?", "\nŞirket\n"]

    def adresler(self, tarayici: Tarayici) -> list[str]:
        self.listede = len(self.sayfalar)
        return list(self.sayfalar)

    def oku(self, url: str, tarayici: Tarayici) -> dict:
        m = metne(self.html(url, tarayici))
        b = self.sayfalar[url]
        i = m.find("Spotify Premium'u edin")
        return {"kurum": self.kurum, "url": url, "baslik": b, "metin": (b + "\n" + arasi(m[max(i, 0):], None, self.son)).strip()}


class Pep(Banka):
    son = ['\nPaylaş\n', 'Diğer Aktif Kampanyalar']
    kurum = "Pep"
    kok = "https://www.peple.com.tr"
    liste_adresi = "https://www.peple.com.tr/kampanyalar/"
    kategori_deseni = r"https://www\.peple\.com\.tr/kampanya-kategorisi/[a-z0-9-]+/"
    desen = r"https://www\.peple\.com\.tr/kampanya/[a-z0-9-]+/?"
    liste_tarayiciyla = True
    tarayiciyla = True


class OnDijital(Banka):
    son = ['\nDetaylı Bilgi\n', 'ON İletişim Merkezi']
    kurum = "ON Dijital"
    kok = "https://on.com.tr"
    liste_adresi = "https://on.com.tr/kampanyalar"
    desen = r"/kampanyalar/[a-z0-9-]+"
    liste_tarayiciyla = True
    tarayiciyla = True


class Iyzico(Banka):
    son = ['Benzer Kampanyalar', 'Diğer Kampanyalar']
    kurum = "iyzico"
    kok = "https://www.iyzico.com"
    liste_adresi = "https://www.iyzico.com/kendim-icin-kampanyalar"
    desen = r"/?kendim-icin-kampanyalar/[a-z0-9-]+"
    liste_tarayiciyla = True
    tarayiciyla = True


class Pokus(Banka):
    son = ['Diğer Kampanyalar', 'Hakkımızda\n']
    kurum = "Pokus"
    kok = "https://pokus.com.tr"
    liste_adresi = "https://pokus.com.tr/tum-kampanyalar"
    liste_tarayiciyla = True
    tarayiciyla = True

    def adresler(self, tarayici: Tarayici) -> list[str]:
        # kartlar kök dizine göre göreli bağlantı (href="kampanya-adi"); yazısı kartın içinde
        h = self.liste_html(self.liste_adresi, tarayici)
        hepsi = {self.kok + "/" + u: re.sub(r"<[^>]+>", " ", t) for u, t in
                 re.findall(r'<a href="([a-z0-9-]+)" class="comp-micro-layout-20[^"]*">(.*?)</a>', h, re.S)}
        secilen = [u for u, t in hepsi.items() if aday(u.rsplit("/", 1)[-1] + " " + _html.unescape(t))]
        self.listede = len(hepsi)
        print(f"  {self.kurum}: listede {len(hepsi)} kampanya, ön süzgeçten {len(secilen)} geçti", flush=True)
        return secilen


class HayatFinans(Banka):
    son = ['Biz Kart ile Banka Sizsiniz', 'Size Nasıl Yardımcı Olabiliriz']
    kurum = "Hayat Finans"
    kok = "https://hayatfinans.com.tr"
    liste_adresi = "https://hayatfinans.com.tr/kampanyalar"
    desen = r"(?:https://(?:www\.)?hayatfinans\.com\.tr)?/kampanyalar/[a-z0-9-]+"
    liste_tarayiciyla = True
    tarayiciyla = True


class CepteTeb(Banka):
    son = ['Diğer Kampanyalar', 'Benzer Kampanyalar']
    kurum = "TEB"
    kok = "https://www.cepteteb.com.tr"
    liste_adresi = "https://www.cepteteb.com.tr/kampanyalar"
    desen = r"/kampanyalar/cepteteb-kampanyalari/[a-z0-9-]+"
    liste_tarayiciyla = True
    tarayiciyla = True


class Teb(Banka):
    son = ['Diğer Kampanyalar', 'Benzer Kampanyalar']
    kurum = "TEB"
    kok = "https://www.teb.com.tr"
    liste_adresi = "https://www.teb.com.tr/sizin-icin/kampanyalar/"
    desen = r"/sizin-icin/[a-z0-9-]+-kampanyasi/?"
    liste_tarayiciyla = True
    tarayiciyla = True


class Nkolay(Banka):
    kurum = "N Kolay"
    son = ["© 20"]
    kok = "https://www.nkolay.com"
    liste_adresi = "https://www.nkolay.com/kampanyalar"
    desen = r"(?:https://www\.nkolay\.com)?/kampanyalar/[a-z0-9-]+"


# sahibinin istediği kurumlar (Vodafone Pay: bilgisayardaki güvenlik yazılımı siteyi "kimlik avı" diye engelliyor, eklenmedi).
# Kuveyt Türk, Fibabanka, Paraf sınıfları duruyor ama listede değil.


class Hayhay(Banka):
    kurum = "Hayhay"
    kok = "https://www.hayhay.com"
    liste_adresi = "https://www.hayhay.com/kampanyalar"   # eski hayhay.com.tr artık açılmıyor
    desen = r"(?:https://www\.hayhay\.com)?/kampanyalar/[a-z0-9-]+"
    bas = ["Anasayfa\nKampanyalar\n"]
    son = ["\nİyi Hissetme Ekonomisi"]


class Pazarama(Banka):
    # Pazarama Plus üyelerine verilen avantajlar (ör. "Yeni Plus'lılara TV+ Premium hediye"); bağlantılar ana sayfada
    kurum = "Pazarama"
    kok = "https://www.pazarama.com"
    liste_adresi = "https://www.pazarama.com/"
    desen = r"(?:https://www\.pazarama\.com)?/(?:pazarama-plus/kampanya/detay|kampanya)/[a-z0-9-]+"
    on_suzgec = False   # birkaç bağlantı; adında "tvplus" gibi yazımlar ön süzgeçten kaçmasın
    bas = ["Plus Kampanyalarım\n", "Anasayfa\n"]
    son = ["\nPlus'a Üye Ol", "\nGüvenli Alışveriş"]

    def oku(self, url: str, tarayici: Tarayici) -> dict:
        # sayfanın h1'i ve sekme adı yalnız "Pazarama": kampanyanın adı içerikteki ilk satır
        d = super().oku(url, tarayici)
        if d and d["baslik"] in ("", "Pazarama"):
            satirlar = [x.strip("• ").strip() for x in d["metin"].split("\n") if x.strip() not in ("", "Pazarama", "Plus Kampanyalarım", "Anasayfa")]
            if satirlar:
                d["baslik"] = satirlar[0]
        return d


class Chippin(Kaynak):
    # liste sayfası Next.js: kampanyaların hepsi (adı, koşul metni, bitişi) sayfanın içindeki __NEXT_DATA__ verisinde;
    # ayrı ayrıntı sayfası yok, kaynak bağlantısı liste sayfası
    kurum = "Chippin"
    kok = "https://www.chippin.com"
    liste_adresi = "https://www.chippin.com/kampanyalar"

    def adresler(self, tarayici: Tarayici) -> list[str]:
        import json
        h = getir(self.liste_adresi)
        m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', h, re.S)
        kampanyalar = json.loads(m.group(1))["props"]["pageProps"]["campaigns"] if m else []
        self._k = {f"{self.liste_adresi}#{c['id']}": c for c in kampanyalar}
        self.listede = len(self._k)
        secilen = [u for u, c in self._k.items() if aday(c.get("webName", "") + " " + c.get("webDescription", "")[:400])]
        print(f"  {self.kurum}: listede {len(self._k)} kampanya, ön süzgeçten {len(secilen)} geçti", flush=True)
        return secilen

    def oku(self, url: str, tarayici: Tarayici) -> dict:
        c = self._k[url]
        ad = c.get("webName", "").strip()
        bitis = (c.get("campaignEndDate") or "")[:10]
        metin = ad + "\n" + c.get("webDescription", "") + (f"\nSon katılım tarihi: {bitis}" if bitis else "")
        return {"kurum": self.kurum, "url": url, "baslik": ad, "metin": metin.strip(),
                # the banners are on the asset server (on www.chippin.com they gave 404)
                "gorsel": ("https://asset.chippin.com" + c["webBanner"]) if c.get("webBanner") else None}


class TekSayfa(Kaynak):
    """Kampanyaların ayrı sayfası olmayan site: hepsi tek sayfada, bölüm bölüm. Her bölüm bir kampanya; kaynak = sayfa#bölüm."""

    def bolumler(self, m: str) -> list[tuple[str, str]]:
        raise NotImplementedError

    def adresler(self, tarayici: Tarayici) -> list[str]:
        m = metne(self.html(self.liste_adresi, tarayici))
        self._b = {}
        for baslik, govde in self.bolumler(m):
            parca = re.sub(r"[^a-z0-9]+", "-", _latin(kucuk(baslik)).translate(str.maketrans("çğöşü", "cgosu"))).strip("-")[:60]
            self._b[f"{self.liste_adresi}#{parca}"] = (baslik, govde)
        self.listede = len(self._b)
        secilen = [u for u, (b, g) in self._b.items() if aday(b + " " + g[:400])]
        print(f"  {self.kurum}: sayfada {len(self._b)} kampanya, ön süzgeçten {len(secilen)} geçti", flush=True)
        return secilen

    def oku(self, url: str, tarayici: Tarayici) -> dict:
        b, g = self._b[url]
        return {"kurum": self.kurum, "url": url, "baslik": b, "metin": (b + "\n" + g).strip(), "gorsel": None}


class Passo(TekSayfa):
    # bütün kampanya koşulları tek sayfada, her biri "… Kampanya Koşulları" başlığıyla; sayfa JavaScript'le doluyor
    kurum = "Passo"
    kok = "https://www.passo.com.tr"
    liste_adresi = "https://www.passo.com.tr/tr/kampanyalar"
    tarayiciyla = True

    def bolumler(self, m: str) -> list[tuple[str, str]]:
        parcalar = re.split(r"\n([^\n]{3,140}?Kampanya(?:sı)? Koşulları)\n", "\n" + m)
        return [(re.sub(r"\s*Kampanya(?:sı)? Koşulları$", "", parcalar[i]).strip(), parcalar[i + 1][:6000])
                for i in range(1, len(parcalar) - 1, 2)]


class Rubikpara(TekSayfa):
    # cüzdanın anında iade verdiği markalar tek listede ("English Home'da %8 Anında Cashback"); ayrıntı sayfası yok
    kurum = "Rubikpara"
    kok = "https://www.rubikpara.com"
    liste_adresi = "https://www.rubikpara.com/kampanyalar"

    def bolumler(self, m: str) -> list[tuple[str, str]]:
        satirlar = dict.fromkeys(s.strip() for s in re.findall(r"(?m)^(.{2,80}?%\s?[\d,]+.{0,20}Cashback)\s*$", m))
        return [(s, "Rubikpara Cüzdan ile ödemede " + s + ".") for s in satirlar]


BANKALAR = [Bonus(), Maximum(), World(), Axess(), Qnb(), VakifBank(), Enpara(), Bankkart(),
            Pep(), OnDijital(), Iyzico(), Pokus(), HayatFinans(), CepteTeb(), Teb(), Nkolay(),
            Hadi(), Getirfinans(), Istanbulkart(), Paraf(), DenizBank(), Turkcell(), TrendyolPlus(),
            KuveytTurk2(), TurkiyeFinans(), Albaraka(), VakifKatilim(), ZiraatKatilim(), EmlakKatilim(), DunyaKatilim(),
            ZiraatDinamik(), Hsbc(), Odeabank(), Sekerbank(), Anadolubank(), AlternatifBank(), AhlPay(), Poca(), TurkTelekom(),
            VodafoneHat(), AmericanExpress(), Hopi(), MoneyKart(), Zubizu(), Opet(), Shell(), PetrolOfisi(),
            Hayhay(), Pazarama(), Chippin(), Passo(), Rubikpara()]
KAYNAKLAR = [Papara(), Paycell(), Tami(), Uption(), Tkpay(), VodafonePay()] + BANKALAR
