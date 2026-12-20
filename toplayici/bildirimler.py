"""SubCash "Eksik bildir": uygulamadan Google Form'la gelen bildirimleri işler.

- Formun yanıt tablosu (Google E-Tablolar → Dosya → Paylaş → Web'de yayınla → CSV) adresi ortam değişkeni
  `BILDIRIM_CSV`'den okunur (GitHub'da "secret"; depoya yazılmaz, yanıtlar herkese açık olmasın).
- "Eksik kampanya": kampanya toplananlar arasında zaten varsa `zaten_havuzda`; süresi geçmişse `suresi_doldu`;
  yoksa bildirilen bilgiyle `kampanyalar.json`'a eklenir (`kontrol`: kullanıcı bildirdi) → `havuza_eklendi`.
- "Fiyat yanlış" (2026-12-21): `alindi`; `veri/fiyat/bildirilen.json`'a yazılır, aylık fiyat görevi sahibine "onay bekleyen" listesinde gösterir.
- "Hatalı bilgi": `alindi` (sahibi inceler; kararını `veri/bildirim.json` → `durumlar` → `elle: true` ile yazar).
- Sonuç `veri/bildirim.json`'a yazılır: `form` (uygulamanın açacağı formun adresi ve alan kimlikleri; sahibi bir kez doldurur)
  ve `durumlar` (bildirim no → durum). Uygulama bu dosyayı havuzla birlikte indirir.
Kişisel bilgi yoktur: bildirimde yalnız kampanya bilgisi ve rastgele bir numara (SB-XXXXXX) bulunur.
"""
import csv
import datetime
import difflib
import io
import json
import os
import re
import urllib.request

from .ayirici import KOK, kucuk, sayi, servisler

DOSYA = KOK / "veri" / "bildirim.json"
NO = re.compile(r"SB-[A-Z2-9]{6}")

# formdaki soru başlıklarının başı → alan (sıra önemli değil)
BASLIKLAR = {
    "bildirim no": "no", "tür": "tur", "kart programı": "program", "kampanya adı": "baslik", "servisler": "servisler",
    "ödül": "odul", "limit": "limit", "aylık limit": "limit", "bitiş": "bitis", "kaynak": "kaynak", "açıklama": "not", "not": "not",
    "paket": "paket", "dönem": "donem", "doğru fiyat": "fiyat", "ödeme yeri": "yer",
}


def oku_dosya() -> dict:
    if DOSYA.exists():
        return json.loads(DOSYA.read_text(encoding="utf-8"))
    return {"surum": 1, "form": {"adres": "", "alanlar": {}}, "durumlar": {}}


def yanitlar(metin: str) -> list[dict]:
    """CSV yanıt tablosu → [{alan: değer}] (başlıkları tanınmayan sütunlar atlanır)."""
    satirlar = list(csv.reader(io.StringIO(metin)))
    if not satirlar:
        return []
    alanlar = []
    for b in satirlar[0]:
        k = kucuk(b.strip())
        alanlar.append(next((v for a, v in sorted(BASLIKLAR.items(), key=lambda x: -len(x[0])) if k.startswith(a)), None))
    sonuc = []
    for s in satirlar[1:]:
        r = {a: (s[i].strip() if i < len(s) else "") for i, a in enumerate(alanlar) if a}
        if NO.fullmatch(r.get("no", "")):
            sonuc.append(r)
    return sonuc


def _odul(t: str) -> dict:
    o = {"tur": "NAKIT", "birim": "TL", "deger_tipi": None, "oran": None, "tutar": None}
    if "bonus" in kucuk(t) or "puan" in kucuk(t):
        o["tur"] = "PUAN"
    if m := re.search(r"%\s*(\d+(?:[.,]\d+)?)", t):
        o["deger_tipi"], o["oran"] = "YUZDE", sayi(m.group(1))
    elif m := re.search(r"(\d[\d.,]*)\s*(?:tl|₺)", kucuk(t)):
        o["deger_tipi"], o["tutar"] = "SABIT", sayi(m.group(1))
    return o


def _tl(t: str) -> float | None:
    m = re.search(r"(\d[\d.,]*)", t or "")
    return sayi(m.group(1)) if m else None


def _tarih(t: str) -> str | None:
    t = (t or "").strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", t):
        return t
    if m := re.fullmatch(r"(\d{1,2})[./](\d{1,2})[./](\d{4})", t):
        return datetime.date(int(m.group(3)), int(m.group(2)), int(m.group(1))).isoformat()
    return None


def kayit(r: dict, bugun: datetime.date) -> dict:
    """Bildirilen eksik kampanya → kampanyalar.json kaydı (alanlar toplayıcınınkiyle aynı)."""
    metin = " ".join([r.get("baslik", ""), r.get("servisler", "")])
    sv = servisler(kucuk(metin))
    aylik = _tl(r.get("limit", ""))
    return {
        "id": "bildirim:" + r["no"],
        "kurum": r.get("program", "").strip(),
        "baslik": r.get("baslik", "").strip() or "Bildirilen kampanya",
        "kaynak": r.get("kaynak", "").strip(),
        "gorsel": None,
        "servisler": sv,
        "magaza_kampanyasi": [],
        "odul": _odul(r.get("odul", "")),
        "limitler": {"toplam_tavan": None, "aylik_tavan": aylik, "islem_tavani": None, "harcama_tabani": None, "en_az_harcama": None,
                     "tek_islemde": False, "aylik_islem_siniri": None, "musteri_basina_bir_kez": False, "ilk_harcama": False,
                     "yenilenme": "AYLIK" if aylik else None},
        "donem": {"baslangic": bugun.isoformat(), "bitis": _tarih(r.get("bitis", ""))},
        "kanal": {"kanallar": ["direct"], "yalniz_web": False, "not": None},
        "uygunluk": {"yeni_musteri": False, "servise_yeni": False, "odeme_yolu": None, "operator": None, "katilim_gerekli": False,
                     "kimlik_dogrulama": False, "on_kosul": None, "kart_notu": None, "birlesmez": False},
        "odeme": {"tip": None, "gun": None, "is_gunu": False, "tarih": None},
        "kosullar": [x for x in [r.get("not", "").strip()] if x],
        "kontrol": ["kullanıcı bildirdi, toplayıcı doğrulamadı"],
        "bitti": False,
        "ilgi": "bildirim",
    }


def _ayni_kurum(a: str, b: str) -> bool:
    return kucuk(a).replace(" ", "") == kucuk(b).replace(" ", "")


def havuzda(r: dict, kampanyalar: list[dict]) -> dict | None:
    """Toplanan kampanyalardan bildirilenle aynı olanı (aynı kurum; başlığı benzer ya da aynı servis ve aynı değer)."""
    yeni = kayit(r, datetime.date.today())
    for k in kampanyalar:
        if k.get("ilgi") == "bildirim" or not _ayni_kurum(k["kurum"], yeni["kurum"]):
            continue
        benzer = difflib.SequenceMatcher(None, kucuk(k["baslik"]), kucuk(yeni["baslik"])).ratio() >= .6
        o1, o2 = k["odul"], yeni["odul"]
        ayni_deger = o2["deger_tipi"] and o1["deger_tipi"] == o2["deger_tipi"] and (o1["oran"], o1["tutar"]) == (o2["oran"], o2["tutar"])
        ortak_servis = set(k["servisler"]) & set(yeni["servisler"])
        if benzer or (ortak_servis and ayni_deger):
            return k
    return None


def isle(sonuc: dict, csv_metni: str | None, bugun: datetime.date | None = None) -> dict:
    """kampanyalar.json sonucuna bildirilen eksikleri ekler, bildirim.json'u günceller; güncel bildirim.json'u döndürür."""
    bugun = bugun or datetime.date.today()
    dosya = oku_dosya()
    durumlar = dosya.setdefault("durumlar", {})
    if csv_metni is None:
        # yanıt tablosu bu kez okunamadı: önceki çalışmada eklenen bildirimler havuzda kalsın (süresi geçmediyse)
        onceki = KOK / "veri" / "kampanyalar.json"
        if onceki.exists():
            for k in json.loads(onceki.read_text(encoding="utf-8")).get("kampanyalar", []):
                no = k["id"].removeprefix("bildirim:")
                if k.get("ilgi") == "bildirim" and durumlar.get(no, {}).get("durum") == "havuza_eklendi"                         and not (k["donem"]["bitis"] and k["donem"]["bitis"] < bugun.isoformat()):
                    sonuc["kampanyalar"].append(k)
        return dosya
    fyol = KOK / "veri" / "fiyat" / "bildirilen.json"
    fiyat_bildirimleri = json.loads(fyol.read_text(encoding="utf-8")) if fyol.exists() else {}
    for r in yanitlar(csv_metni):
        no = r["no"]
        eski = durumlar.get(no) or {}
        if eski.get("elle"):
            # sahibinin kararı; eklenmiş bir eksik kampanya kararla da havuzda kalır
            if eski.get("durum") == "havuza_eklendi" and kucuk(r.get("tur", "")).startswith("eksik"):
                sonuc["kampanyalar"].append(kayit(r, bugun))
            continue
        if kucuk(r.get("tur", "")).startswith("fiyat"):
            durumlar[no] = {"durum": "alindi", "not": None, "tarih": eski.get("tarih") or bugun.isoformat()}
            fiyat_bildirimleri[no] = {k: r.get(k, "") for k in ("baslik", "paket", "donem", "fiyat", "yer", "not")} | {"tarih": eski.get("tarih") or bugun.isoformat()}
            continue
        if not kucuk(r.get("tur", "")).startswith("eksik"):
            durumlar[no] = {"durum": "alindi", "not": None, "tarih": eski.get("tarih") or bugun.isoformat()}
            continue
        bitis = _tarih(r.get("bitis", ""))
        if bitis and bitis < bugun.isoformat():
            durumlar[no] = {"durum": "suresi_doldu", "not": None, "tarih": bugun.isoformat()}
            continue
        if not r.get("program", "").strip():
            durumlar[no] = {"durum": "reddedildi", "not": "kart programı yazılmamış", "tarih": bugun.isoformat()}
            continue
        var = havuzda(r, sonuc["kampanyalar"])
        if var:
            durumlar[no] = {"durum": "zaten_havuzda", "not": f"{var['kurum']} · {var['baslik']}", "tarih": eski.get("tarih") or bugun.isoformat()}
        else:
            sonuc["kampanyalar"].append(kayit(r, bugun))
            durumlar[no] = {"durum": "havuza_eklendi", "not": None, "tarih": eski.get("tarih") or bugun.isoformat()}
    fyol.parent.mkdir(parents=True, exist_ok=True)
    fyol.write_text(json.dumps(fiyat_bildirimleri, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    dosya["guncelleme"] = bugun.isoformat()
    return dosya


def indir_csv() -> str | None:
    adres = os.environ.get("BILDIRIM_CSV", "").strip()
    if not adres:
        print("Bildirimler: BILDIRIM_CSV yok, atlandı")
        return None
    try:
        with urllib.request.urlopen(urllib.request.Request(adres, headers={"User-Agent": "SubCash toplayici"}), timeout=30) as y:
            return y.read().decode("utf-8-sig")
    except Exception as e:  # yanıt tablosu okunamazsa eski durumlar kalır
        print(f"UYARI: bildirim yanıtları okunamadı: {e}")
        return None


def yaz(dosya: dict) -> None:
    DOSYA.write_text(json.dumps(dosya, ensure_ascii=False, indent=1), encoding="utf-8")
