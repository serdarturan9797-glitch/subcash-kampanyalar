"""Kampanyanın ön şartı: kampanyadan yararlanmak için önceden sağlanması gereken şey (harcama, para gönderme, son ekstre, üyelik düzeyi…).

Uygulama bunu abonelik eklerken bir kez sorar (SubCash KURALLAR 55). Her şart:
  tur     HARCAMA, TRANSFER, EKSTRE, DUZEY, OGRENCI, ALISVERIS, DOGRULAMA, GORUNUR ya da DIGER
  kimlik  aynı kurumda aynı kimlik = aynı şart, bir kez sorulur (ay adı değişse de aynıdır, tutar değişirse başkadır)
  soru    "Evet" şartın sağlandığı anlamına gelir
  cumle   bankanın kendi cümlesi
Türü tanınmayan şartta tahmin yapılmaz: soru "Bu şartı sağlıyor musun?" olur, uygulama yanında cümleyi gösterir.
Katılım, ödeme yeri, ilk abonelik, yeni müşteri ve operatör burada değildir (kendi alanları ve soruları var)."""
import hashlib
import json
import re
from pathlib import Path

_TL = r"([\d.]+)\s*(?:tl|₺)"


def _kucuk(s: str) -> str:
    return s.replace("I", "ı").replace("İ", "i").lower().replace("i̇", "i")


def _de(ad: str) -> str:
    """Tami → Tami’de, Enpara → Enpara’da, Maximum → Maximum’da."""
    k = _kucuk(ad)
    ince = {"vodafone pay": True}.get(k)
    if ince is None:
        ince = next((c in "eiöü" for c in reversed(k) if c in "aeıioöuü"), True)
    return ad + "’" + ("t" if k[-1] in "fstkçşhp" else "d") + ("e" if ince else "a")


# katılım, ödeme yeri ve teknik adımlar: ön şart değildir (bir kısmının kendi sorusu var)
_BASKA = re.compile(r"buton|hemen katıl|katılım koşulu bulunma|ödeme işlem|üzerinden (?:yapılması|gerçekleştiril)|satın alma yapılması|google hesabı|internet"
                    r"|kod(?:u|un|unu|unuz|ları)?\b|kupon|sms|link|başına|iptal|yeni (?:müşteri|üye)|ilk kez|iade edil|en fazla|tek seferde|son kullan")
# "… kullanıcılar için geçerlidir", "… müşterilerine özeldir", "… olmanız gerekmektedir"
_DIGER = (
    re.compile(r"son \d+ (?:gün|ay)\w*\b.*\b(?:müşteri|kullanıcı|kişi|abone)\w*"),
    re.compile(r"(?:sadece|yalnız(?:ca)?)\b.*\b(?:üye|müşteri|kullanıcı|abone)\w*\s+özeldir"),
    re.compile(r"(?:sadece|yalnız(?:ca)?)\b.*\büyeleri (?:yararlan|faydalan)"),
    re.compile(r"^(?!.*\btüm\b).*\btarifelerindeki (?:müşteri|abone|kullanıcı)\w* (?:yararlan|faydalan)"),
    re.compile(r"(?:yararlan|faydalan)\w*bil\w* için\b.*\b(?:sahip olma|tanımla\w* olma|açık olma|verilmiş olma)\w*\b.*\bgerek"),
)


def sartlar(kurum: str, kampanya: str, cumleler: list[str]) -> list[dict]:
    """Sırası sayfadaki sıradır; aynı şart iki cümlede geçerse bir kez yazılır."""
    out: list[dict] = []

    def ekle(tur: str, kimlik: str, soru: str, cumle: str):
        if all(x["kimlik"] != kimlik for x in out):
            out.append({"tur": tur, "kimlik": kimlik, "soru": soru, "cumle": cumle})

    for c in cumleler:
        t = _kucuk(c).replace("“", '"').replace("”", '"').replace("’", "'")
        if len(c) < 25:      # "Son 5 Gün": kampanyanın kalan süresi
            continue
        if re.search(r"örnek|örneğin", t):
            continue
        # "Kasım ve Aralık aylarında Papara Card ile toplamda en az 750 TL harcama yapman gerekir"
        if m := re.search(r"([a-zçğıöşü]+) ve ([a-zçğıöşü]+) aylarında (.{2,40}?) ile toplam(?:da)? en az " + _TL + r" harcama", t):
            kart = c[m.start(3):m.end(3)]
            ekle("HARCAMA", f"harcama:2ay:{m.group(4).replace('.', '')}", f"{kart} ile iki ayda toplam en az {m.group(4)} TL harcıyor musun?", c)
        elif m := re.search(r"son (\d+) gün içinde en az bir yurt dışı para gönder-al veya toplam " + _TL + r" ve üzeri giden eft", t):
            ekle("TRANSFER", f"transfer:{m.group(1)}gün:{m.group(2).replace('.', '')}",
                 f"Son {m.group(1)} günde yurt dışı para transferi yaptın mı ya da toplam en az {m.group(2)} TL EFT/FAST gönderdin mi?", c)
        elif "kesilmiş" in t and (m := re.search(r"ekstre\w*\s+en az " + _TL, t)):
            ekle("EKSTRE", f"ekstre:{m.group(1).replace('.', '')}", f"Kartının son ekstresi en az {m.group(1)} TL mi?", c)
        elif re.search(r"ayın enparalısı\"? olma(?:nız|k|n)", t):
            ekle("DUZEY", "düzey:ayın enparalısı", "“Ayın Enparalısı” mısın?", c)
        elif re.search(r"n kolay extra'lı olan müşteri", t):
            ekle("DUZEY", "düzey:extra", "N Kolay Extra’lı mısın?", c)
        elif re.search(r"\"?öğrenci\"? olarak (?:gözük|görün|kayıtlı)", t):
            ekle("OGRENCI", "öğrenci", f"{_de(kurum)} öğrenci olarak mı kayıtlısın?", c)
        elif t.startswith("ay boyunca") and (m := re.search(r"toplam harcama\w* en az " + _TL + r" olması", t)):
            ekle("HARCAMA", f"harcama:1ay:{m.group(1).replace('.', '')}", f"{kurum} kartınla ayda toplam en az {m.group(1)} TL harcıyor musun?", c)
        elif m := re.search(r"önceki son (\d+) aylık dönemde en az bir (?:adet )?alışveriş", t):
            ekle("ALISVERIS", f"alışveriş:{m.group(1)}ay", f"Son {m.group(1)} ayda bu bankanın kartıyla en az bir alışveriş yaptın mı?", c)
        elif (m := re.search(r"(kimlik|hesap) doğrulama", t)) and re.search(r"tamamla(?:mış|ması|yan)", t):
            ekle("DOGRULAMA", f"doğrulama:{m.group(1)}", f"{_de(kurum)} {m.group(1)} doğrulamanı tamamladın mı?", c)
        elif re.search(r"yalnızca [a-zçğıöşü ]+ uygulamasında görüntüleyen", t):
            ekle("GORUNUR", f"görünür:{kampanya}", f"Bu kampanyayı {kurum} uygulamasında görüyor musun?", c)
        elif not _BASKA.search(t) and any(d.search(t) for d in _DIGER):
            ekle("DIGER", "diğer:" + hashlib.sha1(re.sub(r"\W+", " ", t).encode()).hexdigest()[:10], "Bu şartı sağlıyor musun?", c)
    return out


# --- şart olabilecek ama tanınmayan cümleler: raporda "bakılacak" olur, bakılan bir daha çıkmaz
BAKILANLAR = Path(__file__).resolve().parent / "sart_bakilanlar.json"
_AY = r"ocak|şubat|mart|nisan|mayıs|haziran|temmuz|ağustos|eylül|ekim|kasım|aralık"
_SUPHE = re.compile(r"\byalnız(?:ca)?\b|\bsadece\b|\ben az\b|\bminimum\b|sahip ol|olmanız|olman gerek|gerekir|gerekmekte|gerekli(?:dir)?\b|özeldir|özel\b.*müşteri"
                    r"|\bson \d+ (?:gün|ay)|daha önce|öğrenci|\byaş|maaş|emekli|talimat|bakiye|seviye|şartıyla|koşuluyla|kaydıyla|düzenli")
# neredeyse her sayfada geçen ya da kendi alanı olan sözler (katılım, limit, ödeme yeri, iptal, yeni müşteri, hak saklama, adımlar)
_OLAGAN = re.compile(r"kişiye özel|katılım koşulu bulunma|hemen katıl|kampanyaya katıl|katılım(?:ı|a)? sağla|katılman|buton|hakkını|hakkı saklı|yetkisi|yetkili|sorumlu|iptal|iade edil|iade işlem"
                     r"|birleştiril|devredil|en fazla|en çok|bir kez|1 kez|tek bir kez|(?:bir|1|\(1\)) (?:kez|defa|kere)|tek kullanım|web sites|internet sites|üzerinden|mağaza|app store|google play"
                     r"|dahil(?:dir| değil)|geçerli değil|kapsam|faturana yansıt|faturanıza|fatura|hediye para|ek kart|sanal kart|fiziki|kod(?:u|un|unu|unuz|ları|lar)?\b|kupon|sms|link|tıkla|adım"
                     r"|yeni (?:müşteri|üye|abone)|ilk kez|abonesi ol|yurt (?:içi|dışı) (?:işlem|kullanım)|internet|şikayet|şikâyet|müşteri hizmet|kvkk|gizlilik|çerez|örnek|örneğin|transfer edil"
                     r"|nakit(?:e| olarak)|tek seferde|ve üzeri|harcama yap(?:man|ıl)|yapılan harcama|tarihleri arasında|tarihinden itibaren|tarihine kadar geçerli|saklı tut|son kullan|stok|sınırlı"
                     r"|satın alma yapılması|google hesabı|ticari amaç|teknik bir sorun|ödeme şekli|(?:kartın|hesabın|hesabınızın|statüde)\w* (?:ve \w+ )?(?:açık|aktif)? ?olması|alışverişlerde kullanıl|içerik|tek bir kampanya|tl/ay|yararlanılması gerek")


# bunlar geçiyorsa olağan sözler de cümleyi gizlemez ("Kampanyaya katılmak için maaşını bankamızdan alman gerekir")
_GUCLU = re.compile(r"\bmaaş|\bemekli(?!lik)|\bbakiye\w* (?:bulun|ol)|\böğrenci|ödeme talimatı (?:ver|bulun|ol)|\bekstre\w*\b.*\ben az|\bson \d+ (?:gün|ay)\w*\b.*(?:müşteri|kullanıcı|kişi|işlem|alışveriş)|\btarifesi(?:nde|ne)|\btarifelerinde")


def iz(cumle: str) -> str:
    """Cümlenin izi: ay adı, yıl ve gün değişince aynı kalır, tutar değişince değişir."""
    t = _kucuk(cumle)
    t = re.sub(r"\b\d{1,2}[./]\d{1,2}[./]\d{2,4}\b", " ", t)
    t = re.sub(rf"\b(?:\d{{1,2}}\s*[-–]\s*)?(?:\d{{1,2}}\s+)?(?:{_AY})\b(?:['’]?\w*)?(?:\s+20\d\d)?", " ", t)
    t = re.sub(r"\b20\d\d\b", " ", t)
    return hashlib.sha1(" ".join(re.findall(r"\w+", t)).encode()).hexdigest()[:12]


def supheliler(cumleler: list[str], taninan: list[dict]) -> list[str]:
    """Şart olabilecek cümleler. Tanınan şartınki yazılmaz; bankanın cümlesiyle sorulacak olan (DIGER) ilk kez bakılsın diye yazılır."""
    bilinen = {s["cumle"] for s in taninan if s["tur"] != "DIGER"}
    # tanınan şartı başka sözlerle yineleyen cümle ("… ayın son gününe kadar “Ayın Enparalısı” olmanız yeterli")
    ayni = [{"düzey:ayın enparalısı": "ayın enparalısı", "düzey:extra": "extra", "öğrenci": "öğrenci"}[s["kimlik"]] for s in taninan if s["tur"] in ("DUZEY", "OGRENCI")]
    out = [s["cumle"] for s in taninan if s["tur"] == "DIGER"]
    tutulan = set(out) | bilinen
    for satir in cumleler:
        if satir in tutulan:
            continue
        for c in re.split(r"(?<=[^\W\d][.!])\s+(?=[A-ZÇĞİÖŞÜ])", satir):
            t = _kucuk(c)
            if any(a in t for a in ayni):
                continue
            if 25 <= len(c) <= 400 and (_GUCLU.search(t) or _SUPHE.search(t) and not _OLAGAN.search(t)) and c not in out:
                out.append(c)
    return out


def bakilanlar() -> set[str]:
    return set(json.loads(BAKILANLAR.read_text(encoding="utf-8"))) if BAKILANLAR.exists() else set()


def bakilacaklar(kampanyalar: list[dict], bakilan: set[str]) -> list[dict]:
    """Daha bakılmamış şüpheli cümleler; aynı cümle kaç kampanyada geçerse geçsin bir satırdır."""
    out: dict[tuple, dict] = {}
    for k in kampanyalar:
        for c in k.get("bakilacak") or []:
            if (i := iz(c)) not in bakilan:
                x = out.setdefault((k["kurum"], i), {"kurum": k["kurum"], "baslik": k["baslik"], "kaynak": k["kaynak"], "cumle": c, "iz": i, "kampanya_sayisi": 0})
                x["kampanya_sayisi"] += 1
    return list(out.values())
