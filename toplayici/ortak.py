"""Ortak yardımcılar: sayfa indirme (nazik: tanıtıcı kimlik, bekleme, yeniden deneme), gerektiğinde tarayıcıyla açma, HTML'den düz metin."""
import html as _html
import re
import time
import urllib.request

KIMLIK = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36 SubCashKampanya/0.1"
BEKLEME = 1.0  # iki istek arası saniye: sitelere yük bindirmemek için

_son_istek = 0.0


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
                return yanit.read().decode("utf-8", "replace")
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
            try:
                self._b = self._p.chromium.launch(channel="chrome", headless=True)
            except Exception:
                self._b = self._p.chromium.launch(headless=True)
        # bazı siteler tanımadığı tarayıcı kimliğini geri çeviriyor: tarayıcıda olağan Chrome kimliği
        return self._b.new_page(locale="tr-TR", user_agent=KIMLIK.replace(" SubCashKampanya/0.1", ""))

    def icerik(self, url: str, bekle_ms: int = 2500) -> str:
        """Sayfayı açıp JavaScript'in doldurduğu son HTML. Tek bir sekme yeniden kullanılır."""
        if getattr(self, "_sekme", None) is None:
            self._sekme = self.sayfa()
        self._sekme.goto(url, wait_until="domcontentloaded", timeout=60000)
        self._sekme.wait_for_timeout(bekle_ms)
        return self._sekme.content()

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
