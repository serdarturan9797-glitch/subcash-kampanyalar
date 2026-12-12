"""2. aşama: ham kampanya metinlerinden (1) abonelikle ilgili olanları seçer, (2) koşulları alanlara ayırır.
Yalnız kurallarla çalışır (yapay zekâ yok). Emin olunamayan her alan "kontrol" listesine yazılır; hiçbir değer uydurulmaz."""
import collections
import datetime
import json
import math
import re
import urllib.request
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent

AYLAR = {"ocak": 1, "şubat": 2, "mart": 3, "nisan": 4, "mayıs": 5, "haziran": 6, "temmuz": 7, "ağustos": 8,
         "eylül": 9, "ekim": 10, "kasım": 11, "aralık": 12}
AY = "(" + "|".join(AYLAR) + ")"
SAYI = r"(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?)"
HARF = "a-z0-9çğıöşü"

# katalog kimliği -> metinde geçebilecek adlar (uzundan kısaya denenir). Katalogda olmayanlar adıyla kalır.
TAKMA = {
    "Netflix": ["netflix"],
    "Amazon Prime": ["amazon prime video", "amazon prime", "prime video"],
    "YouTube Music": ["youtube music"],
    "YouTube Premium": ["youtube premium", "youtube"],
    "Spotify": ["spotify"], "Apple Music": ["apple music"], "Deezer": ["deezer"], "Fizy": ["fizy"], "Storytel": ["storytel"],
    "Disney+": ["disney+", "disney plus", "disney"],
    "Max": ["hbo max", "hbomax", "blutv"],  # yalın "Max" aşağıda: yalnız "Max üyeliği / aboneliği / paketi" gibi ("iPhone Pro Max" değil)
    "TV+": ["tv+", "tv plus", "tvplus"],
    "tabii": ["tabii"], "TOD": ["tod tv", "tod"], "Exxen": ["exxen"], "MUBI": ["mubi"], "S Sport+": ["s sport"],
    "GAİN": ["gain"], "Shahid": ["shahid"], "Muud": ["muud"],
    "D-Smart": ["d-smart go", "dsmart go", "d smart go", "d-smart", "dsmart", "d smart"],
    "Tivibu": ["tivibu go", "tivibu"],
    "beIN CONNECT": ["bein connect", "beinconnect"], "Digiturk": ["digiturk"], "Theatre Clix": ["theatre clix"],
    "Apple TV+": ["apple tv"],
    "ChatGPT": ["chatgpt", "openai"],
    "Claude": ["claude"], "Gemini": ["gemini"], "Google One": ["google one"], "Perplexity": ["perplexity"],
    "Google Workspace": ["google workspace"], "Google Drive": ["google drive"],
    "Midjourney": ["midjourney"], "Canva": ["canva"], "CapCut": ["capcut"], "Runway": ["runway"], "VEED": ["veed"],
    "GitHub Copilot": ["github copilot"], "Microsoft Copilot": ["microsoft copilot", "copilot"],
    "Suno": ["suno"], "ElevenLabs": ["elevenlabs"], "Cursor": ["cursor"], "Higgsfield": ["higgsfield"], "Manus": ["manus"],
    "Microsoft 365": ["microsoft 365", "office 365"],
    "Steam": ["steam"], "Epic Games": ["epic games"], "PlayStation": ["playstation", "psn"],
    "Xbox Game Pass": ["xbox game pass", "game pass", "xbox"],
    "Nintendo Switch Online": ["nintendo"], "Ubisoft+": ["ubisoft"], "Roblox Premium": ["roblox"],
    "Discord Nitro": ["discord"], "Apple Arcade": ["apple arcade"], "iCloud+": ["icloud"], "Apple One": ["apple one"],
    "Instagram": ["instagram"], "X Premium": ["x premium"], "LinkedIn Premium": ["linkedin premium"],
    "Telegram Premium": ["telegram premium"], "Snapchat+": ["snapchat"],
    "Trendyol Plus": ["trendyol plus"], "Hepsiburada": ["hepsiburada premium"], "Yemeksepeti Pro": ["yemeksepeti pro"],
    "Uber One": ["uber one"], "Lifebox": ["lifebox"],
    "Riot Games": ["riot games"], "PUBG Mobile": ["pubg"], "Frink": ["frink"],
    "GeForce NOW": ["geforce now"], "iTunes": ["itunes"],
}
# Uygulamanın eş ad sözlüğünün kopyası (SubCash CashbackCatalog.aliases): toplayıcının yazdığı servis adı uygulamada bu kimliğe gider.
UYGULAMA_ESADLARI = {
    "hbo max": "Max", "max / hbo max": "Max", "blutv": "Max", "google gemini": "Gemini",
    "digiturk": "TOD", "digiturk / bein connect": "TOD", "bein connect": "TOD", "tod tv": "TOD",
    "gain": "GAİN", "youtube": "YouTube Premium", "google one": "Gemini",
    "prime video": "Amazon Prime", "amazon prime video": "Amazon Prime", "amazon prime": "Amazon Prime",
    "tivibu go": "Tivibu", "youtube premium": "YouTube Premium", "youtube music premium": "YouTube Music",
}


def uygulamada_olmayanlar(kampanyalar: list[dict]) -> dict[str, list[str]]:
    """Sahibinin isteği (madde 7): her çalışmada, kampanyaların servis adlarından uygulamanın kataloğunda (veri/servisler.json)
    karşılığı olmayanlar: ad → o adı taşıyan kampanyalar. Rapor ve çalışma çıktısı bunu yazar; uygulamaya servis ya da eş ad
    eklemek gerekir."""
    yol = KOK / "veri" / "servisler.json"
    if not yol.is_file():
        return {}
    veri = json.loads(yol.read_text(encoding="utf-8"))
    # katalog dosyası eskiden düz listeydi; şimdi {"surum", "olusturma", "servisler": [...]}
    katalog = {s["id"] for s in (veri["servisler"] if isinstance(veri, dict) else veri)}
    out: dict[str, list[str]] = collections.defaultdict(list)
    for k in kampanyalar:
        for s in k["servisler"]:
            if UYGULAMA_ESADLARI.get(s.strip().lower(), s.strip()) not in katalog:
                out[s].append(k["id"])
    return dict(sorted(out.items()))


MAGAZALAR = {"app_store":["app store", "apple store"], "google_play": ["google play", "play store"]}
# başlıkta geçmesi yeten genel sözcükler; metnin içinde geçmesi ise yalnız GUCLU olanlar için yeter ("üyelik" her yerde geçebilir)
GENEL = ["oyun keyfi", "oyun harcama", "oyun platform", "dijital platform", "dijital üyelik", "dijital yayın", "yapay zeka", "yapay zekâ", "abonelik", "üyelik",
         "oyun platform", "film, dizi", "dizi, film", "müzik platform"]
GUCLU = ["dijital platform", "dijital üyelik", "dijital yayın", "yapay zeka", "yapay zekâ", "oyun platform", "müzik platform"]
# abonelik olmayan (oyun içi alım vb.) servisler: kampanyada yalnız bunlar varsa ilgisizdir
ABONELIK_DEGIL = {"PUBG Mobile", "Riot Games"}
OYUN_PLATFORMLARI = {"Steam", "Epic Games", "PlayStation", "Xbox Game Pass", "GeForce NOW", "Ubisoft+", "Nintendo Switch Online"}
# kampanyası kendi servis paketi olan kurumlar (operatör): servis yalnız başlıktan
TEK_SERVIS_KURUMLARI = {"Turkcell", "Türk Telekom", "Vodafone"}
# servis bulunamayan kampanyada bunlar varsa abonelikle ilgisizdir
ILGISIZ = ["market", "akaryakıt", "kahve", "restoran", "giyim", "kozmetik", "elektronik", "beyaz eşya", "mobilya", "otel",
           "uçuş", "bilet", "taksit", "altın", "kıymetli maden", "eft", "havale", "para transfer", "para gönder", "harç",
           "sigorta", "karekod", "qr", "yurt dışı harcama", "yurt içi harcama", "davet", "arkadaşını", "kart ücreti", "gb hediye", "internetin", "internet paketi"]


def kucuk(s: str) -> str:
    s = s.replace("I", "ı").replace("İ", "i").replace("’", "'").replace("‘", "'").replace("`", "'")
    return s.lower()


def sayi(s: str) -> float:
    s = s.strip()
    if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", s):
        return float(s.replace(".", "").replace(",", "."))
    if "," in s:
        return float(s.replace(".", "").replace(",", "."))
    if re.fullmatch(r"\d+\.\d{1,2}", s):
        return float(s)
    return float(s.replace(".", ""))


def _tarih(g: str, a: str, y: str | None, yil: int) -> str:
    return datetime.date(int(y) if y else yil, AYLAR[a], int(g)).isoformat()


def _sinir(alias: str) -> re.Pattern:
    return re.compile(rf"(?<![{HARF}]){re.escape(alias.replace('ı', 'i'))}(?![{HARF}])")


def _latin(t: str) -> str:
    """Marka adları Latin harfli: "Instagram" Türkçe küçültmede "ınstagram" olur; aramada ı ile i aynı sayılır."""
    return t.replace("ı", "i")


_TAKMA_DESEN = sorted(((a, sid, _sinir(a)) for sid, al in TAKMA.items() for a in al), key=lambda x: -len(x[0]))
_TAKMA_DESEN.append(("max", "Max", re.compile(
    rf"(?<![{HARF}])max(?=\s+(?:üyeli|aboneli|plan|paket|standart|premium|temel|reklamsiz))")))


def servisler(t: str) -> list[str]:
    bulunan, maske = [], _latin(t)
    # cihaz listesi ("Smart TV, Android TV, Apple TV ve Chromecast üzerinden izlenebilir"): Apple TV burada servis değil cihaz
    maske = re.sub(r"((?:smart|android) tv[^.\n]{0,40}?)apple tv", r"\1 ", maske)
    # sayfa altındaki sosyal medya bağlantıları (tek başına satırda "Instagram", "YouTube"…) servis değil
    # kapsam dışını anlatan örnek listesi ("Diğer platformlar (ör: iTunes, Google Play, Apple TV vb.) … geçerli değildir")
    maske = re.sub(r"diğer platformlar\s*\((?:ör|örn|örneğin)[:.]?[^)]*\)", " ", maske)
    maske = re.sub(r"(?m)^[•\s]*(?:instagram|youtube|facebook|twitter|x|linkedin|tiktok|whatsapp|telegram|spotify)[\s'’a-zçğıöşü]{0,12}$", " ", maske)
    for a, sid, d in _TAKMA_DESEN:
        if d.search(maske):
            if sid not in bulunan:
                bulunan.append(sid)
            maske = d.sub(" ", maske)  # "youtube premium" bulununca "youtube" ikinci kez sayılmasın
    # telefon faturası (operatör aboneliği): "Turkcell faturanı öde", "Vodafone fatura ödemesi"; operatör adı yalnız
    # geçerse sayılmaz (Paycell / Vodafone Pay sayfalarının hepsinde "Turkcell / Vodafone faturana yansıt" yazar)
    for sid, ad in (("Turkcell", "turkcell"), ("Vodafone", "vodafone"), ("Türk Telekom", "türk telekom")):
        if sid not in bulunan and re.search(ad + r"(?: [a-zçğöşü]+)? fatura(?:si|ni|nizi|larini|larinizi)?\s+(?:öde|odeme)", maske):
            bulunan.append(sid)
    # operatör adı olmadan "telefon faturası": üç operatörün aboneliği de
    if re.search(r"(?:telefon|cep telefonu|gsm|mobil hat) faturas", maske):
        bulunan += [x for x in ("Turkcell", "Vodafone", "Türk Telekom") if x not in bulunan]
    return bulunan


def magazalar(t: str) -> list[str]:
    t = t.replace("google play müzik", " ")  # eski müzik servisinin adı, mağaza değil
    return [k for k, al in MAGAZALAR.items() if any(_sinir(a).search(_latin(t)) for a in al)]


def ilgili(baslik: str, t: str) -> tuple[bool, str]:
    """Abonelikle ilgili mi? Başlıkta servis / mağaza / genel sözcük varsa evet; yalnız metinde geçiyorsa metin de
    güçlü bir abonelik sözcüğü taşımalı (aksi halde servis adı yalnız geçerken anılmıştır: "internet paketinde YouTube…")."""
    b = kucuk(baslik)
    sb = [x for x in servisler(b) if x not in ABONELIK_DEGIL]
    st = [x for x in servisler(t) if x not in ABONELIK_DEGIL]
    if sb:
        return True, "servis"
    if magazalar(b):
        return True, "mağaza"
    if any(k in b for k in ILGISIZ):
        return False, "başlık ilgisiz"
    if any(k in b for k in GENEL):
        return True, "genel"
    if any(k in t for k in GUCLU) and (st or "abonelik" in t or "üyelik" in t):
        return True, "metin"
    # kampanyanın giriş paragrafı (koşullardan önce) birden çok abonelik servisi / mağaza sayıyorsa
    # ("Google Play, App Store, Spotify, Netflix… ödemeni Faturana Yansıt ile yap"): servisler kampanyanın konusudur
    giris = re.split(r"\n(?:kampanya tarihi|kampanya koşulları|kampanya detay)\b", t, maxsplit=1)[0][:600]
    # (yalnız mağaza adı yetmez: oyun içi paket kampanyaları da "Google Play / App Store" yazar)
    sg = [x for x in servisler(giris) if x not in ABONELIK_DEGIL]
    if len(sg) >= 2 or (sg and magazalar(giris)):
        return True, "giriş"
    return False, "servis yok" if not st else "servis yalnız anılmış"


def cumleler(metin: str) -> list[str]:
    out = []
    for s in metin.split("\n"):
        s = re.sub(r"^[•\-\s]+", "", s).strip()
        if len(s) > 2 and not s.endswith("?"):
            out.append(s)
    return out


def _tl(satir: str) -> float | None:
    """Bir kademenin tutarı: "en fazla X TL" varsa o, yoksa satırdaki ilk "X TL"."""
    m = re.search(r"(?:en fazla|maksimum)\s+" + SAYI + r"\s*(?:tl|₺)", satir) or re.search(SAYI + r"\s*(?:tl|₺)", satir)
    return sayi(m.group(1)) if m else None


def kademeler(t: str, metin: str = "") -> list[dict]:
    """Ödülü kime / hangi ödemeye göre değişen kampanyalar (sahibinin örneği: Vodafone Pay yılbaşı).
    (1) ödeme yolunu ilk kez kullanana / daha önce kullanmış olana: "İlk kez Faturana Yansıt ile harcama yapacak kullanıcılar … en
        fazla 500 TL", "Daha önce Faturana Yansıt ile harcama yapmış kullanıcılar … en fazla 250 TL";
    (2) ödemenin sırasına göre: "ilk ödemeye 500 TL, sonraki ödemelere 250 TL".
    Her kademe: kosul (ODEME_YOLUNA_YENI / ODEME_YOLUNU_KULLANMIS / ILK_ODEME / SONRAKI_ODEMELER), tutar, yuzde_yuz (harcama
    tutarı kadar), satir (kaynaktaki cümle). Bulunamazsa boş liste."""
    out = []
    asil = metin.split("\n")
    for i, satir in enumerate(t.split("\n")):
        yeni = re.search(r"(?:ilk kez|ilk defa) [a-zçğıöşü ]{3,40}? ile (?:ilk )?(?:harcama|ödeme|alışveriş)[a-zçğıöşü]* yap", satir)
        eski = re.search(r"daha önce [a-zçğıöşü ]{3,40}? ile (?:harcama|ödeme|alışveriş)[a-zçğıöşü]* yapmış", satir)
        if (yeni or eski) and (tutar := _tl(satir)) is not None:
            kosul = "ODEME_YOLUNA_YENI" if yeni else "ODEME_YOLUNU_KULLANMIS"
            if all(k["kosul"] != kosul for k in out):
                yazi = asil[i] if i < len(asil) else satir   # kaynaktaki hâli (büyük harfler korunur)
                out.append({"kosul": kosul, "tutar": tutar, "yuzde_yuz": "harcama tutarı kadar" in satir, "satir": yazi.strip(" •·-\t")[:240]})
    if len(out) == 2:
        return out
    m = re.search(r"ilk (?:ödeme|harcama|fatura)[a-zçğıöşü]*\s+(?:için\s+)?" + SAYI + r"\s*(?:tl|₺)[^\n]{0,80}?sonraki (?:ödeme|harcama|fatura|ay)[a-zçğıöşü]*\s+(?:için\s+)?" + SAYI + r"\s*(?:tl|₺)", t)
    if m:
        satir = m.group(0)[:240]
        return [{"kosul": "ILK_ODEME", "tutar": sayi(m.group(1)), "yuzde_yuz": False, "satir": satir},
                {"kosul": "SONRAKI_ODEMELER", "tutar": sayi(m.group(2)), "yuzde_yuz": False, "satir": satir}]
    return []


def limit_kime(t: str) -> str | None:
    """Limit / "bir kez" kime ait: HAT (telefon numarası), KART (her kart ayrı), KISI (müşteri, kartlardan bağımsız)."""
    if re.search(r"telefon numarası üzerinden|hat başına|her hat(?:tan)? (?:yalnızca|sadece|en fazla)|gsm numarası (?:başına|bazında)", t):
        return "HAT"
    if re.search(r"(?:her|bir) kart(?:tan)? (?:ayda |her ay )?(?:yalnızca|sadece|en fazla|bir kez)|kart başına|kart bazında(?! değil)", t):
        return "KART"
    if re.search(r"kart sayısından bağımsız|kart tipinden bağımsız|müşteri bazında|müşteri başına|kişi başı|her kullanıcı|her müşteri|bir müşteri|bir kişi|kullanıcı(?:lar)? kampanyadan (?:yalnızca|sadece|en fazla)", t):
        return "KISI"
    return None


DOVIZ = {"$": "USD", "usd": "USD", "dolar": "USD", "€": "EUR", "eur": "EUR", "euro": "EUR", "avro": "EUR"}
# "5$", "5 USD", "5 dolar", "$5", "€10"
DOVIZ_TUTAR = r"(?:\d+(?:[.,]\d+)?\s*(?:\$|usd|dolar|€|euro|eur|avro)(?![a-zçğıöşü])|[$€]\s?\d+(?:[.,]\d+)?)"


def _doviz(yazi: str) -> tuple[float, str]:
    """"5$" / "$5" / "5 usd" → (5.0, "USD")."""
    sayi_ = re.search(r"\d+(?:[.,]\d+)?", yazi).group(0)
    para = re.search(r"\$|usd|dolar|€|euro|eur|avro", yazi).group(0)
    return float(sayi_.replace(",", ".")), DOVIZ[para]
_KUR: dict = {}


def kur(para: str) -> tuple[float, float, str] | None:
    """TCMB'nin günlük kuru (alış, satış, tarih). Uygulamanın limitleri TL; dövizle yazılan tavan ("en fazla 5$") TL'ye çevrilir.
    Kur okunamazsa None (tavan boş kalır, kontrol listesine yazılır; değer uydurulmaz)."""
    if "veri" not in _KUR:
        try:
            istek = urllib.request.Request("https://www.tcmb.gov.tr/kurlar/today.xml", headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(istek, timeout=20) as y:
                x = y.read().decode("utf-8", "replace")
            tarih = re.search(r'Tarih="([\d.]+)"', x).group(1)
            _KUR["veri"] = {kod: (float(al), float(sat), tarih) for kod, al, sat in re.findall(
                r'Kod="([A-Z]{3})".*?<ForexBuying>([\d.]+)</ForexBuying>\s*<ForexSelling>([\d.]+)</ForexSelling>', x, re.S)}
        except Exception as e:  # ağ yok / site değişti
            print(f"UYARI: TCMB kuru okunamadı, dövizli tavanlar TL'ye çevrilmedi: {e}")
            _KUR["veri"] = {}
    return _KUR["veri"].get(para)


def harcama_kademeleri(t: str) -> list[dict]:
    """Ödül harcama tutarına göre değişiyor: "500 TL ile 999 TL arası işlem yapanlar 100 TL, 1000 TL ve üzeri işlem yapanlar 200 TL",
    "2.000 TL- 3.499 TL arasındaki harcamaya 200 TL, … 4.500 TL ve üzerindeki harcamaya 500 TL". Uygulamanın şemasında bu tür kademe
    (kosul) yok: en düşük kademe sayılır, hepsi kontrol notuna yazılır. En az bir "… arası" ve iki farklı ödül yoksa boş liste."""
    out = []
    for m in re.finditer(SAYI + r"\s*(?:tl|₺)\s*(?:ile|-|–)\s*" + SAYI + r"\s*(?:tl|₺)\s*arası[a-zçğıöşü]*\s+(?:[a-zçğıöşü]+\s+){0,3}?" + SAYI + r"\s*(?:tl|₺)", t):
        out.append({"alt": sayi(m.group(1)), "ust": sayi(m.group(2)), "odul": sayi(m.group(3))})
    if not out:
        return []
    for m in re.finditer(SAYI + r"\s*(?:tl|₺)\s*ve üzeri[a-zçğıöşü]*\s+(?:[a-zçğıöşü]+\s+){0,3}?" + SAYI + r"\s*(?:tl|₺)", t):
        out.append({"alt": sayi(m.group(1)), "ust": None, "odul": sayi(m.group(2))})
    out = sorted({(x["alt"], x["ust"] or 0, x["odul"]): x for x in out}.values(), key=lambda x: x["alt"])
    return out if len({x["odul"] for x in out}) >= 2 else []


def _tl_yazi(x: float) -> str:
    return f"{x:,.0f}".replace(",", ".") + " TL"


SORU = {
    "kanal": "Bu servisi nereden ödüyorsun? (servisin sitesi / App Store / Google Play)",
    "katilim": "Kampanyaya katıldın mı? (bu kampanya katılım istiyor)",
    "ilk_odeme": "Bu servise ilk kez mi abone oluyorsun?",
    "yeni_musteri": "Bu kurumun yeni müşterisi misin?",
    "odul": "Kampanyanın ödülü ne kadar? (toplayıcı okuyamadı)",
}


def ayir(ham: dict, bugun: datetime.date) -> dict:
    baslik, metin = ham["baslik"], ham["metin"]
    t = kucuk(metin)
    kontrol: list[str] = []
    k: dict = {
        "id": ham["kurum"].lower() + ":" + ham["url"].rstrip("/").rsplit("/", 1)[-1],
        "kurum": ham["kurum"], "baslik": baslik, "kaynak": ham["url"], "gorsel": ham.get("gorsel"),
    }

    # --- servisler ve mağaza
    # oyun içi alım servisleri (PUBG…) kampanyayı tek başına ilgili yapmaz; ama ilgili bir kampanyanın listesinde geçiyorsa yazılır
    # ("Steam, Epic Games, PlayStation Store, XBOX ve PUBG gibi")
    s, m = servisler(t), magazalar(t)
    if not any(x in OYUN_PLATFORMLARI for x in s):
        s = [x for x in s if x not in ABONELIK_DEGIL]
    k["servisler"] = s
    # operatörün kendi servis paketi ("TV+ Aylık Paket"): metinde içerik olarak geçen servisler (HBO Max, S Sport…) kampanyanın
    # servisi değil; başlıkta servis varsa yalnız o
    sb = [x for x in servisler(kucuk(baslik)) if x not in ABONELIK_DEGIL]
    if ham["kurum"] in TEK_SERVIS_KURUMLARI and sb:
        k["servisler"] = s = sb
    # mağazanın kendisine verilen kampanya ("App Store'da 250 TL"): mağaza başlıkta geçiyorsa ya da hiç servis yoksa
    mb = magazalar(kucuk(baslik))
    k["magaza_kampanyasi"] = mb or (m if not s else [])
    if k["magaza_kampanyasi"]:
        k["servisler"] = [x for x in s if x not in ("Google Play", "Apple TV+", "iTunes")] if mb else s

    # --- ödül
    odul: dict = {"tur": None, "birim": "TL", "deger_tipi": None, "oran": None, "tutar": None}
    if re.search(r"(?:üyelik|üyeliği|abonelik|aboneliği|paket|paketi) hediye|ücretsiz izle|ilk (?:\d+ |bir |iki |üç |dört |altı )?ay(?:ı)? ücretsiz|(?:\d+|bir|iki|üç|dört|altı) ay(?:lık)? (?:ücretsiz|bedava)|(?:\d+|bir|iki|üç|dört|altı) aylık [^.!\n]{0,40}hediye",
                 kucuk(baslik)):
        # başlık bir dönem bedava üyelik veriyor ("tabii Premium Üyeliği Hediye", "S Sport Plus'ı ilk ay ücretsiz izle")
        odul["tur"] = "BEDAVA_DONEM"
    elif re.search(r"tk para|mil(?![a-zçğıöşü])|miles", t):
        odul["tur"], odul["birim"] = "PUAN", ("TK Para" if "tk para" in t else "Mil")
    elif re.search(r"parapuan|chip-para|worldpuan|maxipuan|bonus|jest lira|puan", t) and "nakit iade" not in t:
        odul["tur"] = "PUAN"
        odul["birim"] = next((u for u in ["ParaPuan", "chip-para", "Worldpuan", "Maxipuan", "Jest Lira", "Bonus"] if kucuk(u) in t), "Puan")
    elif re.search(r"nakit iade|cashback|nakit olarak|hediye para|iade", t):
        odul["tur"] = "NAKIT"
    elif "indirim" in t or re.search(r"ilk \d+ (?:ay|fatura dönemi)[^\n]{0,20}?\s*\d+\s*tl", t):
        # "İlk 3 ay 199 TL, kalan aylar 299 TL": tanıtım fiyatı = indirim
        odul["tur"] = "INDIRIM"
    elif re.search(r"(\d+|bir|iki|üç) ay(lık)? (ücretsiz|bedava|hediye)|ücretsiz|bedava", t):
        odul["tur"] = "BEDAVA_DONEM"
    else:
        kontrol.append("ödül türü")
    # oran: önce ödül sözcüğünün hemen yanındaki yüzde; sonra aynı cümlede ödül sözcüğü olan yüzde ("%50'si, en fazla 250 TL iade");
    # en son başlıktaki ya da metindeki ilk yüzde. %0 ve "%0 komisyon / faiz" (sayfa menüsündeki başka kampanyalar) oran değildir.
    def _oran(desen: str, metin: str):
        for mm in re.finditer(desen, metin):
            if sayi(mm.group(1)) > 0 and not re.match(r"\s*'?[a-zçğıöşü]*\s*(?:komisyon|faiz)", metin[mm.end(1):]):
                return mm
        return None
    ODUL_SOZ = r"(?:nakit|iade|indirim|cashback|tk para|puan|worldpuan|maxipuan|parapuan|bonus|chip-para|ödül)"
    m_oran = _oran(r"%\s?(\d+(?:[.,]\d+)?)\s*'?\s*(?:'?[a-zçğıöşü]*\s+){0,4}?(?:oranında\s+)?(?:nakit|iade|indirim|cashback|tk para|puan)", t) \
        or _oran(r"%\s?(\d+(?:[.,]\d+)?)[^\n%]{0,60}?" + ODUL_SOZ, t) \
        or _oran(r"%\s?(\d+(?:[.,]\d+)?)", kucuk(baslik)) \
        or _oran(r"%\s?(\d+(?:[.,]\d+)?)", t)
    if m_oran:
        odul["deger_tipi"], odul["oran"] = "YUZDE", sayi(m_oran.group(1))
    m_tutar = re.search(SAYI + r"\s*(?:tl|₺)(?:'?[a-zçğıöşü]*)?\s+(?:nakit iade|iade|hediye|indirim|tk para|kazan)", t) \
        or re.search(r"₺\s?" + SAYI + r"\s+kazan", t) \
        or re.search(r"(?:her|her bir) (?:harcama|işlem|ödeme)[a-zçğıöşü]*\s+" + SAYI + r"\s*(?:tl|₺)", t)
    if m_tutar and not m_oran:
        odul["deger_tipi"], odul["tutar"] = "SABIT", sayi(m_tutar.group(1))
    # kademeler: ödül kişiye / ödemenin sırasına göre değişiyor. Uygulama hangisinin geçerli olduğunu sorana kadar AZ olanı sayar
    # (sahibinin isteği: Vodafone Pay yılbaşı "500 TL" diye okunuyordu; ödeme yolunu daha önce kullanmış olana 250 TL)
    kd = kademeler(t, metin)
    odul["kademeler"] = kd
    if kd:
        az = min(kd, key=lambda x: x["tutar"])
        if all(x["yuzde_yuz"] for x in kd) or az["yuzde_yuz"]:
            odul["deger_tipi"], odul["oran"], odul["tutar"] = "YUZDE", 100.0, None   # "harcama tutarı kadar" (tavana kadar)
        else:
            odul["deger_tipi"], odul["oran"], odul["tutar"] = "SABIT", None, az["tutar"]
        kontrol.append("kademe (hangisi geçerli sorulacak; şimdilik az olan sayıldı)")
    # harcama tutarına göre kademe (şemada karşılığı yok): en düşük kademenin ödülü ve alt sınırı sayılır (güvenli taraf)
    hk = [] if kd else harcama_kademeleri(t)
    if hk and odul["deger_tipi"] != "YUZDE":
        odul["deger_tipi"], odul["tutar"] = "SABIT", min(x["odul"] for x in hk)
        kontrol.append("harcama kademeli (" + "; ".join(
            f"{_tl_yazi(x['alt'])}" + (f"–{_tl_yazi(x['ust'])}" if x["ust"] else " ve üzeri") + f" → {_tl_yazi(x['odul'])}" for x in hk)
            + "): şimdilik en düşük kademe sayıldı")
    if not odul["deger_tipi"]:
        kontrol.append("ödül değeri")
    k["odul"] = odul

    # --- limitler
    lim: dict = {"toplam_tavan": None, "aylik_tavan": None, "islem_tavani": None, "harcama_tabani": None,
                 "en_az_harcama": None, "tek_islemde": False, "aylik_islem_siniri": None, "musteri_basina_bir_kez": False,
                 "ilk_harcama": False, "yenilenme": None}
    m_taban = re.search(r"toplam\s+" + SAYI + r"\s*tl'?(?:ye|ya)? kadar olan (?:harcama|fatura)[a-zçğıöşü]*\s*%\s?(\d+(?:[.,]\d+)?)", t)
    if m_taban:
        lim["harcama_tabani"] = sayi(m_taban.group(1))
        if odul["oran"] is None:
            odul["deger_tipi"], odul["oran"] = "YUZDE", sayi(m_taban.group(2))
    # "hizmet bedeli aylık 31,90 TL" (Faturana Yansıt ücreti) tavan değildir
    m_ay = re.search(r"(?<!bedeli )(?:aylık|her ay)(?: en fazla| maksimum| toplam)?\s+" + SAYI + r"\s*tl", t) \
        or re.search(r"her ay(?: [a-zçğıöşü]+){0,4} maksimum " + SAYI + r"\s*tl", t) \
        or re.search(r"aylık\s+" + SAYI + r"\s*tl'?(?:ye|ya)? (?:kadar|varan)", t) \
        or re.search(r"(?:bir )?takvim ayı içerisinde (?:en fazla|maksimum|toplam) " + SAYI + r"\s*tl", t)         or re.search(r"(?:bir )?takvim ayı içerisinde [a-zçğıöşü ]{0,40}?(?:en fazla|maksimum|toplam) (?:iade |ödül |kazanç )?" + SAYI + r"\s*tl", t)   # Hadi: "...kazanılabilecek maksimum iade 500 TL"
    if m_ay:
        lim["aylik_tavan"] = sayi(m_ay.group(1))
    # "işlem başına", Hadi: "platform ödemesi başına en fazla 50 TL"
    m_islem = re.search(r"(?:işlem|ödemesi|ödeme|harcama) başına (?:en fazla |maksimum )?(?:iade |ödül )?" + SAYI + r"\s*tl", t) \
        or re.search(r"(?:işlem başı|her (?:bir )?işlem(?:de|e)|her (?:bir )?(?:harcama|ödeme)(?:da|de|ya|ye)) (?:en fazla|maksimum) (?:iade |ödül )?" + SAYI + r"\s*tl", t)
    if m_islem:
        lim["islem_tavani"] = sayi(m_islem.group(1))
    tavanlar = [sayi(x) for x in re.findall(r"(?:en fazla|maksimum|toplamda en fazla|toplam)\s+" + SAYI + r"\s*tl", t)]
    # Hayat Finans: "kazanılabilecek maksimum nakit ödül tutarı toplamda 300 TL'dir" ("toplamda 7.800 TL harcama" gibi örnekler değil)
    tavanlar += [sayi(x) for x in re.findall(r"(?:en fazla|maksimum)[a-zçğıöşü ]{0,40}?tutar[ıi]? toplamda\s+" + SAYI + r"\s*tl", t)]
    tavanlar += [sayi(x) for x in re.findall(r"toplam(?:da)?\s+" + SAYI + r"\s*tl'?(?:ye|ya) (?:kadar|varan)", t) if not m_taban]
    tavanlar = [x for x in tavanlar if x not in (lim["aylik_tavan"], lim["islem_tavani"], lim["harcama_tabani"])]
    if tavanlar:
        lim["toplam_tavan"] = max(tavanlar)
    if lim["harcama_tabani"] and odul["oran"] and not lim["toplam_tavan"] and not lim["aylik_tavan"]:
        lim["toplam_tavan"] = round(lim["harcama_tabani"] * odul["oran"] / 100, 2)
    # "500 TL ve üzeri alışverişlerinde ise en fazla 500 TL" alt sınır değil, tavanın anlatımıdır
    m_min = re.search(r"(tek seferde|tek işlemde|tek seferlik)?\s*(?:yapılacak\s+)?" + SAYI + r"\s*tl ve üzeri(?! [a-zçğıöşü]+ ise en fazla)", t)
    if m_min:
        lim["en_az_harcama"], lim["tek_islemde"] = sayi(m_min.group(2)), bool(m_min.group(1))
    m_sayi = re.search(r"her ay (?:sadece|yalnızca)\s+(\d+)\s+işlem", t) \
        or re.search(r"(?:ayda|her ay|aynı ay içerisinde|ay içerisinde) (?:sadece |yalnızca |en fazla )?(bir|\d+) (?:kez|kere|defa)", t)
    if m_sayi:
        lim["aylik_islem_siniri"] = 1 if m_sayi.group(1) == "bir" else int(m_sayi.group(1))
    # dövizle yazılan tavan ("her kart ayda sadece bir kez ve en fazla 5$"): TCMB alış kuruyla TL'ye çevrilip aşağı yuvarlanır;
    # dövizle alt sınır ("5$ ve üzeri") satış kuruyla yukarı yuvarlanır (iki durumda da uygulama fazla iade vaat etmez)
    dv_tavan = [(mm, *_doviz(mm.group(1))) for mm in re.finditer(r"(?:en fazla|maksimum)\s+(" + DOVIZ_TUTAR + ")", t)]
    dv_tavan.sort(key=lambda x: not re.search(r"ayda|her ay|aylık", t[max(0, x[0].start() - 60):x[0].start()]))
    if dv_tavan:
        mm, miktar, para = dv_tavan[0]
        if kr := kur(para):
            tl = math.floor(miktar * kr[0])
            once = t[max(0, mm.start() - 60):mm.start()]
            alan = "aylik_tavan" if re.search(r"ayda|her ay|aylık", once) else "islem_tavani" if re.search(r"işlem", once) else "toplam_tavan"
            if not lim[alan]:
                lim[alan] = float(tl)
            kontrol.append(f"üst sınır dövizle: {miktar:g} {para} ≈ {tl} TL (TCMB {kr[2]} alış kuru)")
        else:
            kontrol.append(f"üst sınır dövizle ({miktar:g} {para}), TL'ye çevrilemedi")
    m_dvmin = re.search("(" + DOVIZ_TUTAR + r")\s*ve üzeri", t)
    if m_dvmin and not lim["en_az_harcama"] and (kr := kur(_doviz(m_dvmin.group(1))[1])):
        lim["en_az_harcama"] = float(math.ceil(_doviz(m_dvmin.group(1))[0] * kr[1]))
        lim["tek_islemde"] = bool(re.search(r"(?:tek seferde|tek işlemde)[^.\n]{0,30}" + re.escape(m_dvmin.group(0)), t))
    lim["musteri_basina_bir_kez"] = bool(re.search(r"(yalnızca|sadece|tek) (?:bir|1) ke[zr]e?|1 kez faydalan", t)) \
        and not re.search(r"ay içerisinde (?:yalnızca|sadece) (?:bir|1) ke", t) \
        and not lim["aylik_islem_siniri"]  # "aynı ay içerisinde yalnızca 1 kez", "ayda sadece bir kez": aylık
    lim["ilk_harcama"] = bool(re.search(r"ilk harcama dikkate", t))
    if re.search(r"her ay|aylık olarak yenilen|aylık (?:en fazla|maksimum)|ayda en fazla|takvim ayı içerisinde", t) or lim["aylik_islem_siniri"]:
        lim["yenilenme"] = "AYLIK"
    elif re.search(r"kampanya (?:süresince|boyunca|dönemi boyunca)|kampanya döneminde|müşteri bazında", t):
        lim["yenilenme"] = "KAMPANYA"
    # yalnız ilk ödeme sayılır ("kampanya döneminde yapılan ilk harcama dikkate alınacaktır", "yalnızca ilk ödemede geçerli")
    lim["ilk_harcama"] = lim["ilk_harcama"] or bool(re.search(
        r"(?:yalnızca|sadece) ilk (?:harcama|ödeme|işlem)|ilk (?:harcama|ödeme|işlem)[a-zçğıöşü]* (?:için )?geçerli", t))
    # "aylık olarak yenilenecektir" / "kampanya boyunca her ay": "bir kez faydalanabilir" her ay için geçerlidir, tek seferlik değil
    if lim["yenilenme"] == "AYLIK" and re.search(r"aylık olarak yenilen|kampanya boyunca her ay|kampanya süresince.{0,100}her ay", t):
        lim["musteri_basina_bir_kez"] = False
    lim["limit_kime"] = limit_kime(t)
    # bir limit kişinin bütün kartları (ya da aynı programın kartları) için ortak mı
    lim["ortak_limit"] = bool(re.search(r"kart sayısından bağımsız|kart tipinden bağımsız|kart bazında değil|tüm kartlar[a-zçğıöşü]* (?:için )?toplam|kartlar[a-zçğıöşü]* toplamında|ortak limit", t))
    if kd:
        # kademeli kampanyada tavan, sayılan (az olan) kademenin tutarıdır
        lim["toplam_tavan"] = min(x["tutar"] for x in kd)
    if odul["deger_tipi"] == "YUZDE" and not (lim["toplam_tavan"] or lim["aylik_tavan"] or lim["islem_tavani"]):
        kontrol.append("üst sınır")
    k["limitler"] = lim

    # --- dönem
    yil = bugun.year
    bas = son = None
    # "01.12.2026 - 31.12.2026", "01.12.2026 09:00 ile 31.12.2026 23:59"
    m1 = re.search(r"(\d{2})\.(\d{2})\.(\d{4})(?:\s+\d{1,2}:\d{2})?\s*(?:[-–]|ile)\s*(\d{2})\.(\d{2})\.(\d{4})", t)
    m2 = re.search(r"(\d{1,2})\s*" + AY + r"?\s*(\d{4})?\s*[-–]\s*(\d{1,2})\s+" + AY + r"\s*(\d{4})?", t)
    if m1:
        bas = datetime.date(int(m1.group(3)), int(m1.group(2)), int(m1.group(1))).isoformat()
        son = datetime.date(int(m1.group(6)), int(m1.group(5)), int(m1.group(4))).isoformat()
    elif m2:
        y2 = m2.group(6) or m2.group(3)
        son = _tarih(m2.group(4), m2.group(5), y2, yil)
        bas = _tarih(m2.group(1), m2.group(2) or m2.group(5), m2.group(3) or y2, yil)
    m3 = re.search(r"son (?:geçerlilik|katılım) tarihi:?\s*(\d{1,2})\s+" + AY + r"\s+(\d{4})", t) \
        or re.search(r"son gün:?\s*(\d{2})\.(\d{2})\.(\d{4})", t) \
        or re.search(r"son gün:?\s*(\d{1,2})\s+" + AY + r"\s+(\d{4})", t) \
        or re.search(r"(\d{2})\.(\d{2})\.(\d{4})\s*(?:tarihine|'?[ty]?[ae]) kadar", t) \
        or re.search(r"(\d{1,2})\s+" + AY + r"\s+(\d{4})(?:'?[a-zçğıöşü]*)?\s+(?:tarihine\s+)?kadar", t)
    if not son and m3:
        if m3.group(2).isdigit():
            son = datetime.date(int(m3.group(3)), int(m3.group(2)), int(m3.group(1))).isoformat()
        else:
            son = _tarih(m3.group(1), m3.group(2), m3.group(3), yil)
    k["donem"] = {"baslangic": bas, "bitis": son}
    if not son:
        kontrol.append("bitiş tarihi")

    # --- ödeme kanalı
    kanal = {"kanallar": None, "yalniz_web": False, "not": None, "belirsiz": False}
    if re.search(r"(uygulama )?market(?:ler)?(?:i|ı)?(?:nden)? (?:üzerinden )?yapılan (?:harcama|ödeme)[a-zçğıöşü]* (?:geçersiz|kampanya kapsamında değerlendirilmez|dahil değil)|uygulama marketler[a-zçğıöşü]* (?:üzerinden )?yapılan ödemeler [a-zçğıöşü ]*değerlendirilmez", t) \
            or re.search(r"doğrudan ilgili platform tarafından tahsil|kendi sistemi üzerinden doğrudan|aracı firmalar", t):
        kanal["kanallar"], kanal["not"] = ["direct"], "Mağaza (Google Play / App Store) üzerinden ödemeler sayılmaz"
    if re.search(r"web site(?:si|leri)?(?:nden)? (?:üzerinden )?yapılan|web sitesinden yapılan|\.com web sitesi", t):
        kanal["kanallar"], kanal["yalniz_web"] = ["direct"], True
        kanal["not"] = "Yalnız servisin web sitesinden ödemeler sayılır"
    if k["magaza_kampanyasi"]:
        kanal["kanallar"] = k["magaza_kampanyasi"]
    elif kanal["kanallar"] is None and "anlaşmalı marka" in t and "faturana yansıt" in t:
        # "Google Play, App Store, Spotify, Netflix… gibi anlaşmalı markalarda Faturana Yansıt ile": mağazalar da servisin kendisi de
        kanal["kanallar"] = ["direct", "google_play", "app_store"]
        kanal["not"] = "Anlaşmalı markalarda Faturana Yansıt ile ödeme (servisin kendisi ya da mağaza)"
    elif kanal["kanallar"] is None and m:
        # ödeme bir mağaza üzerinden tarif ediliyor ("App Store üzerinden Faturana Yansıt ile ilk üyelik ödemesi")
        kanal["kanallar"], kanal["not"] = m, "Ödeme " + " / ".join({"app_store": "App Store", "google_play": "Google Play"}[x] for x in m) + " üzerinden"
    if kanal["kanallar"] is None:
        # sahibinin kuralı: kaynak ödeme yerini söylemiyorsa üçü birden yazılmaz; "belirsiz" denir, uygulama sorar
        # (uygulama boş listeyi "her yer, doğrulama gerekir" diye okur)
        kanal["kanallar"], kanal["belirsiz"] = [], True
        kanal["not"] = "Kaynak ödeme yerini (servisin sitesi / App Store / Google Play) belirtmiyor"
        kontrol.append("kanal belirsiz")
    k["kanal"] = kanal

    # --- kimler yararlanabilir
    uy = {"yeni_musteri": bool(re.search(r"ilk kez [a-zçğıöşü ]*(?:kart|müşteri)|yeni müşterilere|yeni üyelere|son 30 gün içerisinde üye", t)),
          # servise ilk kez abone olanlar ("daha önce … abonesi olmamış", "ilk … üyeliği ödemesinde")
          "servise_yeni": bool(re.search(r"abonesi olmayan|abonesi olmamış|daha önce [a-zçğıöşü ]*abone|ilk [a-zçğıöşü+ ]*üyeliği ödeme|ilk kez abone", t)),
          # Faturana Yansıt hangi cüzdanın: Paycell → Turkcell hattı, Vodafone Pay → kart adı "Vodafone Pay"
          "odeme_yolu": ({"Paycell": "Faturana Yansıt (Turkcell hattı)", "Vodafone Pay": "Faturana Yansıt (Vodafone Pay)"}
                         .get(ham["kurum"], "Faturana Yansıt") if "faturana yansıt" in t else None),
          "operator": next((o for o in ["Turkcell", "Vodafone", "Türk Telekom"] if re.search(kucuk(o) + r" (?:müşteri|hat sahibi)", t)), None),
          "katilim_gerekli": bool(re.search(r"hemen katıl|katılmanız gerek|katılım sağlanması gerek|kampanyaya katıl(?:ıp|arak|man)"
                                            r"|kampanyaya katıl\W{0,3}\s*buton|[\"“'‘]katıl[\"”'’]\s*buton|sms", t))
                             and not re.search(r"katılım koşulu bulunmamaktadır", t),
          "kimlik_dogrulama": "kimlik doğrula" in t,
          # ödeme yolunu ilk kez kullanana ("Faturana Yansıt ile ilk harcamasını yapanlara", "ilk kez Paycell Kart ile")
          "odeme_yoluna_yeni": any(x["kosul"] == "ODEME_YOLUNA_YENI" for x in kd) and not any(x["kosul"] == "ODEME_YOLUNU_KULLANMIS" for x in kd)
                               or bool(re.search(r"(?:ilk kez|ilk defa) (?:faturana yansıt|paycell|vodafone pay|[a-zçğıöşü]+ kart)[a-zçğıöşü]* ile (?:ilk )?(?:harcama|ödeme)", t)
                                       and not any(x["kosul"] == "ODEME_YOLUNU_KULLANMIS" for x in kd)),
          "on_kosul": None, "kart_notu": None, "birlesmez": "birleştirilemez" in t}
    on = [c for c in cumleler(metin) if re.search(r"son \d+ gün|en az [\d.]+ tl harcama yapman|yararlanabilmek için [a-zçğıöşü ]+ olması", kucuk(c))]
    if on:
        uy["on_kosul"] = on[0]
    kart = [c for c in cumleler(metin) if re.search(r"sticker|okulyo|troy|genç|metal kart|sanal ya da fiziksel|fiziki|sanal kart", kucuk(c))]
    if kart:
        uy["kart_notu"] = kart[0][:200]
    k["uygunluk"] = uy

    # --- iade ne zaman gelir
    od = {"tip": None, "gun": None, "is_gunu": False, "tarih": None}
    # yalnız iadenin yatışını anlatan cümlelere bak ("son 90 gün içinde transfer" gibi ön koşullar karışmasın)
    ty = " ".join(c for c in (kucuk(x) for x in cumleler(metin)) if re.search(r"yatırıl|yüklen|(?:iade|ödül|puan|bonus)[a-zçğıöşü ]{0,20}yükleme|hesab[ıa] geç|aktarıl|tanımlan|iade edil", c)
                  and not re.search(r"katılım talebi", c))   # a join sentence ("katılım talebin anında iletilir") is not about the payout
    mt = re.search(r"(\d{1,2})\s+" + AY + r"\s+(\d{4}) tarihinde [a-zçğıöşü ]*yüklen", ty)
    mn = re.search(r"(?:takip eden ayın|takiben (?:her )?ayın) (?:en geç )?(\d+)\.?\s*(iş )?gün", ty)
    mg = re.search(r"(\d+)\s*(iş )?gün(?:ü)? içerisinde|(\d+)\s*(iş )?gün içinde", ty)
    if mt:
        od["tip"], od["tarih"] = "SABIT_TARIH", _tarih(mt.group(1), mt.group(2), mt.group(3), yil)
    elif mn:
        od["tip"], od["gun"], od["is_gunu"] = "ERTESI_AY_GUNU", int(mn.group(1)), bool(mn.group(2))
    elif mg:
        g = mg.group(1) or mg.group(3)
        od["tip"], od["gun"], od["is_gunu"] = "HARCAMADAN_SONRA", int(g), bool(mg.group(2) or mg.group(4))
    elif re.search(r"anında|dakika içinde|işlem sonrası|aynı gün içerisinde", ty or t):
        od["tip"] = "HEMEN"
    else:
        kontrol.append("iade zamanı")
    k["odeme"] = od

    k["kosullar"] = cumleler(metin)[1:40]
    # okunamayan / kişiye bağlı şartlar uygulamada kullanıcıya sorulur ("Kullan" derken): kod + soru
    sor = []
    if kanal["belirsiz"]:
        sor.append("kanal")
    if uy["katilim_gerekli"]:
        sor.append("katilim")
    if uy["servise_yeni"]:
        sor.append("ilk_odeme")
    if uy["yeni_musteri"]:
        sor.append("yeni_musteri")
    if not odul["deger_tipi"]:
        sor.append("odul")
    k["sorulacak"] = [{"kod": s, "soru": SORU[s]} for s in sor]
    if kd and kd[0]["kosul"].startswith("ODEME_YOLU"):
        yol = (uy["odeme_yolu"] or "bu ödeme yolu").split(" (")[0]
        k["sorulacak"].append({"kod": "kademe", "soru": f"{yol} ile daha önce ödeme yaptın mı?",
                               "secenekler": [{"cevap": "Hayır, ilk kez", "kosul": "ODEME_YOLUNA_YENI"}, {"cevap": "Evet", "kosul": "ODEME_YOLUNU_KULLANMIS"}]})
    elif kd:
        k["sorulacak"].append({"kod": "kademe", "soru": "Bu kampanyada ilk ödemen mi?",
                               "secenekler": [{"cevap": "Evet, ilk ödeme", "kosul": "ILK_ODEME"}, {"cevap": "Hayır", "kosul": "SONRAKI_ODEMELER"}]})
    k["kontrol"] = kontrol
    k["bitti"] = bool(son and son < bugun.isoformat())
    return k


MAGAZA_ADI = {"app_store": "App Store", "google_play": "Google Play", "direct": "servisin sitesi"}


def _imza(k: dict) -> str:
    """Kanalı dışında her şeyi aynı olan kampanyalar aynı imzayı taşır."""
    return json.dumps([k["kurum"], sorted(k["servisler"]), k["odul"], k["limitler"], k["donem"], k["odeme"], k["uygunluk"]["katilim_gerekli"]],
                      sort_keys=True, ensure_ascii=False)


def kopyalari_birlestir(kampanyalar: list[dict]) -> list[dict]:
    """Sahibinin isteği: aynı kurumun yalnız ödeme yeri farklı kopyaları (Paycell "Instagram Plus" App Store / Google Play,
    "App Store'da 250 TL" / "Google Play'de 250 TL") tek kampanya olur. Kanallar birleşir, öbür sayfalar `kopyalar` ve `kaynaklar`da
    kalır. Kanalı boş (belirsiz) olanlar ya da kanalları çakışanlar birleşmez (ayrı kampanyalardır)."""
    gruplar: dict[str, list[dict]] = collections.defaultdict(list)
    for k in kampanyalar:
        gruplar[_imza(k)].append(k)
    out, atla = [], set()
    for k in kampanyalar:
        if k["id"] in atla:
            continue
        grup = [x for x in gruplar[_imza(k)] if x["kanal"]["kanallar"]]
        kanallar = [c for x in grup for c in x["kanal"]["kanallar"]]
        if len(grup) < 2 or k not in grup or len(kanallar) != len(set(kanallar)):
            out.append(k)
            continue
        grup.sort(key=lambda x: x["id"])
        ana = dict(grup[0])
        basliklar = list(dict.fromkeys(x["baslik"] for x in grup))
        if len(basliklar) > 1:
            ana["baslik"] = " / ".join(basliklar) if sum(len(b) for b in basliklar) <= 60 else \
                basliklar[0] + " (" + " / ".join(MAGAZA_ADI.get(c, c) for c in sorted(set(kanallar))) + ")"
        ana["kanal"] = {**ana["kanal"], "kanallar": sorted(set(kanallar)), "belirsiz": False,
                        "not": "Kampanyanın " + " ve ".join(MAGAZA_ADI.get(c, c) for c in sorted(set(kanallar))) + " için ayrı sayfaları var; burada birleştirildi"}
        ana["magaza_kampanyasi"] = sorted({m for x in grup for m in x.get("magaza_kampanyasi") or []})
        ana["kopyalar"] = [x["id"] for x in grup[1:]]
        ana["kaynaklar"] = [x["kaynak"] for x in grup]
        ana["kontrol"] = list(dict.fromkeys(c for x in grup for c in x["kontrol"]))
        ana["sorulacak"] = [s for s in ana["sorulacak"] if s["kod"] != "kanal"]
        atla.update(x["id"] for x in grup)
        out.append(ana)
    return out


def denetle(kampanyalar: list[dict]) -> tuple[list[dict], list[dict], list[dict]]:
    """Yazmadan önceki son denetim (Antigravity 4. tur, D4-003): uygulamayı yanlış hesaba götürecek kayıt yayına çıkmaz.
    Elenir:  - ödülü yüzde ama oranı 0 / okunamamış (uygulama %0 hesaplar)
             - ne servisi ne mağazası var (uygulama hiçbir aboneliğe eşleyemez; spor salonu, gazete gibi katalog dışı üyelikler)
    Yayında kalır, raporda uyarılır:
             - başlangıç da bitiş de yok (çoğu operatörün süresiz teklifi; bitmiş olabilir, elle bakılmalı)
    Döner: (yayına çıkanlar, elenenler, uyarılanlar); elenen/uyarılan kayıtta `denetim` = nedenler."""
    yayin, elenen, uyari = [], [], []
    for k in kampanyalar:
        neden = []
        if k["odul"]["deger_tipi"] == "YUZDE" and not (k["odul"]["oran"] or 0) > 0:
            neden.append("yüzde ödülün oranı 0 ya da okunamadı")
        if not k["servisler"] and not k.get("magaza_kampanyasi"):
            neden.append("servis yok (katalogdaki hiçbir aboneliğe eşlenemez)")
        if neden:
            elenen.append({"id": k["id"], "kurum": k["kurum"], "baslik": k["baslik"], "kaynak": k["kaynak"], "denetim": neden})
            continue
        if not k["donem"]["baslangic"] and not k["donem"]["bitis"]:
            k["kontrol"] = list(dict.fromkeys(k["kontrol"] + ["tarih yok (bitmiş olabilir)"]))
            uyari.append({"id": k["id"], "kurum": k["kurum"], "baslik": k["baslik"], "kaynak": k["kaynak"],
                          "denetim": ["başlangıç ve bitiş tarihi yok"]})
        yayin.append(k)
    return yayin, elenen, uyari


def calistir(bugun: datetime.date | None = None) -> dict:
    bugun = bugun or datetime.date.today()
    ham = json.loads((KOK / "veri" / "ham.json").read_text(encoding="utf-8"))
    secilen, elenen = [], []
    for kurum, kayit in ham["kaynaklar"].items():
        # aynı kurumun birden çok kampanyasında görünen resim kampanyanın değil sitenin resmidir (logo, genel afiş)
        sayi_ = collections.Counter(h.get("gorsel") for h in kayit["kampanyalar"] if h.get("gorsel"))
        for h in kayit["kampanyalar"]:
            if h.get("gorsel") and sayi_[h["gorsel"]] > 1:
                h = {**h, "gorsel": None}
            ok, neden = ilgili(h["baslik"], kucuk(h["metin"]))
            if not ok:
                elenen.append({"kurum": kurum, "baslik": h["baslik"], "neden": neden})
                continue
            k = ayir(h, bugun)
            k["ilgi"] = neden
            # ödülü olmayan tanıtım sayfası ("Tüm aboneliklerin tek ekranda"); yalnız metinde abonelik geçen ve ödül değeri
            # olmayan sayfa da tanıtımdır ("İstanbulkart Plus ile dijital platform üyeliklerini yönet")
            # operatörün indirimsiz paket sayfası ("TV+ Aylık Paket: ayda 299 TL") kampanya değildir
            if (not k["odul"]["tur"] and not k["odul"]["deger_tipi"]) or (neden == "metin" and not k["odul"]["deger_tipi"]) \
                    or (kurum in TEK_SERVIS_KURUMLARI and not k["odul"]["tur"]):
                elenen.append({"kurum": kurum, "baslik": h["baslik"], "neden": "ödül yok"})
                continue
            secilen.append(k)
    secilen = kopyalari_birlestir(secilen)
    yayin, denetim_elenen, denetim_uyari = denetle([k for k in secilen if not k["bitti"]])
    return {"surum": 1, "uretim": ham["tarih"], "kampanyalar": yayin,
            "bitenler": [k["id"] for k in secilen if k["bitti"]], "elenenler": elenen,
            "denetim_elenenler": denetim_elenen, "denetim_uyarilar": denetim_uyari}
