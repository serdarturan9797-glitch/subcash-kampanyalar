"""App Store TR ve Google Play TR sayfalarından abonelik fiyatları.

App Store: "Uygulama İçi Satın Alımlar" listesindeki her satır (ad, fiyat). Dönem yazmaz; addan ya da fiyat oranından çıkarılır,
çıkarılamazsa None kalır (tahmin edilmez).
Google Play: genel sayfada yalnız "Öğe başına en az - en çok" aralığı vardır; paket fiyatı YOKTUR. Aralık yalnız sağlama için kullanılır.
Bütün fiyatlar kuruş (int).
"""
import html as _html
import json
import re

TL = re.compile(r"(?:₺|TRY)\s?(\d[\d.,]*\d|\d)|(\d[\d.,]*\d|\d)\s?(?:TL\b|₺|TRY\b)")


def kurus(yazi: str) -> int | None:
    """'2.599,99' → 259999, '1,299.00' → 129900, '60' → 6000. Okunamazsa None."""
    s = yazi.strip().replace("\u200b", "").replace("\xa0", "")
    if not re.fullmatch(r"\d[\d.,]*", s):
        return None
    m = re.search(r"[.,](\d{1,2})$", s)
    tam, ondalik = (s[: m.start()], m.group(1).ljust(2, "0")) if m else (s, "00")
    tam = re.sub(r"[.,]", "", tam)
    return int(tam) * 100 + int(ondalik) if tam else None


def tl_bul(yazi: str) -> list[int]:
    """Yazıdaki TL fiyatları, sırasıyla. Başka para birimi alınmaz."""
    return [k for a, b in TL.findall(yazi.replace("\u200b", "")) if (k := kurus((a or b).rstrip(".,"))) is not None]


_SATIR = re.compile(r'<div class="text-pair[^"]*">\s*<span[^>]*>(.*?)</span>\s*<span[^>]*>(.*?)</span>', re.S)


def app_store(sayfa: str) -> list[tuple[str, int]]:
    """(ad, kuruş) satırları; TL olmayan satır atlanır, aynı satır bir kez."""
    cikti = []
    for ad, fiyat in _SATIR.findall(sayfa):
        ad = re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", "", ad))).strip()
        f = tl_bul(_html.unescape(re.sub(r"<[^>]+>", "", fiyat)))
        if ad and len(f) == 1 and (ad, f[0]) not in cikti:
            cikti.append((ad, f[0]))
    return cikti


def google_play(sayfa: str, paket: str) -> tuple[int, int] | None:
    """Uygulamanın KENDİ "Öğe başına" aralığı (sayfadaki benzer uygulamalarınki değil). Yoksa None."""
    m = re.search(r"AF_initDataCallback\(\{key: 'ds:5'.*?data:(\[.*?\]), sideChannel", sayfa, re.S)
    if not m:
        return None
    try:
        v = json.loads(m.group(1))[1][2]
        if v[77][0] != paket:
            return None
        yazi = v[19][0]
    except (IndexError, TypeError, KeyError, ValueError):
        return None
    f = tl_bul(yazi or "")
    return (min(f), max(f)) if f else None


def yayinci(sayfa: str) -> str | None:
    """Mağaza sayfasındaki uygulamanın yayıncısı (App Store ve Google Play). Okunamazsa None."""
    m = re.search(r'"author":\s*\{[^{}]*?"name":\s*"((?:[^"\\]|\\.)*)"', sayfa)
    if m:
        return json.loads('"' + m.group(1) + '"').strip()
    m = re.search(r'href="/store/apps/dev(?:eloper)?\?id=[^"]*"[^>]*>(?:<span>)?(.*?)<', sayfa, re.S)
    return _html.unescape(m.group(1)).strip() if m else None


def ayni_yayinci(beklenen: str, okunan: str) -> bool:
    """Büyük-küçük harf, noktalama ve "Inc." gibi ekler sayılmaz."""
    def sade(s):
        s = re.sub(r"[^\w ]", " ", s.replace("İ", "i").replace("I", "i").lower().replace("ı", "i"))
        return [w for w in s.split() if w not in {"inc", "llc", "ltd", "limited", "gmbh", "corp", "corporation", "co", "incorporated"}]
    return sade(beklenen) == sade(okunan)


_YIL = re.compile(r"year|annual|yıllık|yillik|12[\s-]*(?:month|ay\b)|(?:1|one)[\s-]*(?:yr\b|yıl)|\byıl\b", re.I)
_HAFTA = re.compile(r"week|hafta|\b7[\s-]*(?:day|gün)", re.I)
_DIGER = re.compile(r"\b(?:2|3|6|24|36|two|three|six)[\s-]*(?:month|ay\b|year|yıl)|quarter|lifetime|ömür|one[\s-]*time|semi", re.I)
_AY = re.compile(r"month|aylık|aylik|\b(?:1|bir)[\s-]*ay\b|\b30[\s-]*(?:day|gün)", re.I)


def donem_addan(ad: str) -> str | None:
    """month / year / week; 'diger' = katalogda karşılığı olmayan süre; None = adı söylemiyor."""
    if _DIGER.search(ad):
        return "diger"
    if _YIL.search(ad):
        return "year"
    if _HAFTA.search(ad):
        return "week"
    if _AY.search(ad):
        return "month"
    return None
