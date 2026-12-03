"""1. aşama: kaynakları okuyup ham kampanya metinlerini veri/ham.json'a yazar (ayırıcı bu dosyadan çalışır, siteler tekrar okunmaz)."""
import datetime
import json
import sys
import traceback
from pathlib import Path

from .kaynaklar import KAYNAKLAR
from .ortak import SAYFALAR, Tarayici, gorsel

KOK = Path(__file__).resolve().parent.parent

# bot engeli / güvenlik kontrolü sayfaları: kampanya sayılmaz, hata olarak kaydedilir (engel aşılmaya çalışılmaz)
ENGEL = ("güvenlik kontrolünü tamamlayın", "Bir dakika lütfen", "Just a moment", "Access denied", "Attention Required")


def topla(yalniz: set[str] | None = None) -> dict:
    tarayici = Tarayici()
    sonuc = {"tarih": datetime.datetime.now().isoformat(timespec="seconds"), "kaynaklar": {}}
    try:
        for k in KAYNAKLAR:
            ad = k.kurum.replace("İ", "i").replace("I", "ı").lower()
            if yalniz and not {ad, ad.replace(" ", "")} & yalniz:  # "vodafonepay" ya da "vodafone pay"; "istanbulkart"
                continue
            kayit = {"adresler": 0, "kampanyalar": [], "hatalar": []}
            try:
                adresler = k.adresler(tarayici)
                kayit["adresler"] = len(adresler)
                kayit["listede"] = getattr(k, "listede", None)  # bankalarda: ön süzgeçten önceki kampanya sayısı
                for u in adresler:
                    try:
                        SAYFALAR.clear()
                        d = k.oku(u, tarayici)
                        if d is None:  # sayfa artık kampanya göstermiyor
                            continue
                        if "gorsel" not in d:
                            h = SAYFALAR.get(d["url"]) or SAYFALAR.get(u)
                            d["gorsel"] = gorsel(h, d["url"], k.kurum) if h else None
                        if any(e in d["metin"][:600] or e in d["baslik"] for e in ENGEL):
                            raise RuntimeError("site güvenlik kontrolü gösterdi (bot engeli)")
                        kayit["kampanyalar"].append(d)
                    except Exception as e:
                        kayit["hatalar"].append(f"{u}: {e}")
            except Exception:
                kayit["hatalar"].append(traceback.format_exc(limit=2))
            print(f"{k.kurum}: {kayit['adresler']} adres, {len(kayit['kampanyalar'])} okundu, {len(kayit['hatalar'])} hata", flush=True)
            onceki = sonuc["kaynaklar"].get(k.kurum)  # aynı kurumun birden çok sitesi olabilir (TEB, CEPTETEB)
            if onceki:
                for alan in ("adresler", "kampanyalar", "hatalar"):
                    onceki[alan] += kayit[alan]
                onceki["listede"] = (onceki.get("listede") or 0) + (kayit.get("listede") or 0)
            else:
                sonuc["kaynaklar"][k.kurum] = kayit
    finally:
        tarayici.kapat()
    return sonuc


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    secim = {a.lower() for a in sys.argv[1:]} or None
    veri = topla(secim)
    yol = KOK / "veri" / "ham.json"
    if secim and yol.exists():  # yalnız seçilenleri güncelle
        eski = json.loads(yol.read_text(encoding="utf-8"))
        eski["kaynaklar"].update(veri["kaynaklar"])
        eski["tarih"] = veri["tarih"]
        veri = eski
    yol.write_text(json.dumps(veri, ensure_ascii=False, indent=1), encoding="utf-8")
    print("yazıldı:", yol)
