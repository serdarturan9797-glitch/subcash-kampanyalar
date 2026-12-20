"""Okunan fiyatları servis kataloğuna işler (`veri/servisler.json`).

  python -m toplayici.fiyat_yayin          taslak: veri/fiyat/taslak.json + veri/fiyat/bekleyen.md (yayındaki dosyaya dokunmaz)
  python -m toplayici.fiyat_yayin --yaz    denetimden geçerse veri/servisler.json'a yazar

Kataloğun her paketinde (hepsi isteğe bağlı; eski uygulama sürümleri bilmediği alanı atlar):
  kimlik   paketin değişmeyen kimliği; adı değişse de aynı kalır
  fiyat    esas fiyat: web, web bilinmiyorsa App Store
  tarih    fiyatın en son doğrulandığı ay (yyyy-aa); okunamayan paketin tarihi eski kalır
  yerler   YALNIZ esas fiyattan farklı olan yer: {"app_store": {"fiyat", "tarih"}, "google_play": {...}}
  gecmis   önceki fiyatlar, en yenisi başta: [{"fiyat", "degisti"}]; uygulama "zamlandı" sorusunda kullanır (yerler altında da olur)
  eski_adlar  paketin adı elle değiştirilirse önceki adları buraya yazılır; abonelikle bağı kopmaz

Kararlar (`toplayici/fiyat_kararlari.json`): "servis|kimlik" → {"karar": "kabul" | "yok_say", "fiyat": kuruş}: yalnız O fiyat için geçerlidir,
fiyat bir daha değişirse yeniden sorulur. {"karar": "elle", "web" / "app_store" / "google_play": kuruş, "tarih"}: elle girilen fiyat.
"otomatik": true olursa ikinci okumada da aynı çıkan kesin değişiklikler sorulmadan girer.
"""
import copy
import datetime
import json
import os
import re
import sys

from .fiyatlar import CIKTI, DONEM_YAZI, KAYNAKLAR, KOK, YAKIN, _makul, _yaz, sade, tl
from .katalog_kontrol import kontrol

EN_AZ_OKUMA = 0.7   # olağan okumada %90'ın üstünde; bunun altı bozuk okumadır

KARARLAR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fiyat_kararlari.json")


def kimlik_ver(servis: dict) -> None:
    """Kimliği olmayan pakete kimlik verir (addan ve dönemden); var olan kimlik asla değişmez."""
    var = {p["kimlik"] for p in servis.get("paketler") or [] if p.get("kimlik")}
    for p in servis.get("paketler") or []:
        if p.get("kimlik"):
            continue
        kok = re.sub(r"[^a-z0-9]+", "-", sade(p["ad"])).strip("-") + "." + p["donem"]
        k, n = kok, 2
        while k in var:
            k, n = f"{kok}.{n}", n + 1
        p["kimlik"] = k
        var.add(k)


def _gecmise(kayit: dict, eski: int, ay: str) -> None:
    kayit["gecmis"] = ([{"fiyat": eski, "degisti": ay}] + [g for g in kayit.get("gecmis") or [] if g["fiyat"] != eski])[:6]


def _yer(p: dict, yer: str, fiyat: int | None, ay: str) -> None:
    """Yerin fiyatını yazar; esas fiyatla aynıysa ayrı tutulmaz."""
    yerler = p.get("yerler") or {}
    if fiyat is None or p.get("fiyat") is None or abs(fiyat - p["fiyat"]) < YAKIN:
        yerler.pop(yer, None)
    else:
        once = yerler.get(yer) or {}
        yerler[yer] = {"fiyat": fiyat, "tarih": ay}
        if once.get("gecmis"):
            yerler[yer]["gecmis"] = once["gecmis"]
        if once.get("fiyat") not in (None, fiyat):
            _gecmise(yerler[yer], once["fiyat"], ay)
    if yerler:
        p["yerler"] = yerler
    else:
        p.pop("yerler", None)


def _degistir(p: dict, yeni: int, ay: str) -> None:
    if p.get("fiyat") is not None and p["fiyat"] != yeni:
        _gecmise(p, p["fiyat"], ay)
    p["fiyat"], p["tarih"] = yeni, ay


def isle(katalog: dict, sonuclar: list[dict], kararlar: dict, ay: str) -> tuple[dict, list[dict], list[dict]]:
    """(yeni katalog, uygulanan değişiklikler, sana sorulacaklar). Girdi katalog değişmez."""
    yeni = copy.deepcopy(katalog)
    k_hepsi, otomatik = kararlar.get("kararlar") or {}, bool(kararlar.get("otomatik"))
    sonuc = {s["id"]: {(p["ad"], p["donem"]): p for p in s["paketler"]} for s in sonuclar}
    uygulanan, bekleyen = [], []
    for s in yeni["servisler"]:
        kimlik_ver(s)
        for p in s.get("paketler") or []:
            anahtar = f"{s['id']}|{p['kimlik']}"
            karar, o = k_hepsi.get(anahtar) or {}, sonuc.get(s["id"], {}).get((p["ad"], p["donem"]))
            satir = {"anahtar": anahtar, "servis": s["ad"], "paket": p["ad"], "donem": p["donem"], "eski": p.get("fiyat")}
            if karar.get("karar") == "elle":
                t = karar.get("tarih") or ay
                esas = karar.get("web") or (karar.get("app_store") if p.get("fiyat") is None else None)
                if esas and esas != p.get("fiyat"):
                    _degistir(p, esas, t); uygulanan.append({**satir, "yeni": esas})
                elif esas:
                    p["tarih"] = t
                for yer in ("app_store", "google_play"):
                    if karar.get(yer):
                        _yer(p, yer, karar[yer], t)
                continue
            if o is None:
                continue
            if o["durum"] == "OKUNAMADI":   # esas fiyat okunamadı; ayrı tutulan App Store fiyatı okunduysa o tazelenir
                if "app_store" in (p.get("yerler") or {}) and o["app_store"] and _makul(p["yerler"]["app_store"]["fiyat"], o["app_store"]):
                    _yer(p, "app_store", o["app_store"], ay)
                continue
            onay = karar.get("fiyat") == o["yeni"] and o["yeni"] is not None
            if o["durum"] == "AYNI":
                p["tarih"] = ay
            elif (onay and karar.get("karar") == "kabul") or (o["durum"] == "DEGISTI" and otomatik and o.get("teyit")):
                _degistir(p, o["yeni"], ay); uygulanan.append({**satir, "yeni": o["yeni"]})
            elif karar.get("karar") == "yok_say" and karar.get("fiyat") == o["yeni"]:   # ikisi de boş olabilir: "birkaç fiyat"
                continue
            else:
                bekleyen.append({**satir, "yeni": o["yeni"], "web": o["web"], "app_store": o["app_store"], "neden": o["neden"] or "fiyat değişti"})
            # App Store fiyatı ancak esas fiyat WEB'den doğrulandıysa ayrı yazılır: yoksa katalogdaki fiyat App Store'un eski fiyatı olabilir
            web_dogru = o["web"] is not None and p.get("fiyat") is not None and abs(o["web"] - p["fiyat"]) < YAKIN
            if o["app_store"] is not None and (web_dogru or o["app_store"] == p.get("fiyat")) and _makul(p["fiyat"], o["app_store"]):
                _yer(p, "app_store", o["app_store"], ay)
    return yeni, uygulanan, bekleyen


def okuma_orani(okumalar: dict, kaynaklar: dict) -> float:
    """Tanımlı sayfaların kaçından fiyat geldi (0..1): App Store ve web ayrı sayılır, KÖTÜ olanı döner (web okuyucusu hiç açılmasa da anlaşılır)."""
    oranlar = []
    for y in ("app_store", "web"):
        beklenen = [i for i, k in kaynaklar.items() if k.get(y)]
        if beklenen:
            oranlar.append(sum(bool((okumalar.get(i) or {}).get(y)) for i in beklenen) / len(beklenen))
    return min(oranlar, default=0.0)


def bekleyen_yazi(uygulanan: list[dict], bekleyen: list[dict], ay: str) -> str:
    o = [f"# Fiyat güncellemesi {ay}", "", f"İşlenen değişiklik: {len(uygulanan)} · sana sorulan: {len(bekleyen)}", ""]
    if bekleyen:
        o += ["## Sana sorulanlar", "", "| Servis | Paket | Dönem | Katalogda | Okunan | Neden | Anahtar |", "|---|---|---|---|---|---|---|"]
        o += [f"| {b['servis']} | {b['paket']} | {DONEM_YAZI[b['donem']]} | {tl(b['eski'])} | {tl(b['yeni'])} | {b['neden']} | `{b['anahtar'].replace('|', chr(92) + '|')}` |" for b in bekleyen] + [""]
    try:
        with open(os.path.join(CIKTI, "bildirilen.json"), encoding="utf-8") as f:
            bildirilen = json.load(f)
    except (OSError, ValueError):
        bildirilen = {}
    acik = {no: b for no, b in bildirilen.items() if not b.get("islendi")}
    if acik:
        o += ["## Kullanıcıların bildirdiği fiyatlar", "", "Doğruysa Claude'a söyle; kataloğa işler. (`veri/fiyat/bildirilen.json` → `islendi: true` yazınca listeden düşer.)", "",
              "| No | Servis | Paket | Dönem | Bildirilen fiyat | Yer | Not | Tarih |", "|---|---|---|---|---|---|---|---|"]
        o += [f"| {no} | {b.get('baslik')} | {b.get('paket')} | {b.get('donem')} | ₺{b.get('fiyat')} | {b.get('yer')} | {b.get('not')} | {b.get('tarih')} |" for no, b in acik.items()] + [""]
    if uygulanan:
        o += ["## İşlenen değişiklikler", ""] + [f"- {u['servis']} · {u['paket']} ({DONEM_YAZI[u['donem']]}): {tl(u['eski'])} → {tl(u['yeni'])}" for u in uygulanan]
    return "\n".join(o) + "\n"


def main() -> int:
    def oku(yol):
        with open(yol, encoding="utf-8") as f:
            return json.load(f)
    oran = okuma_orani(oku(os.path.join(CIKTI, "okuma.json")), oku(KAYNAKLAR))
    print(f"Okunan sayfa oranı: %{oran * 100:.0f}")
    if oran < EN_AZ_OKUMA:
        print("Okuma eksik, katalog değişmedi.")
        return 1
    yayinda = oku(os.path.join(KOK, "servisler.json"))
    bugun = datetime.date.today()
    yeni, uygulanan, bekleyen = isle(yayinda, oku(os.path.join(CIKTI, "oneri.json")), oku(KARARLAR), bugun.strftime("%Y-%m"))
    yeni["olusturma"] = bugun.isoformat()
    logolar = {}
    ldir = os.path.join(KOK, "logolar")
    for ad in os.listdir(ldir) if os.path.isdir(ldir) else []:
        with open(os.path.join(ldir, ad), "rb") as f:
            logolar["logolar/" + ad] = f.read()
    hatalar = kontrol(yeni, yayinda, logolar)
    _yaz("bekleyen.md", bekleyen_yazi(uygulanan, bekleyen, bugun.strftime("%Y-%m")))
    if hatalar:
        print("Denetimden geçmedi, katalog değişmedi:", *hatalar, sep="\n  ")
        return 1
    print(f"İşlenen: {len(uygulanan)} · sorulan: {len(bekleyen)}")
    metin = json.dumps(yeni, ensure_ascii=False, indent=1) + "\n"
    if "--yaz" in sys.argv:
        with open(os.path.join(KOK, "servisler.json"), "w", encoding="utf-8", newline="\n") as f:
            f.write(metin)
    else:
        _yaz("taslak.json", metin)
    return 0


if __name__ == "__main__":
    sys.exit(main())
