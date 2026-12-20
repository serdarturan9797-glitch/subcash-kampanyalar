"""Ortak yardımcılar: sayfa indirme (nazik: tanıtıcı kimlik, bekleme, yeniden deneme), gerektiğinde tarayıcıyla açma, HTML'den düz metin."""
import html as _html
import os
import re
import time
import urllib.parse
import urllib.request

KIMLIK = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36 SubCashKampanya/0.1"
BEKLEME = 1.0  # iki istek arası saniye: sitelere yük bindirmemek için

_son_istek = 0.0

# bu toplamada okunan sayfaların HTML'i, adresiyle (kampanyanın resmi için); topla her kampanyadan önce boşaltır
SAYFALAR: dict[str, str] = {}


def getir(url: str, deneme: int = 4) -> str:
    """Sayfanın HTML'i. Hata olursa birkaç kez dener, olmazsa hatayı yükseltir."""
    global _son_istek
    for n in range(deneme):
        bekle = BEKLEME - (time.time() - _son_istek)
        if bekle > 0:
            time.sleep(bekle)
        try:
            istek = urllib.request.Request(url, headers={"User-Agent": KIMLIK, "Accept-Language": "tr-TR,tr;q=0.9"})
            with urllib.request.urlopen(istek, timeout=40) as yanit:
                _son_istek = time.time()
                metin = yanit.read().decode("utf-8", "replace")
                SAYFALAR[url] = metin
                return metin
        except Exception:
            _son_istek = time.time()
            if n == deneme - 1:
                raise
            time.sleep(6 * (n + 1))  # bazı siteler (Maximum) çok istekte bağlantıyı bir süre kesiyor
    return ""


class Tarayici:
    """JavaScript isteyen liste sayfaları için gizli Chrome (Playwright). Yalnız gerektiğinde açılır."""

    def __init__(self):
        self._p = None
        self._b = None

    def sayfa(self):
        if self._b is None:
            from playwright.sync_api import sync_playwright
            self._p = sync_playwright().start()
            # TARAYICI_PENCERE=1 (aylık fiyat görevi, sahibinin bilgisayarı): bazı siteler (Max, Canva...) gizli tarayıcıya sayfayı
            # göstermiyor; ekran dışında açılan olağan bir pencere görüyor. GitHub'da ekran yok: orada hep gizli.
            pencere = os.environ.get("TARAYICI_PENCERE") == "1"
            ayar = {"headless": not pencere, "args": ["--window-position=-2400,0", "--window-size=1300,900"] if pencere else []}
            try:
                self._b = self._p.chromium.launch(channel="chrome", **ayar)
            except Exception:
                self._b = self._p.chromium.launch(**ayar)
        # bazı siteler tanımadığı tarayıcı kimliğini geri çeviriyor: tarayıcıda olağan Chrome kimliği
        return self._b.new_page(locale="tr-TR", user_agent=KIMLIK.replace(" SubCashKampanya/0.1", ""))

    def icerik(self, url: str, bekle_ms: int = 2500) -> str:
        """Sayfayı açıp JavaScript'in doldurduğu son HTML. Tek bir sekme yeniden kullanılır."""
        if getattr(self, "_sekme", None) is None:
            self._sekme = self.sayfa()
        self._sekme.goto(url, wait_until="domcontentloaded", timeout=60000)
        self._sekme.wait_for_timeout(bekle_ms)
        h = self._sekme.content()
        SAYFALAR[url] = h
        return h

    def kapat(self):
        if self._b is not None:
            self._b.close()
            self._p.stop()
            self._b = None


_SIL = re.compile(r"<(script|style|noscript|svg|template|iframe)\b.*?</\1>", re.S | re.I)
_SATIR = re.compile(r"<\s*(br|/p|/div|/li|/h[1-6]|/tr|/section|/article|/ul|/ol|p|div|h[1-6]|tr|section|article)\b[^>]*>", re.I)


def metne(html: str) -> str:
    """HTML'den okunur metin: madde işaretleri "• ", bloklar ayrı satır, boş ve tekrarlayan satırlar atılmış."""
    h = _SIL.sub(" ", html)
    h = re.sub(r"<!--.*?-->", " ", h, flags=re.S)
    h = re.sub(r"<\s*li\b[^>]*>", "\n• ", h, flags=re.I)
    h = _SATIR.sub("\n", h)
    h = re.sub(r"<[^>]+>", " ", h)
    h = _html.unescape(h).replace(" ", " ").replace("​", "")
    satirlar = []
    for s in h.split("\n"):
        s = re.sub(r"[ \t\r\f\v]+", " ", s).strip()
        if not s or s == "•":
            continue
        if satirlar and satirlar[-1] == s:
            continue
        satirlar.append(s)
    return "\n".join(satirlar)


def arasi(metin: str, bas: list[str] | None = None, son: list[str] | None = None) -> str:
    """Metnin [ilk bulunan başlangıç, ilk bulunan bitiş) arası; bulunamayan uç olduğu gibi kalır."""
    i = 0
    for b in bas or []:
        k = metin.find(b)
        if k >= 0:
            i = k
            break
    j = len(metin)
    for s in son or []:
        k = metin.find(s, i + 1)
        if 0 <= k < j:
            j = k
    return metin[i:j].strip()


def linkler(html: str, desen: str, kok: str) -> list[str]:
    """HTML'deki, desene uyan bağlantılar (tam adres, sırası korunmuş, tekrarsız)."""
    gorulen, sonuc = set(), []
    for m in re.finditer(r'href="(' + desen + r')"', html):
        u = m.group(1)
        if not u.startswith("http"):
            u = kok.rstrip("/") + "/" + u.lstrip("/")
        if u not in gorulen:
            gorulen.add(u)
            sonuc.append(u)
    return sonuc


def baglantilar(html: str, desen: str, kok: str) -> dict[str, str]:
    """Desene uyan bağlantılar ve görünen yazıları (aynı adrese giden bütün bağlantıların yazısı birleşik).
    Ön süzgeç için: kampanyanın kartındaki başlık çoğu zaman bağlantının içindedir."""
    sonuc: dict[str, str] = {}
    for m in re.finditer(r'<a\s([^>]*)>(.*?)</a>', html, re.S | re.I):
        h = re.search(r'href="\s*(' + desen + r')(?:[?#][^"]*)?\s*"', m.group(1))  # Vodafone: adresin sonunda boşluk
        if not h:
            continue
        u = h.group(1)
        if not u.startswith("http"):
            u = kok.rstrip("/") + "/" + u.lstrip("/")
        ek = " ".join(re.findall(r'(?:title|aria-label|alt)="([^"]*)"', m.group(0)))
        yazi = _html.unescape(re.sub(r"<[^>]+>", " ", m.group(2)) + " " + ek)
        sonuc[u] = (sonuc.get(u, "") + " " + re.sub(r"\s+", " ", yazi)).strip()
    return sonuc


# --- kampanyanın resmi (yalnız ADRESİ; resim GitHub'a konmaz, uygulama kurumun sitesinden indirir)
_OG = [
    re.compile(r"""<meta[^>]+(?:property|name)=["'](?:og:image|twitter:image)(?::src)?["'][^>]*content=["']([^"']+)""", re.I),
    re.compile(r"""<meta[^>]+content=["']([^"']+)["'][^>]*(?:property|name)=["'](?:og:image|twitter:image)""", re.I),
]
# her sayfada aynı olan genel resimler (logo, paylaşım görseli): kampanya resmi sayılmaz
GENEL = re.compile(r"logo|favicon|og-default|og-image|share|social|qr|^/banner\.png$|^/$", re.I)
# paylaşım resmi vermeyen (ya da genel logo veren) sitelerde sayfadaki kampanya resminin yeri; 1. grup = adres
DESEN = {
    "QNB": r"""["'](/medium/Campaign-DetailImage-\d+\.vsf)""",
    "Enpara": r"""["']((?:https://www\.enpara\.com)?/images/default-source/kampanyalar/[^"']+)""",
    "Vodafone Pay": r"""["'](https://cms\.vodafone\.com\.tr/static/vpay/img/content/[^"']+)""",
    "Hayat Finans": r"""["'](https://hayatfinans\.com\.tr/getmedia/[^"']+-\d+x\d+)["']""",
    "TEB": r"""["']([^"']*/Content/img/[^"']*DETAY[^"']*)""",
    "N Kolay": r"""(https(?:%3A|:)(?:%2F%2F|//)cdn\.nkolay\.com(?:%2F|/)Photos(?:%2F|/)[^"'&]+)""",
    "İstanbulkart": r"""["'](https://media\.istanbulkart\.istanbul/[^"']+)""",
    "Ziraat Dinamik": r"""["']([^"']*/SiteAssets/compaigns/[^"']+)""",
    "Vakıf Katılım": r"""["']([^"']*/documents/Kampanyalar/[^"']+)""",
    # VakıfBank: the page's og:image is an old address that gives 404; the campaign's own picture is on its image server (the first one)
    "VakıfBank": r"""["'](https://kampanyaimages\.vakifbank\.com\.tr/[^"']+)""",
    "Türk Telekom": r"""["']([^"']*/kampanyalar/PublishingImages/kampanya/[^"']+)""",
}


def gorsel(html: str, url: str, kurum: str = "") -> str | None:
    """Kampanya sayfasının resminin tam adresi (https); bulunamazsa ya da genel bir logoysa None."""
    adaylar = []
    d = DESEN.get(kurum)
    if d:
        adaylar += [m.group(1) for m in re.finditer(d, html)]  # ilk uygun olan (QR, logo atlanır)
    adaylar += [m.group(1) for r in _OG for m in [r.search(html)] if m]
    for a in adaylar:
        a = _html.unescape(a.strip())
        if "%2F" in a and "://" not in a:
            a = urllib.parse.unquote(a)
        a = re.sub(r"\s+\d+(?:\.\d+)?[xw](?:\s*,.*)?$", "", a)  # srcset: "a.jpg 1x, a@2x.jpg 2x" -> ilk adres
        a = urllib.parse.quote(urllib.parse.urljoin(url, a), safe=":/?&=%#+,;@~!$'()*[]")  # Türkçe harf, boşluk
        if a.startswith("http://"):
            a = "https://" + a[7:]
        yol = urllib.parse.urlparse(a)
        if yol.scheme == "https" and yol.netloc and not GENEL.search(yol.path or "/"):
            return a
    return None
