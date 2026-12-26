"""Servis kataloğunun aylık fiyat okuması (2026-12-20): Türkiye web, App Store TR ve Google Play TR.

  python -m toplayici.fiyatlar                 hepsini oku, karşılaştır, rapor yaz
  python -m toplayici.fiyatlar Netflix Canva   yalnız bu servisler
  python -m toplayici.fiyatlar --okumadan      son okumadan yeniden karşılaştır

Girdi : veri/servisler.json (yayındaki katalog), toplayici/fiyat_kaynaklari.json (servis → sayfalar)
Çıktı : veri/fiyat/okuma.json, veri/fiyat/oneri.json, veri/fiyat/rapor.md. YAYINDAKİ KATALOĞA YAZMAZ.

Kurallar: TL olmayan fiyat alınmaz. Dönemi ya da paketi belli olmayan fiyat tahmin edilmez, "belirsiz" kalır. Google Play'in genel sayfası
yalnız aralık verir; paket fiyatı sayılmaz. Okunamayan kaynak "fiyat değişti / paket kalktı" demek değildir.
"""
import collections
import datetime
import json
import os
import re
import sys
import time
import unicodedata

from . import magaza
from .ortak import Tarayici, getir

KOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "veri")
GORMEZDEN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fiyat_gormezden.json")   # {servis: [[mağazadaki ad, dönem]]}: "katalogda olmayan" diye bir daha gösterilmez
KAYNAKLAR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fiyat_kaynaklari.json")
CIKTI = os.path.join(KOK, "fiyat")
DONEM_YAZI = {"month": "aylık", "year": "yıllık", "week": "haftalık"}
MAKUL = (0.5, 2.0)        # eski fiyata göre bu aralığın dışındaki değişim her zaman şüpheli
YAKIN = 100               # kuruş: 1.979,99 ile 1.980,00 aynı fiyattır (yuvarlama)
YIL_AY = (6.0, 12.6)      # yıllık / aylık fiyat oranı bu aralıktaysa iki fiyat aylık ve yıllıktır

_ES = {"individual": "bireysel", "family": "aile", "student": "ogrenci", "standard": "standart", "basic": "temel", "business": "is",
       "ozel": "premium", "personal": "bireysel", "single": "bireysel", "lite": "lite"}
_DOLGU = set("app store tr ios google play web monthly month months annual annually yearly year years weekly week weeks aylik ay yillik yil haftalik "
             "hafta subscription subscribe abonelik aboneligi uyelik membership plan plani paket paketi one the for with ve auto renew renewable 1 1x 12".split())
_SATIN = re.compile(r"credit|kredi|coin|\btips?\b|bahşiş|token|gem|boost|gift|hediye|diamond|top[\s-]?up|super ?chat|sticker|donat|destek|pack of|"
                    r"\b\d[\d.,]* (?:points|puan|minutes|dakika)", re.I)


def sade(s: str) -> str:
    s = s.replace("İ", "i").replace("I", "i").replace("ı", "i").lower().replace("+", " plus ")
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def anahtar(ad: str, servis: str) -> frozenset:
    """Paket adının ayırt edici sözcükleri: servis adı, dönem ve mağaza sözcükleri atılmış, İngilizce / Türkçe eşlenmiş."""
    sil = set(re.findall(r"[a-z0-9]+", sade(servis)))
    soz = [_ES.get(w, w) for w in re.findall(r"[a-z0-9]+", sade(ad)) if w not in _DOLGU]
    kalan = frozenset(w for w in soz if w not in sil)
    return kalan or frozenset(soz)


def satirlari_coz(satirlar: list[tuple[str, int]], servis: str) -> tuple[dict, list]:
    """Mağaza satırları → {(anahtar, dönem): {"ad", "fiyatlar"}} ve belirsizler [(ad, fiyat, neden)]."""
    gruplar = collections.OrderedDict()
    belirsiz = []
    for ad, f in satirlar:
        d = magaza.donem_addan(ad)
        if f == 0 or (d is None and _SATIN.search(ad)):   # "300 Minutes (Monthly)" abonelik, "660 Credits" değil
            continue
        if d == "diger":
            belirsiz.append((ad, f, "dönem katalogda yok"))
            continue
        gruplar.setdefault(anahtar(ad, servis), []).append((ad, f, d))
    net = {}

    def ekle(a, d, ad, f):
        e = net.setdefault((a, d), {"ad": ad, "fiyatlar": []})
        if f not in e["fiyatlar"]:
            e["fiyatlar"].append(f)

    for a, ls in gruplar.items():
        bos = sorted({f for _, f, d in ls if d is None})
        bilinen = {d for _, _, d in ls if d}
        for ad, f, d in ls:
            if d:
                ekle(a, d, ad, f)
        if not bos:
            continue
        ad0 = next(ad for ad, _, d in ls if d is None)
        if len(bos) == 2 and not bilinen and YIL_AY[0] <= bos[1] / bos[0] <= YIL_AY[1]:
            ekle(a, "month", ad0, bos[0]); ekle(a, "year", ad0, bos[1])
        elif len(bos) == 1 and len(bilinen) == 1 and bilinen <= {"month", "year"}:
            (b,) = bilinen
            bf = net[(a, b)]["fiyatlar"]
            o = bos[0] / bf[0] if b == "month" else bf[0] / bos[0]
            if len(bf) == 1 and YIL_AY[0] <= o <= YIL_AY[1]:
                ekle(a, "year" if b == "month" else "month", ad0, bos[0])
            else:
                belirsiz.append((ad0, bos[0], "aylık mı yıllık mı belli değil"))
        else:
            belirsiz += [(ad0, f, "aylık mı yıllık mı belli değil") for f in bos]
    return net, belirsiz


def web_oku(metin: str, paketler: list[dict]) -> tuple[list[dict], list[str]]:
    """Sayfa metninden tanımlı paketler. `desen` tam bir yerde ve tek fiyatla tutmalı; tutmayan paketin adı ikinci listede döner."""
    metin = re.sub(r"\s+", " ", re.sub(r"[\u200b\u2060]", "", metin).replace("\xa0", " "))
    metin = re.sub(r"(\d) ?, ?(\d\d) ?(TL|₺)", r"\1,\2 \3", metin)   # "49 / ,99 TL" gibi bölünmüş fiyatlar
    metin = re.sub(r"(\d) ₺", r"\1₺", metin)
    bulunan, yok = [], []
    for p in paketler:
        f = {k for m in re.finditer(p["desen"], metin, re.S) if (k := magaza.kurus(m.group(1).rstrip(".,"))) is not None}
        if len(f) == 1:
            bulunan.append({"ad": p["ad"], "donem": p["donem"], "fiyat": f.pop()})
        else:
            yok.append(p["ad"] + (": birden çok fiyat" if f else ": bulunamadı"))
    return bulunan, yok


def dogru_uygulama(sayfa: str, kaynak: dict, yer: str) -> str:
    """Mağaza sayfası beklenen yayıncının mı? Değilse hata: adı benzeyen başka bir uygulamanın fiyatı okunmaz (Higgsfield ve TOD böyle
    yanlış okunuyordu, 2026-12-26). Yayıncısı okunamayan sayfa olduğu gibi kullanılır."""
    bek, var = (kaynak.get("yayinci") or {}).get(yer), magaza.yayinci(sayfa)
    if bek and var and not magaza.ayni_yayinci(bek, var):
        raise ValueError(f"yayıncı farklı: beklenen {bek}, sayfada {var}")
    return sayfa


def oku(servis: dict, kaynak: dict, tarayici: Tarayici) -> dict:
    """Bir servisin üç kaynağı. Her kaynağın kendi hatası olur; biri okunamazsa ötekiler kalır."""
    r = {"okundu": datetime.date.today().isoformat(), "hata": {}}
    if kaynak.get("app_store"):
        try:
            for n in range(3):   # Apple ara sıra sayfayı fiyat listesi olmadan gönderiyor
                if n:
                    time.sleep(8 * n)
                r["app_store"] = magaza.app_store(dogru_uygulama(getir(f"https://apps.apple.com/tr/app/id{kaynak['app_store']}", 2), kaynak, "app_store"))
                if r["app_store"]:
                    break
        except Exception as e:
            r["hata"]["app_store"] = str(e)[:120]
    if kaynak.get("google_play"):
        try:
            r["google_play"] = magaza.google_play(dogru_uygulama(getir(f"https://play.google.com/store/apps/details?id={kaynak['google_play']}&hl=tr&gl=TR", 2), kaynak, "google_play"),
                                                    kaynak["google_play"])
        except Exception as e:
            r["hata"]["google_play"] = str(e)[:120]
    for w in kaynak.get("web") or []:
        try:
            s = tarayici.sayfa()
            try:
                s.goto(w["url"], wait_until="domcontentloaded", timeout=45000)
                s.wait_for_timeout(w.get("bekle", 3500))
                bulunan, yok = web_oku(s.inner_text("body"), w["paketler"])
            finally:
                s.close()
            r.setdefault("web", []).extend(bulunan)
            if yok:
                r["hata"]["web"] = "; ".join(yok)
        except Exception as e:
            r["hata"]["web"] = str(e)[:120]
    return r


def _makul(eski: int, yeni: int) -> bool:
    return bool(eski) and MAKUL[0] <= yeni / eski <= MAKUL[1]


def karsilastir(servis: dict, okuma: dict) -> dict:
    """Katalogdaki her paket için üç yerin fiyatı ve durumu.

    durum: AYNI (bir kaynak katalogdaki fiyatı doğruladı) · DEGISTI (kesin) · SUPHELI (nedeni yazılı) · OKUNAMADI.
    """
    ad = servis["ad"]
    net, belirsiz = satirlari_coz([tuple(x) for x in okuma.get("app_store") or []], ad)
    web = {(anahtar(w["ad"], ad), w["donem"]): w["fiyat"] for w in okuma.get("web") or []}
    aralik = okuma.get("google_play")
    sonuc, kullanilan = [], set()
    for p in servis.get("paketler") or []:
        k = (anahtar(p.get("okuma_adi") or p["ad"], ad), p["donem"])   # okuma_adi: mağazadaki ad (katalogdaki ad Türkçeleştirildiyse)
        eski = p.get("fiyat")
        w = web.get(k)
        kullanilan.add(k)
        ios = net.get(k, {}).get("fiyatlar", [])
        if eski is not None:   # yuvarlama farkı değişim değildir
            w = eski if w is not None and abs(w - eski) < YAKIN else w
            ios = list(dict.fromkeys(eski if abs(x - eski) < YAKIN else x for x in ios))
        s = {"ad": p["ad"], "donem": p["donem"], "eski": eski, "web": w, "app_store": ios[0] if len(ios) == 1 else (eski if eski in ios else None)}
        ios_mu = p.get("yer") == "app_store" or "app store" in sade(p["ad"] + " " + (p.get("not") or ""))
        esas = (s["app_store"] if ios_mu else w) if (ios_mu or w is not None) else None
        if eski is None:
            yeni = w if w is not None else s["app_store"]
            s.update(durum="SUPHELI" if yeni else "OKUNAMADI", yeni=yeni,
                     neden="" if not yeni else "fiyatı yoktu" if w is not None else "fiyatı yoktu; yalnız App Store'da var")
        elif eski in (w, *ios) and not (esas is not None and esas != eski):
            s.update(durum="AYNI", yeni=eski, neden="App Store'da aynı adla başka fiyat da var" if len(ios) > 1 else "")
        elif esas is not None:
            s.update(durum="DEGISTI" if _makul(eski, esas) else "SUPHELI", yeni=esas, neden="" if _makul(eski, esas) else "değişim çok büyük")
        elif len(ios) == 1 and "app_store" in (p.get("yerler") or {}):
            s.update(durum="OKUNAMADI", yeni=None, neden="web okunamadı; App Store fiyatı ayrı tutuluyor")
        elif len(ios) == 1:
            s.update(durum="SUPHELI", yeni=ios[0], neden="değişim çok büyük" if not _makul(eski, ios[0]) else "App Store fiyatı farklı; katalogdaki web fiyatı olabilir")
        elif ios:
            s.update(durum="SUPHELI", yeni=None, neden="App Store'da aynı adla birkaç fiyat: " + ", ".join(tl(x) for x in sorted(ios)))
        elif any(f == eski for _, f, _ in belirsiz) or any(eski in e["fiyatlar"] for (_, d), e in net.items() if d == p["donem"]):
            s.update(durum="AYNI", yeni=eski, neden="fiyat App Store'da var, paket adı farklı yazılmış")
        else:
            s.update(durum="OKUNAMADI", yeni=None, neden="")
        if aralik and s["app_store"] and not aralik[0] * 0.5 <= s["app_store"] <= aralik[1] * 2:
            s["neden"] = (s["neden"] + "; " if s["neden"] else "") + "Google Play aralığının çok dışında"
            if s["durum"] == "DEGISTI":
                s["durum"] = "SUPHELI"
        if w and s["app_store"] and not 1 / 3 <= w / s["app_store"] <= 3:
            s["neden"] = (s["neden"] + "; " if s["neden"] else "") + "web ve App Store fiyatı çok farklı"
            if s["durum"] == "DEGISTI":
                s["durum"] = "SUPHELI"
        sonuc.append(s)
    eskiler = {p.get("fiyat") for p in servis.get("paketler") or []}
    try:
        with open(GORMEZDEN, encoding="utf-8") as f:
            yok = {(a, d) for a, d in json.load(f).get(servis["id"], [])}
    except (OSError, ValueError):
        yok = set()
    yeni = [{"ad": e["ad"], "donem": d, "fiyatlar": sorted(e["fiyatlar"])} for (a, d), e in net.items()
            if (a, d) not in kullanilan and not set(e["fiyatlar"]) & eskiler and (e["ad"], d) not in yok]
    yeni += [{"ad": w["ad"], "donem": w["donem"], "fiyatlar": [w["fiyat"]], "web": True} for w in okuma.get("web") or []
             if (anahtar(w["ad"], ad), w["donem"]) not in kullanilan and w["fiyat"] not in eskiler and (w["ad"], w["donem"]) not in yok]
    return {"id": servis["id"], "ad": ad, "paketler": sonuc, "yeni_paketler": yeni,
            "belirsiz": [{"ad": a, "fiyat": f, "neden": n} for a, f, n in belirsiz if f not in eskiler],
            "google_play_aralik": aralik, "hata": okuma.get("hata") or {}}


def teyit(ilk: dict, ikinci: dict) -> dict:
    """İkinci okuma ayrı bir zamanda yapılır: aynı fiyat çıkmayan değişiklik kesin sayılmaz."""
    iki = {(p["ad"], p["donem"]): p["yeni"] for p in ikinci["paketler"]}
    for p in ilk["paketler"]:
        if p["durum"] == "DEGISTI":
            if iki.get((p["ad"], p["donem"])) == p["yeni"]:
                p["teyit"] = True
            else:
                p.update(durum="SUPHELI", neden="ikinci okumada farklı çıktı")
    return ilk


def sonuc_cikar(servis: dict, okuma: dict) -> dict:
    s = karsilastir(servis, okuma)
    return teyit(s, karsilastir(servis, okuma["ikinci"])) if okuma.get("ikinci") else s


def tl(k: int | None) -> str:
    return "-" if k is None else "₺" + f"{k / 100:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def rapor(sonuclar: list[dict], tarih: str) -> str:
    say = collections.Counter(p["durum"] for s in sonuclar for p in s["paketler"])
    o = [f"# Fiyat okuması {tarih}", "", "Öneridir; yayındaki katalog değişmedi.", "",
         f"- Servis: {len(sonuclar)} · paket: {sum(say.values())}",
         f"- Doğrulandı (aynı): {say['AYNI']} · değişti: {say['DEGISTI']} · sana sorulacak: {say['SUPHELI']} · okunamadı: {say['OKUNAMADI']}", ""]
    for d, baslik in (("DEGISTI", "Değişenler"), ("SUPHELI", "Sana sorulacaklar")):
        o += [f"## {baslik} ({say[d]})", "", "| Servis | Paket | Dönem | Katalogda | Web | App Store | Not |", "|---|---|---|---|---|---|---|"]
        o += [f"| {s['ad']} | {p['ad']} | {DONEM_YAZI[p['donem']]} | {tl(p['eski'])} | {tl(p['web'])} | {tl(p['app_store'])} | {p['neden']} |"
              for s in sonuclar for p in s["paketler"] if p["durum"] == d] + [""]
    y = [(s["ad"], p) for s in sonuclar for p in s["yeni_paketler"]]
    o += [f"## Katalogda olmayan paketler ({len(y)})", ""] + [f"- {a}: {p['ad']} ({DONEM_YAZI[p['donem']]}) {' / '.join(map(tl, p['fiyatlar']))}" for a, p in y]
    bos = [s["ad"] for s in sonuclar if s["paketler"] and all(p["durum"] == "OKUNAMADI" for p in s["paketler"])]
    o += ["", f"## Hiçbir paketi doğrulanamayan servisler ({len(bos)})", "", ", ".join(bos), ""]
    h = [(s["ad"], k, v) for s in sonuclar for k, v in s["hata"].items()]
    o += [f"## Okuma hataları ({len(h)})", ""] + [f"- {a} ({k}): {v}" for a, k, v in h]
    return "\n".join(o) + "\n"


def _yaz(ad: str, veri) -> None:
    os.makedirs(CIKTI, exist_ok=True)
    with open(os.path.join(CIKTI, ad), "w", encoding="utf-8", newline="\n") as f:
        f.write(veri if isinstance(veri, str) else json.dumps(veri, ensure_ascii=False, indent=1) + "\n")


def main() -> int:
    secili = [a for a in sys.argv[1:] if not a.startswith("--")]
    with open(os.path.join(KOK, "servisler.json"), encoding="utf-8") as f:
        servisler = json.load(f)["servisler"]
    with open(KAYNAKLAR, encoding="utf-8") as f:
        kaynaklar = json.load(f)
    yol = os.path.join(CIKTI, "okuma.json")
    okumalar = {}
    if os.path.isfile(yol) and (secili or "--okumadan" in sys.argv):
        with open(yol, encoding="utf-8") as f:
            okumalar = json.load(f)
    if "--okumadan" not in sys.argv:
        t, taze = Tarayici(), []
        try:
            for s in servisler:
                if secili and s["id"] not in secili:
                    continue
                okumalar[s["id"]] = oku(s, kaynaklar.get(s["id"], {}), t)
                taze.append(s)
                print(s["ad"], {k: len(v) if isinstance(v, list) else v for k, v in okumalar[s["id"]].items() if k != "okundu"}, flush=True)
            for s in taze:   # değişiklik görünen servisler bir kez daha okunur
                if any(p["durum"] == "DEGISTI" for p in karsilastir(s, okumalar[s["id"]])["paketler"]):
                    okumalar[s["id"]]["ikinci"] = oku(s, kaynaklar.get(s["id"], {}), t)
        finally:
            t.kapat()
        _yaz("okuma.json", okumalar)
    sonuclar = [sonuc_cikar(s, okumalar[s["id"]]) for s in servisler if s["id"] in okumalar]
    _yaz("oneri.json", sonuclar)
    _yaz("rapor.md", rapor(sonuclar, datetime.date.today().isoformat()))
    print(collections.Counter(p["durum"] for s in sonuclar for p in s["paketler"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
