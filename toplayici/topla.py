"""1. aşama: kaynakları okuyup ham kampanya metinlerini veri/ham.json'a yazar (ayırıcı bu dosyadan çalışır, siteler tekrar okunmaz)."""
import datetime
import json
import sys
import traceback
from pathlib import Path

from .kaynaklar import KAYNAKLAR
from .ortak import Tarayici

KOK = Path(__file__).resolve().parent.parent

# bot engeli / güvenlik kontrolü sayfaları: kampanya sayılmaz, hata olarak kaydedilir (engel aşılmaya çalışılmaz)
ENGEL = ("güvenlik kontrolünü tamamlayın", "Bir dakika lütfen", "Just a moment", "Access denied", "Attention Required")


def topla(yalniz: set[str] | None = None) -> dict:
    tarayici = Tarayici()
    sonuc = {"tarih": datetime.datetime.now().isoformat(timespec="seconds"), "kaynaklar": {}}
    try:
        for k in KAYNAKLAR:
            if yalniz and k.kurum.lower() not in yalniz:
                continue
            kayit = {"adresler": 0, "kampanyalar": [], "hatalar": []}
            try:
                adresler = k.adresler(tarayici)
                kayit["adresler"] = len(adresler)
                for u in adresler:
                    try:
                        d = k.oku(u, tarayici)
                        if any(e in d["metin"][:600] or e in d["baslik"] for e in ENGEL):
                            raise RuntimeError("site güvenlik kontrolü gösterdi (bot engeli)")
                        kayit["kampanyalar"].append(d)
                    except Exception as e:
                        kayit["hatalar"].append(f"{u}: {e}")
            except Exception:
                kayit["hatalar"].append(traceback.format_exc(limit=2))
            print(f"{k.kurum}: {kayit['adresler']} adres, {len(kayit['kampanyalar'])} okundu, {len(kayit['hatalar'])} hata", flush=True)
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
