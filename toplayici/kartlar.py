"""SubCash kart havuzu: kurumlar ve kartları. `python -m toplayici.kartlar` → veri/kartlar.json

Kaynak: bankaların kendi siteleri (`dogrulama: resmi`); kart ekleme listesi referans uygulamayla (KartAvantaj) karşılaştırıldı,
resmi sitede doğrulanamayan kartlar `dogrulama: referans` (sahibinin isteği: kurum ve kart seçenekleri referanstaki gibi olsun).

Kampanyalar karta değil kart PROGRAMINA verilir (Bonus kampanyası bütün Bonus kartlarına). Program kimliği, kampanyalar.json'daki
`kurum` adının aynısıdır. `ortak: true` = kart başka bir bankanın programını kullanıyor (Şeker Bonus, Odea Axess, ON Maximum…):
o programın kampanyası karta GEÇEBİLİR ama koşullarına bakılmalı (çoğu yalnız programın kendi bankasının kartları için).
Bir kartın programı tarihle değişebilir (TEB: 10 Ocak 2027'de Bonus'tan Maximum'a).
Kart kimlikleri ASLA yeniden kullanılmaz ve silinmez: kalkan kart `aktif: false`, birleşen kart `eski_idler` ile yönlendirilir.
"""
import datetime
import json
import re
import sys
from pathlib import Path

from toplayici.kart_gorunum import GORSEL, GRUP, RENK

KOK = Path(__file__).resolve().parent.parent

KURUM_TURLERI = {"banka", "katilim", "dijital_banka", "cuzdan", "operator", "odeme_agi", "sadakat", "akaryakit"}
KART_TURLERI = {"kredi", "sanal_kredi", "banka", "sanal_banka", "kredi_banka", "on_odemeli", "cuzdan", "operator", "odeme_agi",
                "sadakat", "akaryakit"}

# id, ad, tür, site, kampanyası toplanıyor mu
KURUMLAR = [
    ("ahlpay", "AHL Pay", "cuzdan", "https://www.ahlpay.com.tr/", False),
    ("akbank", "Akbank", "banka", "https://www.akbank.com/kartlar/kredi-kartlari", True),
    ("albaraka", "Albaraka Türk", "katilim", "https://www.albaraka.com.tr/tr/bireysel/kartlar", False),
    ("alternatif", "Alternatif Bank", "banka", "https://www.alternatifbank.com.tr/bireysel/kartlar", False),
    ("amex", "American Express", "odeme_agi", "https://www.americanexpress.com.tr/", False),
    ("anadolubank", "Anadolubank", "banka", "https://www.anadolubank.com.tr/bireysel/kartlar", False),
    ("burgan", "Burgan Bank (ON Dijital)", "dijital_banka", "https://on.com.tr/", True),
    ("chippin", "Chippin", "cuzdan", "https://www.chippin.com/", False),
    ("denizbank", "DenizBank", "banka", "https://www.denizbank.com/kredi-karti/bireysel-bankacilik", True),
    ("dunyakatilim", "Dünya Katılım", "katilim", "https://www.dunyakatilim.com.tr/", False),
    ("emlakkatilim", "Emlak Katılım", "katilim", "https://www.emlakkatilim.com.tr/", False),
    ("enpara", "Enpara", "dijital_banka", "https://www.enpara.com/kredi-karti", True),
    ("garanti", "Garanti BBVA", "banka", "https://www.garantibbva.com.tr/kartlar/kredi-kartlari", True),
    ("getirfinans", "Getirfinans", "dijital_banka", "https://getirfinans.com/", True),
    ("halkbank", "Halkbank", "banka", "https://www.paraf.com.tr/", True),
    ("hayatfinans", "Hayat Finans", "katilim", "https://hayatfinans.com.tr/kartlar", True),
    ("hayhay", "Hayhay", "cuzdan", "https://www.hayhay.com.tr/", False),
    ("hopi", "Hopi", "sadakat", "https://www.hopi.com.tr/", False),
    ("hsbc", "HSBC", "banka", "https://www.hsbc.com.tr/kredi-kartlari", False),
    ("istanbulkart", "İstanbulkart", "cuzdan", "https://www.istanbulkart.istanbul/", True),
    ("isbank", "İş Bankası", "banka", "https://www.maximum.com.tr/kartlar", True),
    ("iyzico", "iyzico", "cuzdan", "https://www.iyzico.com/", True),
    ("kuveytturk", "Kuveyt Türk", "katilim", "https://www.kuveytturk.com.tr/kartlar", False),
    ("mastercard", "Mastercard", "odeme_agi", "https://www.mastercard.com.tr/", False),
    ("moneykart", "Money Kart", "sadakat", "https://www.money.com.tr/", False),
    ("nkolay", "N Kolay", "dijital_banka", "https://www.nkolay.com/kartlar", True),
    ("odeabank", "Odeabank", "banka", "https://www.odeabank.com.tr/bireysel/kartlar", False),
    ("opet", "Opet", "akaryakit", "https://www.opet.com.tr/", False),
    ("papara", "Papara", "cuzdan", "https://www.papara.com/", True),
    ("passo", "Passo", "sadakat", "https://www.passo.com.tr/", False),
    ("paycell", "Paycell", "cuzdan", "https://paycell.com.tr/paycell-kart", True),
    ("pazarama", "Pazarama", "sadakat", "https://www.pazarama.com/", False),
    ("pep", "PeP", "cuzdan", "https://www.peple.com.tr/", True),
    ("petrolofisi", "Petrol Ofisi", "akaryakit", "https://www.petrolofisi.com.tr/", False),
    ("poca", "Poca", "cuzdan", "https://www.poca.com.tr/", False),
    ("pokus", "Pokus", "cuzdan", "https://pokus.com.tr/pokus-kart", True),
    ("qnb", "QNB", "banka", "https://www.qnbcard.com.tr/kartlar", True),
    ("rubikpara", "Rubikpara", "cuzdan", "https://www.rubikpara.com/", False),
    ("shell", "Shell", "akaryakit", "https://www.shell.com.tr/", False),
    ("sekerbank", "Şekerbank", "banka", "https://www.sekerbank.com.tr/bireysel/kartlar", False),
    ("tami", "Tami", "cuzdan", "https://www.tami.com.tr/tami-kart", True),
    ("teb", "TEB", "banka", "https://www.teb.com.tr/kartlar/", True),
    ("tkpay", "TKPAY", "cuzdan", "https://tkpay.com/tr", True),
    ("tombank", "Hadi (TOM Bank)", "katilim", "https://tombankhadi.com/", True),
    ("totalenergies", "TotalEnergies", "akaryakit", "https://www.totalenergies.com.tr/", False),
    ("trendyolplus", "Trendyol Plus", "sadakat", "https://www.trendyol.com/", True),
    ("turkcell", "Turkcell", "operator", "https://www.turkcell.com.tr/", True),
    ("turktelekom", "Türk Telekom", "operator", "https://www.turktelekom.com.tr/", False),
    ("turkiyefinans", "Türkiye Finans", "katilim", "https://www.turkiyefinans.com.tr/", False),
    ("uption", "Uption", "cuzdan", "https://www.uption.com.tr/uption-kart", True),
    ("vakifkatilim", "Vakıf Katılım", "katilim", "https://www.vakifkatilim.com.tr/", False),
    ("vakifbank", "VakıfBank", "banka", "https://www.vakifkart.com.tr/kartlarimiz", True),
    ("visa", "Visa", "odeme_agi", "https://www.visa.com.tr/", False),
    ("vodafone", "Vodafone", "operator", "https://www.vodafonepay.com.tr/vodafone-pay-kart", True),
    ("yapikredi", "Yapı Kredi", "banka", "https://www.yapikredi.com.tr/kartlar/kredi-kartlari", True),
    ("ziraat", "Ziraat Bankası", "banka", "https://www.bankkart.com.tr/kartlar", True),
    ("ziraatdinamik", "Ziraat Dinamik", "dijital_banka", "https://www.ziraatdinamik.com.tr/", False),
    ("ziraatkatilim", "Ziraat Katılım", "katilim", "https://www.ziraatkatilim.com.tr/", False),
    ("zubizu", "Zubizu", "sadakat", "https://www.zubizu.com/", False),
]

# kurumların kartları resmi sitede doğrulanamadıysa referans listesinden (kurum düzeyinde; kart düzeyinde REFERANS_KART)
REFERANS_KURUM = {"ahlpay", "amex", "chippin", "getirfinans", "hayhay", "hopi", "hsbc", "istanbulkart", "kuveytturk", "mastercard",
                  "moneykart", "opet", "passo", "pazarama", "petrolofisi", "poca", "rubikpara", "shell", "tombank", "totalenergies",
                  "trendyolplus", "turkcell", "turktelekom", "turkiyefinans", "vakifkatilim", "visa", "ziraatdinamik", "ziraatkatilim",
                  "zubizu", "halkbank"}


def P(i, bas=None, bit=None, ortak=False):
    return {k: v for k, v in (("id", i), ("baslangic", bas), ("bitis", bit), ("ortak", ortak)) if v}


TEB_KREDI = [P("TEB"), P("Bonus", bit="2027-01-09", ortak=True), P("Maximum", bas="2027-01-10", ortak=True)]


def _segment(ad: str) -> str:
    a = ad.lower()
    if re.search(r"business|ticari|kobi|esnaf|şirketim|startup|corporate|verimli|pro-card|tarımkart|başak", a):
        return "ticari"
    if re.search(r"genç|öğrenci|kampüs|üniversi|click|like card|ace card|cool|\bgo\b|okulyo", a):
        return "genc"
    if re.search(r"emekli", a):
        return "emekli"
    if re.search(r"bjk|beşiktaş|fenerbahçe|galatasaray|trabzonspor|göztepe|samsunspor|büyük kulüp|passo taraftar|fenerpara|gspara", a):
        return "taraftar"
    if re.search(r"aidatsız|free kart|sade kart|enpara\.?(com)? kredi|parafree|net kart|uygunkart|qnb fix|world eko|zero", a):
        return "aidatsiz"
    if re.search(r"black|private|privus|privia|privé|reserve|infinite|signature|elite|priority|crystal|premium|premier|metal|"
                 r"\bone\b|select|diamond|centurion|özel|first|âlâ|the platinum card|gold card", a):  # "\bone": Vodafone değil
        return "premium"
    if "platinum" in a:
        return "platinum"
    if "gold" in a:
        return "gold"
    return "standart"


def _id(kurum: str, ad: str) -> str:
    t = ad.replace("İ", "i").replace("I", "ı").lower().translate(str.maketrans("çğıöşüâé", "cgiosuae")).replace("&", " and ").replace("+", " plus ")
    return kurum + "-" + re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def _l(tur, prog, *adlar):
    return [(a, tur, prog) for a in adlar]


KARTLAR_HAM = {
    # kurum: [(ad, tür, programlar)] — programlar: str (tek program) ya da [P(...), …]
    "ahlpay": _l("on_odemeli", "AHL Pay", "AHL Card"),
    "akbank": _l("kredi", "Axess", "Axess", "Axess Gold", "Axess Platinum", "Axess Öğrenci", "Free Kart", "Wings",
                 "Wings Black", "Wings Private Kart", "Wings Privus Kart", "Axess Business", "Wings Business")
        + [("Wings Sanal Kart", "sanal_kredi", "Axess"), ("Akbank Kart", "banka", "Axess")],
    "albaraka": _l("kredi", [P("Albaraka Türk"), P("World", ortak=True)], "Albaraka World", "Albaraka World Troy", "Albaraka Eflatun Kredi Kartı",
                   "Albaraka Özel Bankacılık Kartı", "Albaraka Business")
        + _l("banka", "Albaraka Türk", "Albaraka Banka Kartı", "Hicaz Kart"),
    "alternatif": _l("kredi", [P("Alternatif Bank"), P("Bonus", ortak=True)], "Alternatif Bank Bonus", "Alternatif Bank Bonus Business")
        + _l("kredi", "Alternatif Bank", "Alternatif Bank UygunKart", "Alternatif Bank World Elite Exclusive")
        + [("VOV Kart", "banka", "Alternatif Bank")],
    "amex": _l("kredi", [P("American Express"), P("Bonus", ortak=True)], "American Express Card", "American Express Gold Card",
               "American Express The Platinum Card", "American Express Metal The Platinum Card", "American Express The Centurion Card",
               "American Express Business Card", "American Express Corporate Card"),
    "anadolubank": _l("kredi", [P("Anadolubank"), P("World", ortak=True)], "Anadolubank Worldcard", "Anadolubank Platinum Worldcard",
                      "Anadolubank Özel Bankacılık Worldcard", "Anadolubank Business Worldcard")
        + [("Anadolubank Sanal Worldcard", "sanal_kredi", [P("Anadolubank"), P("World", ortak=True)]),
           ("Anadolubank Banka Kartı", "banka", "Anadolubank")],
    "burgan": [("ON Maximum Kredi Kartı", "kredi", [P("ON Dijital"), P("Maximum", ortak=True)]), ("ON Banka Kartı", "banka", "ON Dijital")],
    "chippin": _l("cuzdan", "Chippin", "Chippin"),
    "denizbank": _l("kredi", "DenizBank", "DenizBank Kredi Kartı", "DenizBank Gold", "DenizBank Platinum", "DenizBank Black",
                    "Deniz Private", "DenizBank Emekli", "DenizBank Taraftar Kartı", "Net Kart", "DenizBank Ticari Kart")
        + [("DenizBank Sanal Kart", "sanal_kredi", "DenizBank"), ("DenizBank Banka Kartı", "banka", "DenizBank")],
    "dunyakatilim": _l("kredi", [P("Dünya Katılım"), P("Paraf", ortak=True)], "Dünya Katılım Paraf", "Dünya Katılım Paraf Platinum",
                       "Dünya Katılım Paraf Business")
        + [("DKart", "kredi_banka", "Dünya Katılım")],
    "emlakkatilim": _l("kredi", [P("Emlak Katılım"), P("Paraf", ortak=True)], "Emlak Katılım Paraf", "Emlak Katılım Paraf Premium")
        + [("Emlak Katılım Banka Kartı", "banka", "Emlak Katılım")],
    "enpara": [("Enpara Kredi Kartı", "kredi", "Enpara"), ("Enpara Sanal Kredi Kartı", "sanal_kredi", "Enpara"),
               ("Enpara Şirketim Kredi Kartı", "kredi", "Enpara"), ("Encard", "banka", "Enpara"), ("Encard Genç", "banka", "Enpara")],
    "garanti": _l("kredi", "Bonus",
                  "Bonus Card", "Bonus Gold", "Bonus Platinum", "Bonus Troy", "Bonus Gold Troy", "Bonus Platinum Troy", "Bonus Platinum Biyometrik",
                  "Bonus Platinum Dinamik", "Bonus Diji", "Bonus Genç", "Bonus Cool", "Emeklilere Bonus", "Flexi", "Bonus Flexi", "Bonus Flexi Troy",
                  "Money Bonus", "Bonus American Express", "Şeffaf Bonus", "Aynalı Bonus", "Altın Bonus", "Çevreci Bonus", "BJK Bonus",
                  "Fenerbahçe Bonus", "Trabzonspor Bonus", "Miles&Smiles Garanti BBVA", "Miles&Smiles Garanti BBVA Platinum",
                  "Miles&Smiles Garanti BBVA Diamond American Express", "Miles&Smiles Garanti BBVA Privé", "Miles&Smiles Garanti BBVA Business",
                  "Shop&Fly", "Shop&Fly Platinum", "Shop&Fly Business", "Bonus Business")
        + [("Bonus Sanal Kart", "sanal_kredi", "Bonus")]
        + _l("banka", "Bonus", "Paracard Bonus", "Paracard Bonus Platinum", "Paracard Bonus Troy", "Bonus Genç Paracard", "Paracard Bonus Cool",
             "Paracard Business")
        + [("Paracard Bonus Sanal", "sanal_banka", "Bonus")],
    "getirfinans": [("GetirFinans Kredi Kartı", "kredi", "Getirfinans"), ("GetirFinans Hesap Kartı", "banka", "Getirfinans")],
    "halkbank": _l("kredi", "Paraf", "Paraf", "Paraf Kadın", "Parafree", "Paraf Platinum", "Paraf Premium", "Paraf Genç", "Parafly",
                   "Parafly Platinum", "Paraf Business")
        + [("HalkCard", "banka", "Paraf")],
    "hayatfinans": [("Hayat Finans Banka Kartı", "banka", "Hayat Finans"), ("Biz Kart", "banka", "Hayat Finans"),
                    ("Hayat Pay Kart", "on_odemeli", "Hayat Finans")],
    "hayhay": _l("on_odemeli", "Hayhay", "Hayhay Kart"),
    "hopi": _l("sadakat", "Hopi", "Hopi"),
    "hsbc": _l("kredi", "HSBC", "HSBC Advantage", "HSBC Premier") + [("HSBC Banka Kartı", "banka", "HSBC")],
    "istanbulkart": _l("on_odemeli", "İstanbulkart", "İstanbulkart Plus"),
    "isbank": _l("kredi", "Maximum",
                 "Maximum Kart", "Maximum Gold Kart", "Maximum Platinum Kart", "Maximum Genç Kart", "Maximum Aidatsız Kart", "Maximum Pati Kart",
                 "MaxSticker Kart", "Maximum TEMA Kart", "Maximum Fenerbahçe Kart", "Trabzonspor Maximum Kart", "Maximum Göztepe Kart",
                 "Maximum Samsunspor Kart", "Büyük Kulüp Platinum Kart", "Maximiles Kredi Kartı", "Maximiles Select Kredi Kartı",
                 "Maximiles Black Kart", "Privia Kredi Kartı", "Privia Black Kredi Kartı", "MercedesCard", "Maximum Business Kart",
                 "Maximiles Business Kart", "Maximiles Business Startup Kart")
        + [("Maximum Sanal Kart", "sanal_kredi", "Maximum")]
        + _l("on_odemeli", "Maximum", "Maximum Gaming Kart", "MaxiPara Kart", "MaxiPara Gençlik Kart", "Doğasever MaxiPara Kart",
             "1907 Fenerbahçe Maximum Gaming Kart")
        + [("İş Bankası Bankamatik Kartı", "banka", "Maximum"), ("İş Bankası Standart Bankamatik Kartı", "banka", "Maximum"),
           ("İş Bankası Ticari Bankamatik Kartı", "banka", "Maximum"), ("Dijital Bankamatik Kartı", "sanal_banka", "Maximum")],
    "iyzico": [("iyzico Kart", "cuzdan", "iyzico")],
    "kuveytturk": _l("kredi", "Kuveyt Türk", "Sağlam Kart", "Sağlam Kart Gold", "Sağlam Kart Platinum", "Sağlam Kart Genç",
                     "Kuveyt Türk Özel Bankacılık World Elite", "Miles&Smiles Kuveyt Türk", "Sağlam Business")
        + [("Sağlam Nakit Kart", "banka", "Kuveyt Türk")],
    "mastercard": [("Mastercard", "odeme_agi", "Mastercard")],
    "moneykart": [("Money Kart", "sadakat", "Money Kart")],
    "nkolay": [("N Kolay Banka Kartı", "banka", "N Kolay"), ("N Kolay Sanal Kart", "sanal_banka", "N Kolay"),
               ("Passo Taraftar Dijital Banka Kartı", "banka", "N Kolay"), ("Passo Taraftar Kart", "on_odemeli", "N Kolay")],
    "odeabank": [("Odea Axess Card", "kredi", [P("Odeabank"), P("Axess", ortak=True)]), ("Odeabank Private Card", "kredi", "Odeabank"),
                 ("Odeabank Banka Kartı", "banka", "Odeabank")],
    "opet": [("Opet Kart / Opet Pay", "akaryakit", "Opet")],
    "papara": [("Papara Card", "cuzdan", "Papara")],
    "passo": [("Passo", "sadakat", "Passo")],
    "paycell": [("Paycell", "cuzdan", "Paycell"), ("Paycell PUBG Kart", "cuzdan", "Paycell"), ("Paycell Okulyo Kart", "cuzdan", "Paycell")],
    "pazarama": [("Pazarama Plus", "sadakat", "Pazarama")],
    "pep": [("PeP Visa Kart", "cuzdan", "Pep"), ("PeP Visa Sanal Kart", "cuzdan", "Pep"), ("PeP Pegasus BolBol Kart", "cuzdan", "Pep"),
            ("PeP Troy Kart", "cuzdan", "Pep")],
    "petrolofisi": [("Positive Card", "akaryakit", "Petrol Ofisi")],
    "poca": [("Poca Kart", "on_odemeli", "Poca")],
    "pokus": [("Pokus Kart", "cuzdan", "Pokus")],
    "qnb": _l("kredi", "QNB", "QNB Kredi Kartı", "QNB Fix", "QNB First", "QNB Private", "CardFinans GO", "QNB Trendyol Kredi Kartı",
              "QNB Trabzonspor Kredi Kartı", "Miles&Smiles QNB Kredi Kartı", "Fenerpara", "GSPara")
        + [("QNB Kredi Kartı Sanal Kart", "sanal_kredi", "QNB"), ("QNB Nakit Banka Kartı", "banka", "QNB")],
    "rubikpara": [("Rubikpara Cüzdan", "on_odemeli", "Rubikpara")],
    "shell": [("Shell ClubSmart", "akaryakit", "Shell")],
    "sekerbank": _l("kredi", [P("Şekerbank"), P("Bonus", ortak=True)], "Şeker Bonus Kart", "Şeker Bonus Business")
        + [("Şekerbank Diamond Visa Signature", "kredi", "Şekerbank"), ("Şekerbank Banka Kartı", "banka", "Şekerbank")],
    "tami": [("Tami Kart", "cuzdan", "Tami")],
    "teb": _l("kredi", TEB_KREDI,
              "TEB Classic Card", "TEB She Card", "TEB Platinum Card", "TEB Marifetli Card", "TEB Infinite Card", "TEB Emekli Card", "TEB Sade Kart",
              "TEB Signature Card", "TEB Yıldız Priority Card", "TEB Özel World Elite Card", "ÜniversiTEB Card", "CEPTETEB Dijital Kredi Kartı",
              "TEB Bonus Business")
        + [("TEB Sanal Kart", "sanal_kredi", TEB_KREDI), ("TEB Banka Kartı", "banka", "TEB"), ("CEPTETEB Banka Kartı", "banka", "TEB")],
    "tkpay": [("TKPAY Kart", "cuzdan", "TKPAY")],
    "tombank": [("Hadi Kart", "on_odemeli", "Hadi"), ("Hadi Black Kredi Kartı", "kredi", "Hadi")],  # TOM Bank artık Hadi Katılım Bankası
    "totalenergies": [("Club TotalEnergies", "akaryakit", "TotalEnergies")],
    "trendyolplus": [("Trendyol Plus", "sadakat", "Trendyol Plus")],
    "turkcell": [("Turkcell", "operator", "Turkcell")],
    "turktelekom": [("Türk Telekom", "operator", "Türk Telekom")],
    "turkiyefinans": _l("kredi", "Türkiye Finans", "Happy Card", "Happy Gold", "Happy Platinum", "Happy Zero", "Âlâ Kart", "Happy Business Card")
        + [("Paratik Banka Kartı", "banka", "Türkiye Finans")],
    "uption": [("UPTION Kart", "cuzdan", "Uption")],
    "vakifkatilim": [("VKart Kredi Kartı", "kredi", "Vakıf Katılım"), ("VKart Banka Kartı", "banka", "Vakıf Katılım")],
    "vakifbank": [("VakıfBank " + a, "kredi", [P("VakıfBank"), P("World", ortak=True)]) for a in [
        "Klasik Kart", "Gold Kart", "Platinum Kart", "Platinum Plus", "Platinum Plus Metal", "Platinum One", "Reserve Card", "Private Card",
        "MilPlus Platinum", "MilPlus SKY", "Rail&Miles Kredi Kartı", "Click Kart", "Like Card", "Ace Card", "Express Card", "Recycle Card",
        "Emekli Kart", "Öğretmenim Kredi Kartı", "Kampüs Kart", "Beşiktaş Kart", "Fenerbahçe Kart", "Galatasaray Kart", "Trabzonspor Kart",
        "BusinessCard", "Pro Card", "TarımKart"]]
        + [("VakıfBank Sanal Kart", "sanal_kredi", [P("VakıfBank"), P("World", ortak=True)]), ("VakıfBank Bankomat Kart", "banka", "VakıfBank"),
           ("VakıfBank Ace Card Bankomat", "banka", "VakıfBank"), ("VakıfBank Sanal Bankomat Kart", "sanal_banka", "VakıfBank")],
    "visa": [("Visa", "odeme_agi", "Visa")],
    "vodafone": [("Vodafone Pay", "cuzdan", "Vodafone Pay"), ("Vodafone Hat (Red / Faturasız)", "operator", "Vodafone")],
    "yapikredi": _l("kredi", "World",
                    "Worldcard", "World Gold", "World Platinum", "World Eko", "adios", "adios Premium", "Crystal", "Metal Crystal",
                    "Hepsiburada Premium Worldcard", "Play", "Opet Worldcard", "Koçtaş Ustabilir Worldcard", "Fenerbahçe Worldcard",
                    "World Business", "Verimli Kart")
        + [("World Dijital Kart", "sanal_kredi", "World"), ("TLcard", "banka", "World"), ("Play TLcard", "banka", "World"),
           ("Business TLcard", "banka", "World")],
    "ziraat": _l("kredi_banka", "Bankkart", "Bankkart", "Bankkart Genç", "Bankkart Emekli", "Bankkart Başak")
        + _l("kredi", "Bankkart", "Bankkart Prestij", "Bankkart Prestij Plus", "Bankkart Jest", "Bankkart Jest Gold", "Bankkart Jest Platinum",
             "Bankkart Business")
        + [("Bankkart Banka Kartı", "banka", "Bankkart"), ("Ziraat Kampüs Kart", "banka", "Bankkart")],
    "ziraatdinamik": [("Dinamik Bankkart", "kredi_banka", "Ziraat Dinamik"), ("Ziraat Dinamik Kredi Kartı", "kredi", "Ziraat Dinamik"),
                      ("Ziraat Dinamik Dijital Kredi Kartı", "sanal_kredi", "Ziraat Dinamik")],
    "ziraatkatilim": [("Katılım Bankkart", "kredi_banka", "Ziraat Katılım"), ("Katılım Bankkart Ticari", "kredi_banka", "Ziraat Katılım")],
    "zubizu": [("Zubizu", "sadakat", "Zubizu")],
}

# resmi sitede ayrı bulunamayan, yalnız referans listesinde görülen kartlar (kurumu resmi doğrulanmış olsa da)
REFERANS_KART = {"akbank-axess-gold", "akbank-axess-platinum", "akbank-wings-black", "akbank-axess-business", "akbank-wings-business",
                 "garanti-flexi", "garanti-miles-and-smiles-garanti-bbva-platinum", "garanti-miles-and-smiles-garanti-bbva-diamond-american-express",
                 "garanti-miles-and-smiles-garanti-bbva-prive", "garanti-miles-and-smiles-garanti-bbva-business", "garanti-shop-and-fly-platinum",
                 "garanti-shop-and-fly-business", "garanti-bonus-business", "garanti-paracard-business", "qnb-qnb-fix", "qnb-qnb-first",
                 "qnb-qnb-private", "qnb-cardfinans-go", "qnb-qnb-trendyol-kredi-karti", "qnb-fenerpara", "qnb-gspara",
                 "paycell-paycell-pubg-kart", "paycell-paycell-okulyo-kart", "hayatfinans-hayat-pay-kart", "yapikredi-world-eko",
                 "yapikredi-metal-crystal", "yapikredi-koctas-ustabilir-worldcard", "vakifbank-vakifbank-private-card", "vakifbank-vakifbank-milplus-sky",
                 "vakifbank-vakifbank-ace-card-bankomat", "ziraat-bankkart-business", "enpara-enpara-sirketim-kredi-karti",
                 "teb-teb-bonus-business", "nkolay-passo-taraftar-dijital-banka-karti", "albaraka-albaraka-eflatun-kredi-karti",
                 "albaraka-albaraka-ozel-bankacilik-karti", "albaraka-albaraka-business", "albaraka-hicaz-kart", "alternatif-alternatif-bank-uygunkart",
                 "alternatif-alternatif-bank-world-elite-exclusive", "alternatif-vov-kart", "anadolubank-anadolubank-ozel-bankacilik-worldcard",
                 "odeabank-odeabank-private-card", "odeabank-odeabank-banka-karti", "sekerbank-sekerbank-diamond-visa-signature",
                 "sekerbank-sekerbank-banka-karti", "dunyakatilim-dkart", "dunyakatilim-dunya-katilim-paraf-platinum",
                 "dunyakatilim-dunya-katilim-paraf-business", "emlakkatilim-emlak-katilim-paraf-premium", "emlakkatilim-emlak-katilim-banka-karti",
                 "denizbank-denizbank-ticari-kart", "isbank-maxipara-genclik-kart", "isbank-is-bankasi-standart-bankamatik-karti",
                 "isbank-is-bankasi-ticari-bankamatik-karti", "isbank-privia-kredi-karti", "isbank-maximum-business-kart",
                 "isbank-maximiles-business-kart", "isbank-maximiles-business-startup-kart"}

# cüzdanın kartı dışındaki ödeme yolları (kampanya bunlardan biriyle de olabilir); operatör "kartı" = faturaya yansıtma
ODEME_YOLLARI = {"paycell-paycell": ["kart", "faturana_yansit"], "vodafone-vodafone-pay": ["kart", "faturana_yansit"],
                 "vodafone-vodafone-hat-red-faturasiz": ["faturana_yansit"], "turkcell-turkcell": ["faturana_yansit"],
                 "turktelekom-turk-telekom": ["faturana_yansit"]}

NOTLAR = {
    "papara-papara-card": "Papara sitesi güvenlik kontrolü gösterdi; ad kampanya metinlerinden",
    "teb-teb-classic-card": "TEB kredi kartları 10 Ocak 2027'de Bonus'tan Maximum'a geçiyor (teb.com.tr/maximum-sss)",
    "burgan-on-maximum-kredi-karti": "ON Kredi Kartı Maximum özellikli (on.com.tr kampanyaları)",
    "denizbank-denizbank-kredi-karti": "DenizBank kartları kendi DenizKartım programında; referanstaki 'DenizBonus' resmi sitede yok",
    "amex-american-express-card": "Türkiye'de American Express kartlarını Garanti BBVA çıkarır; Bonus kampanyalarına girer",
    "vodafone-vodafone-pay": "Faturana Yansıt kampanyalarında kart adı Vodafone Pay (sahibinin kararı)",
}


def _programlar(p) -> list[dict]:
    return [{"id": p}] if isinstance(p, str) else list(p)


def derle() -> dict:
    kurumlar = [{"id": i, "ad": a, "tur": t, "kaynak": s, "kampanya_toplaniyor": k, "dogrulama": "referans" if i in REFERANS_KURUM else "resmi"}
                for i, a, t, s, k in KURUMLAR]
    kartlar = []
    for kurum, liste in KARTLAR_HAM.items():
        for ad, tur, prog in liste:
            k = {"id": _id(kurum, ad), "kurum": kurum, "ad": ad, "tur": tur, "segment": _segment(ad), "programlar": _programlar(prog),
                 "aktif": True, "eski_idler": [],
                 "dogrulama": "referans" if kurum in REFERANS_KURUM or _id(kurum, ad) in REFERANS_KART else "resmi"}
            if k["id"] in ODEME_YOLLARI:
                k["odeme_yollari"] = ODEME_YOLLARI[k["id"]]
            if k["id"] in NOTLAR:
                k["not"] = NOTLAR[k["id"]]
            # görünüm: çizilmiş kartın rengi her kartta; resmi görsel ve ağ bulunabildiyse
            k["renk"] = RENK.get(kurum, "#3A3F4B")
            if k["id"] in GORSEL:
                k["gorsel"], ag = GORSEL[k["id"]]
                if ag:
                    k["ag"] = ag
            if k["id"] in GRUP:
                k["grup"] = GRUP[k["id"]]
            kartlar.append(k)
    return {"surum": 1, "uretim": datetime.date.today().isoformat(), "kurumlar": kurumlar, "kartlar": kartlar}


def denetle(h: dict, kampanya_kurumlari: set[str]) -> list[str]:
    """Havuzun kuralları: kimlikler tekil, kurum var ve kartı var, tür bilinen değerlerden, kampanyası toplanan kurumun
    kendi programı kampanyalarda var, görünüm ve referans listeleri bilinen kartlara işaret ediyor."""
    sorun = []
    kurum = {k["id"]: k for k in h["kurumlar"]}
    if len(kurum) != len(h["kurumlar"]):
        sorun.append("tekrarlayan kurum")
    gorulen = set()
    for k in h["kartlar"]:
        if k["id"] in gorulen:
            sorun.append("tekrarlayan kimlik: " + k["id"])
        gorulen.add(k["id"])
        if k["kurum"] not in kurum:
            sorun.append(f"{k['id']}: kurum yok")
            continue
        if k["tur"] not in KART_TURLERI:
            sorun.append(f"{k['id']}: tür {k['tur']}")
        if kurum[k["kurum"]]["kampanya_toplaniyor"] and k["tur"] != "operator":  # operatör hattının kampanyası ayrı (toplanmıyor)
            for p in k["programlar"]:
                if not p.get("ortak") and p["id"] not in kampanya_kurumlari:
                    sorun.append(f"{k['id']}: program {p['id']} kampanyalarda yok")
    for k in h["kurumlar"]:
        if k["tur"] not in KURUM_TURLERI:
            sorun.append(f"{k['id']}: kurum türü {k['tur']}")
        if not any(c["kurum"] == k["id"] for c in h["kartlar"]):
            sorun.append(f"{k['id']}: kartı yok")
    for kid in list(GORSEL) + list(GRUP) + list(GRUP.values()) + list(REFERANS_KART) + list(ODEME_YOLLARI) + list(NOTLAR):
        if kid not in gorulen:
            sorun.append(f"listede bilinmeyen kart: {kid}")
    return sorun


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    h = derle()
    from toplayici.kaynaklar import KAYNAKLAR
    sorun = denetle(h, {k.kurum for k in KAYNAKLAR})
    for s in sorun:
        print("SORUN:", s)
    if sorun:
        sys.exit(1)
    (KOK / "veri" / "kartlar.json").write_text(json.dumps(h, ensure_ascii=False, indent=1), encoding="utf-8")
    ref = sum(k["dogrulama"] == "referans" for k in h["kartlar"])
    print(f"{len(h['kurumlar'])} kurum, {len(h['kartlar'])} kart yazıldı ({ref} kart yalnız referans listesinden)")


if __name__ == "__main__":
    main()
