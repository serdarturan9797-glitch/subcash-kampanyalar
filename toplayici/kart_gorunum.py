"""Kartların görünümü: çizilmiş kart için kurum rengi, resmi görsel ADRESLERİ (görsel GitHub'a konmaz; uygulama bankanın
sitesinden indirir), ödeme ağı ve kart grubu (aynı kampanyaları alan varyantlar kart eklerken tek satırda).

Görsel adresleri bankaların kendi sitelerinden derlendi (3 Aralık 2026). Bulunamayan kart çizilmiş haliyle görünür.
`python -m toplayici.kart_gorunum` → bütün adresleri yoklar (200 ve görsel mi).
"""
import sys
import urllib.request

# çizilmiş kartın varsayılan zemin rengi (kullanıcı değiştirebilir); yaklaşık marka renkleri
RENK = {
    "garanti": "#1B7F4F", "isbank": "#16206B", "yapikredi": "#4B2A87", "akbank": "#D7141A", "vakifbank": "#2BA6DE",
    "ziraat": "#D0101B", "qnb": "#6E1E6E", "teb": "#00843D", "enpara": "#5C2D91", "nkolay": "#2D3BE6", "burgan": "#0B2341",
    "hayatfinans": "#0E7C55", "papara": "#141414", "paycell": "#1E1E1E", "tami": "#9BE15D", "uption": "#F0502B",
    "tkpay": "#121212", "vodafonepay": "#E60000", "pep": "#4B2C83", "iyzico": "#1E64FF", "pokus": "#2B2B2B",
}

_G = "https://www.garantibbva.com.tr/content/dam/public-website/kendim-icin/urun-sayfalar-banner/kartlar/kartlar-2026/"
_M = "https://www.maximum.com.tr/contentmanagement/PublishingImages/kartgorselleri/"
_Y = "https://assets.yapikredi.com.tr/WebSite/_assets/img/cards/"
_V = "https://kampanyaimages.vakifbank.com.tr/WebImages/Assets/Uploads/CardImages/"

# kart kimliği → (resmi görsel adresi, ödeme ağı ya da None)
GORSEL = {
    "garanti-bonus-card": (_G + "Bonus_Classic_MC_720x454px.png", "mastercard"),
    "garanti-bonus-gold": (_G + "Bonus_Gold_MC_720x454px.png", "mastercard"),
    "garanti-bonus-platinum": (_G + "Bonus_Platinum_MC_720x454px_720x454px.png", "mastercard"),
    "garanti-bonus-troy": (_G + "Bonus_Classic_TROY_720x454px.png", "troy"),
    "garanti-bonus-gold-troy": (_G + "Bonus_Gold_TROY_720x454px.png", "troy"),
    "garanti-bonus-platinum-troy": (_G + "Bonus_Platinum_TROY_720x454px.png", "troy"),
    "garanti-bonus-platinum-biyometrik": (_G + "Bonus_Platinum_Biyometrik_MC_720x454px.png", "mastercard"),
    "garanti-bonus-platinum-dinamik": (_G + "Bonus_Platinum_Dinamik_MC_720x454px.png", "mastercard"),
    "garanti-bonus-diji": (_G + "Bonus_Diji_MC_720x454px.png", "mastercard"),
    "garanti-bonus-genc": (_G + "Bonus_Genc_MC_720x454px.png", "mastercard"),
    "garanti-bonus-cool": (_G + "Bonus_Cool_MC_ON_2_720x454px.png", "mastercard"),
    "garanti-emeklilere-bonus": (_G + "Emeklilere_Bonus_TROY_720x454px.png", "troy"),
    "garanti-bonus-flexi": (_G + "Bonus_Flexi_MC_720x454px.png", "mastercard"),
    "garanti-bonus-flexi-troy": (_G + "Bonus_Flexi_TROY_720x454px.png", "troy"),
    "garanti-money-bonus": (_G + "Money_Bonus_VISA_720x454px.png", "visa"),
    "garanti-bonus-american-express": (_G + "Bonus_American_Express_720x454px.png", "amex"),
    "garanti-seffaf-bonus": (_G + "Seffaf_Bonus_MC_720x454px.png", "mastercard"),
    "garanti-aynali-bonus": (_G + "Aynali_Bonus_MC_720x454px.png", "mastercard"),
    "garanti-altin-bonus": (_G + "Altin_Bonus_VISA_720x454px.png", "visa"),
    "garanti-cevreci-bonus": (_G + "Cevreci_Bonus_MC_720x454px.png", "mastercard"),
    "garanti-bjk-bonus": (_G + "BJK_Bonus_MC_720x454px.png", "mastercard"),
    "garanti-fenerbahce-bonus": (_G + "FB_Bonus_VISA_720x454px.png", "visa"),
    "garanti-trabzonspor-bonus": (_G + "TS_Bonus_MC_720x454px.png", "mastercard"),
    "garanti-miles-and-smiles-garanti-bbva": (_G + "MS_Platinum_MC_720x454px.png", "mastercard"),
    "garanti-shop-and-fly": (_G + "SF_Platinum_MC_720x454px.png", "mastercard"),
    "garanti-garanti-bbva-american-express-card": (_G + "American_Express_Bireysel_Green_Metal_Olmayan_720x454px.png", "amex"),
    "garanti-bonus-sanal-kart": (_G + "Bonus_Sanal_TROY_720x454px.png", "troy"),
    "garanti-paracard-bonus": (_G + "Paracard_Bonus_MC_720x454px.png", "mastercard"),
    "garanti-paracard-bonus-platinum": (_G + "Paracard_Bonus_Platinum_VISA_720x454px.png", "visa"),
    "garanti-paracard-bonus-troy": (_G + "Paracard_Bonus_TROY_720x454px.png", "troy"),
    "garanti-bonus-genc-paracard": (_G + "Paracard_Bonus_Genc_MC_720x454px.png", "mastercard"),
    "garanti-paracard-bonus-cool": (_G + "Bonus_Cool_Paracard_MC_ON_2_720x454px.png", "mastercard"),
    "garanti-paracard-bonus-sanal": (_G + "Paracard_Bonus_SANAL_720x454px.png", None),
    "isbank-maximum-kart": (_M + "maximum-kart_527x331.png", None),
    "isbank-maximum-gold-kart": (_M + "maximum-gold_527x331.png", None),
    "isbank-maximum-platinum-kart": (_M + "maximum-platinum-kart_527x331.png", None),
    "isbank-maximum-genc-kart": (_M + "maximum_genc.jpg", None),
    "isbank-maximum-aidatsiz-kart": (_M + "maximum-aidatsiz-kart_527x331.png", None),
    "isbank-maximum-sanal-kart": (_M + "maximum-sanal-kart_527x331.png", None),
    "isbank-maximum-pati-kart": (_M + "maximum-pati-kart_527x331.png", None),
    "isbank-maxsticker-kart": (_M + "BAN-12485_MaxSticker_527x331.png", None),
    "isbank-maximum-tema-kart": (_M + "maximumtemakart_agac_527x331.png", None),
    "isbank-maximum-gaming-kart": (_M + "maximumgaming_240x151.png", None),
    "isbank-is-bankasi-bankamatik-karti": (_M + "bankamatikkart_240x151.png", None),
    "yapikredi-worldcard": (_Y + "world_classic.png", None),
    "yapikredi-world-gold": (_Y + "world_gold.png", None),
    "yapikredi-world-platinum": (_Y + "world_platinium.png", None),
    "yapikredi-adios": (_Y + "world_adios.png", None),
    "yapikredi-adios-premium": (_Y + "world_adios_premium.png", None),
    "yapikredi-crystal": (_Y + "world_cyrastal.png", None),
    "yapikredi-hepsiburada-premium-worldcard": (_Y + "world_hespiburada.png", None),
    "yapikredi-play": (_Y + "world_play.png", None),
    "yapikredi-opet-worldcard": (_Y + "world_opet.png", None),
}
for _ad, _dosya in {
    "klasik-kart": "klasik-kart", "gold-kart": "gold-kart", "platinum-kart": "platinum-kart", "platinum-plus": "platinum-plus",
    "platinum-plus-metal": "platinum-plus-metal", "platinum-one": "platinum-one", "reserve-card": "reserve-card",
    "milplus-platinum": "milplus-platinum", "rail-and-miles-kredi-karti": "railmiles-kredi-karti", "click-kart": "click-kart",
    "like-card": "like-card", "ace-card": "ace-card", "express-card": "express-card", "recycle-card": "recycle-card",
    "emekli-kart": "emekli-kart", "ogretmenim-kredi-karti": "ogretmenim-kredi-karti", "besiktas-kart": "besiktas-kart",
    "fenerbahce-kart": "fenerbahce-kart", "galatasaray-kart": "galatasaray-kart", "trabzonspor-kart": "trabzonspor-kart",
    "sanal-kart": "sanal-kart", "sanal-bankomat-kart": "sanal-bankomat-kart",
}.items():
    GORSEL["vakifbank-vakifbank-" + _ad] = (_V + _dosya + ".png", None)

# kart grubu: kart eklerken aynı kampanyaları alan varyantlar tek satırda ("Bonus Card (Mastercard / Troy)")
GRUP = {
    "garanti-bonus-troy": "garanti-bonus-card", "garanti-bonus-gold-troy": "garanti-bonus-gold",
    "garanti-bonus-platinum-troy": "garanti-bonus-platinum", "garanti-bonus-platinum-biyometrik": "garanti-bonus-platinum",
    "garanti-bonus-platinum-dinamik": "garanti-bonus-platinum", "garanti-bonus-flexi-troy": "garanti-bonus-flexi",
    "garanti-paracard-bonus-troy": "garanti-paracard-bonus",
    "ziraat-bankkart-jest-gold": "ziraat-bankkart-jest", "ziraat-bankkart-jest-platinum": "ziraat-bankkart-jest",
    "ziraat-bankkart-prestij-plus": "ziraat-bankkart-prestij",
    "vakifbank-vakifbank-platinum-plus-metal": "vakifbank-vakifbank-platinum-plus",
}


def yokla():
    """Bütün görsel adreslerini yoklar: 200 ve içerik türü görsel olmalı."""
    sys.stdout.reconfigure(encoding="utf-8")
    bozuk = 0
    for kid, (url, _) in GORSEL.items():
        try:
            istek = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 Chrome/131"}, method="GET")
            with urllib.request.urlopen(istek, timeout=30) as y:
                ok = y.status == 200 and y.headers.get("Content-Type", "").startswith("image/")
        except Exception:  # noqa: BLE001
            ok = False
        if not ok:
            bozuk += 1
            print("BOZUK:", kid, url)
    print(f"{len(GORSEL) - bozuk}/{len(GORSEL)} görsel erişilebilir")
    return bozuk


if __name__ == "__main__":
    sys.exit(1 if yokla() else 0)
