"""SubCash kart havuzu: kurumlar ve kartları (bankaların kendi sitelerinden derlendi). `python -m toplayici.kartlar` → veri/kartlar.json

Kampanyalar karta değil kart PROGRAMINA verilir (Bonus kampanyası bütün Bonus kartlarına). Program kimliği, kampanyalar.json'daki
`kurum` adının aynısıdır. Bir kartın programı tarihle değişebilir (TEB: 10 Ocak 2027'de Bonus'tan Maximum'a).
Kart kimlikleri ASLA yeniden kullanılmaz ve silinmez: kalkan kart `aktif: false`, birleşen kart `eski_idler` ile yönlendirilir.
"""
import datetime
import json
import re
import sys
from pathlib import Path

from toplayici.kart_gorunum import GORSEL, GRUP, RENK

KOK = Path(__file__).resolve().parent.parent

# tür: banka | katilim | dijital_banka | cuzdan
KURUMLAR = [
    # id, ad, tür, site, kampanyası toplanıyor mu
    ("garanti", "Garanti BBVA", "banka", "https://www.garantibbva.com.tr/kartlar/kredi-kartlari", True),
    ("isbank", "İş Bankası", "banka", "https://www.maximum.com.tr/kartlar", True),
    ("yapikredi", "Yapı Kredi", "banka", "https://www.yapikredi.com.tr/kartlar/kredi-kartlari", True),
    ("akbank", "Akbank", "banka", "https://www.akbank.com/kartlar/kredi-kartlari", True),
    ("vakifbank", "VakıfBank", "banka", "https://www.vakifkart.com.tr/kartlarimiz", True),
    ("ziraat", "Ziraat Bankası", "banka", "https://www.bankkart.com.tr/kartlar", True),
    ("qnb", "QNB", "banka", "https://www.qnbcard.com.tr/kartlar", True),
    ("teb", "TEB", "banka", "https://www.teb.com.tr/kartlar/", True),
    ("enpara", "Enpara", "dijital_banka", "https://www.enpara.com/kredi-karti", True),
    ("nkolay", "N Kolay", "dijital_banka", "https://www.nkolay.com/kartlar", True),
    ("burgan", "ON Dijital (Burgan Bank)", "dijital_banka", "https://on.com.tr/", True),
    ("hayatfinans", "Hayat Finans", "katilim", "https://hayatfinans.com.tr/kartlar", True),
    ("papara", "Papara", "cuzdan", "https://www.papara.com/", True),
    ("paycell", "Paycell", "cuzdan", "https://paycell.com.tr/paycell-kart", True),
    ("tami", "Tami", "cuzdan", "https://www.tami.com.tr/tami-kart", True),
    ("uption", "Uption", "cuzdan", "https://www.uption.com.tr/uption-kart", True),
    ("tkpay", "TKPAY", "cuzdan", "https://tkpay.com/tr", True),
    ("vodafonepay", "Vodafone Pay", "cuzdan", "https://www.vodafonepay.com.tr/vodafone-pay-kart", True),
    ("pep", "PeP", "cuzdan", "https://www.peple.com.tr/", True),
    ("iyzico", "iyzico", "cuzdan", "https://www.iyzico.com/", True),
    ("pokus", "Pokus", "cuzdan", "https://pokus.com.tr/pokus-kart", True),
]

# kart türü: kredi | sanal_kredi | banka | sanal_banka | on_odemeli | cuzdan (kart + Faturana Yansıt gibi ödeme yolları)
# segment: standart | gold | platinum | premium | genc | aidatsiz | emekli | taraftar
TEB_KREDI = [("TEB", None, None), ("Bonus", None, "2027-01-09"), ("Maximum", "2027-01-10", None)]


def _segment(ad: str) -> str:
    a = ad.lower()
    if re.search(r"genç|öğrenci|kampüs|üniversi|click|like card|ace card|cool", a):
        return "genc"
    if re.search(r"emekli", a):
        return "emekli"
    if re.search(r"bjk|beşiktaş|fenerbahçe|galatasaray|trabzonspor|göztepe|samsunspor|büyük kulüp|passo taraftar", a):
        return "taraftar"
    if re.search(r"aidatsız|free kart|sade kart|enpara kredi", a):
        return "aidatsiz"
    if re.search(r"black|private|privus|privia|reserve|infinite|signature|elite|priority|crystal|premium|metal|\bone\b|select", a):  # "\bone": Vodafone değil, Platinum One
        return "premium"
    if "platinum" in a:
        return "platinum"
    if "gold" in a:
        return "gold"
    return "standart"


def _id(kurum: str, ad: str) -> str:
    t = ad.replace("İ", "i").replace("I", "ı").lower().translate(str.maketrans("çğıöşüâ", "cgiosua")).replace("&", " and ").replace("+", " plus ")
    return kurum + "-" + re.sub(r"[^a-z0-9]+", "-", t).strip("-")


KARTLAR_HAM = {
    # kurum: [(ad, tür, programlar)]  — programlar: str ya da [(program, başlangıç, bitiş)]
    "garanti": [(a, "kredi", "Bonus") for a in [
        "Bonus Card", "Bonus Gold", "Bonus Platinum", "Bonus Troy", "Bonus Gold Troy", "Bonus Platinum Troy", "Bonus Platinum Biyometrik",
        "Bonus Platinum Dinamik", "Bonus Diji", "Bonus Genç", "Bonus Cool", "Emeklilere Bonus", "Bonus Flexi", "Bonus Flexi Troy", "Money Bonus",
        "Bonus American Express", "Şeffaf Bonus", "Aynalı Bonus", "Altın Bonus", "Çevreci Bonus", "BJK Bonus", "Fenerbahçe Bonus",
        "Trabzonspor Bonus", "Miles&Smiles Garanti BBVA", "Shop&Fly", "Garanti BBVA American Express Card"]]
        + [("Bonus Sanal Kart", "sanal_kredi", "Bonus")]
        + [(a, "banka", "Bonus") for a in ["Paracard Bonus", "Paracard Bonus Platinum", "Paracard Bonus Troy", "Bonus Genç Paracard", "Paracard Bonus Cool"]]
        + [("Paracard Bonus Sanal", "sanal_banka", "Bonus")],
    "isbank": [(a, "kredi", "Maximum") for a in [
        "Maximum Kart", "Maximum Gold Kart", "Maximum Platinum Kart", "Maximum Genç Kart", "Maximum Aidatsız Kart", "Maximum Pati Kart",
        "MaxSticker Kart", "Maximum TEMA Kart", "Maximum Fenerbahçe Kart", "Trabzonspor Maximum Kart", "Maximum Göztepe Kart",
        "Maximum Samsunspor Kart", "Büyük Kulüp Platinum Kart", "Maximiles Kredi Kartı", "Maximiles Select Kredi Kartı", "Maximiles Black Kart",
        "Privia Black Kredi Kartı", "MercedesCard"]]
        + [("Maximum Sanal Kart", "sanal_kredi", "Maximum")]
        + [(a, "on_odemeli", "Maximum") for a in ["Maximum Gaming Kart", "MaxiPara Kart", "Doğasever MaxiPara Kart", "1907 Fenerbahçe Maximum Gaming Kart"]]
        + [("İş Bankası Bankamatik Kartı", "banka", "Maximum"), ("Dijital Bankamatik Kartı", "sanal_banka", "Maximum")],
    "yapikredi": [(a, "kredi", "World") for a in [
        "Worldcard", "World Gold", "World Platinum", "adios", "adios Premium", "Crystal", "Hepsiburada Premium Worldcard", "Play",
        "Opet Worldcard", "Fenerbahçe Worldcard"]]
        + [("World Dijital Kart", "sanal_kredi", "World"), ("TLcard", "banka", "World"), ("Play TLcard", "banka", "World")],
    "akbank": [(a, "kredi", "Axess") for a in ["Axess", "Axess Öğrenci", "Free Kart", "Wings", "Wings Private Kart", "Wings Privus Kart"]]
        + [("Wings Sanal Kart", "sanal_kredi", "Axess"), ("Akbank Kart", "banka", "Axess")],
    "vakifbank": [("VakıfBank " + a, "kredi", "VakıfBank") for a in [
        "Klasik Kart", "Gold Kart", "Platinum Kart", "Platinum Plus", "Platinum Plus Metal", "Platinum One", "Reserve Card", "MilPlus Platinum",
        "Rail&Miles Kredi Kartı", "Click Kart", "Like Card", "Ace Card", "Express Card", "Recycle Card", "Emekli Kart", "Öğretmenim Kredi Kartı",
        "Kampüs Kart", "Beşiktaş Kart", "Fenerbahçe Kart", "Galatasaray Kart", "Trabzonspor Kart"]]
        + [("VakıfBank Sanal Kart", "sanal_kredi", "VakıfBank"), ("VakıfBank Bankomat Kart", "banka", "VakıfBank"),
           ("VakıfBank Sanal Bankomat Kart", "sanal_banka", "VakıfBank")],
    "ziraat": [(a, "kredi", "Bankkart") for a in [
        "Bankkart", "Bankkart Genç", "Bankkart Prestij", "Bankkart Prestij Plus", "Bankkart Jest", "Bankkart Jest Gold", "Bankkart Jest Platinum",
        "Bankkart Emekli", "Bankkart Başak"]]
        + [("Bankkart Banka Kartı", "banka", "Bankkart"), ("Ziraat Kampüs Kart", "banka", "Bankkart")],
    "qnb": [("QNB Kredi Kartı", "kredi", "QNB"), ("QNB Kredi Kartı Sanal Kart", "sanal_kredi", "QNB"),
            ("Miles&Smiles QNB Kredi Kartı", "kredi", "QNB"), ("QNB Trabzonspor Kredi Kartı", "kredi", "QNB"),
            ("QNB Nakit Banka Kartı", "banka", "QNB")],
    "teb": [(a, "kredi", TEB_KREDI) for a in [
        "TEB Classic Card", "TEB She Card", "TEB Platinum Card", "TEB Marifetli Card", "TEB Infinite Card", "TEB Emekli Card", "TEB Sade Kart",
        "TEB Signature Card", "TEB Yıldız Priority Card", "TEB Özel World Elite Card", "ÜniversiTEB Card", "CEPTETEB Dijital Kredi Kartı"]]
        + [("TEB Sanal Kart", "sanal_kredi", TEB_KREDI), ("TEB Banka Kartı", "banka", "TEB"), ("CEPTETEB Banka Kartı", "banka", "TEB")],
    "enpara": [("Enpara Kredi Kartı", "kredi", "Enpara"), ("Enpara Sanal Kredi Kartı", "sanal_kredi", "Enpara"),
               ("Encard", "banka", "Enpara"), ("Encard Genç", "banka", "Enpara")],
    "nkolay": [("N Kolay Banka Kartı", "banka", "N Kolay"), ("N Kolay Sanal Kart", "sanal_banka", "N Kolay"),
               ("Passo Taraftar Kart", "on_odemeli", "N Kolay")],
    "burgan": [("ON Kredi Kartı", "kredi", "ON Dijital"), ("ON Banka Kartı", "banka", "ON Dijital")],
    "hayatfinans": [("Hayat Finans Banka Kartı", "banka", "Hayat Finans"), ("Biz Kart", "banka", "Hayat Finans")],
    "papara": [("Papara Card", "cuzdan", "Papara")],
    "paycell": [("Paycell", "cuzdan", "Paycell")],
    "tami": [("Tami Kart", "cuzdan", "Tami")],
    "uption": [("UPTION Kart", "cuzdan", "Uption")],
    "tkpay": [("TKPAY Kart", "cuzdan", "TKPAY")],
    "vodafonepay": [("Vodafone Pay", "cuzdan", "Vodafone Pay")],
    "pep": [("PeP Visa Kart", "cuzdan", "Pep"), ("PeP Visa Sanal Kart", "cuzdan", "Pep"), ("PeP Pegasus BolBol Kart", "cuzdan", "Pep"),
            ("PeP Troy Kart", "cuzdan", "Pep")],
    "iyzico": [("iyzico Kart", "cuzdan", "iyzico")],
    "pokus": [("Pokus Kart", "cuzdan", "Pokus")],
}

# cüzdanın kartı dışındaki ödeme yolları (kampanya bunlardan biriyle de olabilir): kartın adı yine cüzdanın adıdır
ODEME_YOLLARI = {"paycell": ["kart", "faturana_yansit"], "vodafonepay": ["kart", "faturana_yansit"]}

# derlenirken bir şüphesi kalan kartlar: uygulamada "kontrol" diye görünmez, yalnız havuzu düzeltirken bakılır
NOTLAR = {
    "garanti-garanti-bbva-american-express-card": "Bonus programına dahil olduğu sayfada açık yazmıyor",
    "papara-papara-card": "Papara sitesi güvenlik kontrolü gösterdi; ad kampanya metinlerinden",
    "teb-teb-classic-card": "TEB kredi kartları 10 Ocak 2027'de Bonus'tan Maximum'a geçiyor (teb.com.tr/maximum-sss)",
}


def _programlar(p) -> list[dict]:
    if isinstance(p, str):
        return [{"id": p}]
    return [{k: v for k, v in (("id", i), ("baslangic", b), ("bitis", s)) if v} for i, b, s in p]


def derle() -> dict:
    kurumlar = [{"id": i, "ad": a, "tur": t, "kaynak": s, "kampanya_toplaniyor": k} for i, a, t, s, k in KURUMLAR]
    kartlar = []
    for kurum, liste in KARTLAR_HAM.items():
        for ad, tur, prog in liste:
            k = {"id": _id(kurum, ad), "kurum": kurum, "ad": ad, "tur": tur, "segment": _segment(ad), "programlar": _programlar(prog),
                 "aktif": True, "eski_idler": []}
            if kurum in ODEME_YOLLARI:
                k["odeme_yollari"] = ODEME_YOLLARI[kurum]
            if k["id"] in NOTLAR:
                k["not"] = NOTLAR[k["id"]]
            # görünüm: çizilmiş kartın rengi her kartta; resmi görsel ve ağ bulunabildiyse
            k["renk"] = RENK.get(kurum)
            if k["id"] in GORSEL:
                k["gorsel"], ag = GORSEL[k["id"]]
                if ag:
                    k["ag"] = ag
            if k["id"] in GRUP:
                k["grup"] = GRUP[k["id"]]
            kartlar.append(k)
    return {"surum": 1, "uretim": datetime.date.today().isoformat(), "kurumlar": kurumlar, "kartlar": kartlar}


def denetle(h: dict, kampanya_kurumlari: set[str]) -> list[str]:
    """Havuzun kuralları: kimlikler tekil, kurum var, program kampanya kurumlarından biri, tür / segment bilinen değerlerden."""
    sorun = []
    kids = {k["id"] for k in h["kurumlar"]}
    gorulen = set()
    for k in h["kartlar"]:
        if k["id"] in gorulen:
            sorun.append("tekrarlayan kimlik: " + k["id"])
        gorulen.add(k["id"])
        if k["kurum"] not in kids:
            sorun.append(f"{k['id']}: kurum yok")
        if k["tur"] not in {"kredi", "sanal_kredi", "banka", "sanal_banka", "on_odemeli", "cuzdan"}:
            sorun.append(f"{k['id']}: tür {k['tur']}")
        for p in k["programlar"]:
            if p["id"] not in kampanya_kurumlari:
                sorun.append(f"{k['id']}: program {p['id']} kampanyalarda yok")
    for kid in list(GORSEL) + list(GRUP) + list(GRUP.values()):
        if kid not in gorulen:
            sorun.append(f"görünümde bilinmeyen kart: {kid}")
    for k in h["kurumlar"]:
        if k["kampanya_toplaniyor"] and not any(c["kurum"] == k["id"] for c in h["kartlar"]):
            sorun.append(f"{k['id']}: kartı yok")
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
    print(f"{len(h['kurumlar'])} kurum, {len(h['kartlar'])} kart yazıldı")


if __name__ == "__main__":
    main()
