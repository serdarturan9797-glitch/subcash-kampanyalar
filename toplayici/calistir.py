"""Tek komut: siteleri oku (topla) → abonelik kampanyalarını seç ve ayır → kampanyalar.json + rapor.md yaz.
Kullanım:  python -m toplayici.calistir            (hepsi)
           python -m toplayici.calistir tami tkpay (yalnız bu kurumları yeniden oku)
           python -m toplayici.calistir bilgisayardan (GitHub'ın okuyamadığı kurumlar, gonderim.BILGISAYARDAN)"""
import datetime
import json
import runpy
import sys

from .ayirici import KOK
from .gonderim import BILGISAYARDAN
from .topla import topla

ESKI_GUN = 8   # okunamayan kurumun korunan verisi bundan yaşlıysa "güncel olmayabilir" denir


def eskimis(onceki: dict, bugun: datetime.date) -> bool:
    """Korunan verinin okunduğu gün belli değilse ya da ESKI_GUN'den eskiyse eskidir (bilgisayar haftada bir okuyorsa eskimez)."""
    okundu = onceki.get("okundu")
    return not okundu or (bugun - datetime.date.fromisoformat(okundu[:10])).days > ESKI_GUN


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    secim = {a.lower() for a in sys.argv[1:]} or None
    if secim and "bilgisayardan" in secim:
        secim = (secim - {"bilgisayardan"}) | set(BILGISAYARDAN)
    veri = topla(secim)
    if not veri["kaynaklar"]:
        raise SystemExit(f"Bu adla kurum yok: {', '.join(sorted(secim or []))}")
    yol = KOK / "veri" / "ham.json"
    eski = json.loads(yol.read_text(encoding="utf-8")) if yol.exists() else {"kaynaklar": {}}
    # bir kaynaktan hiç kampanya gelmediyse site değişmiş ya da erişimi engellemiş olabilir:
    # uyar ve o kurumun son başarılı verisini koru (kampanyaları bir anda silinmesin)
    for k in eski["kaynaklar"].values():   # önceki çalışmanın işaretleri
        k.pop("bu_calisma", None)
        k.pop("korundu", None)
    for kurum, k in veri["kaynaklar"].items():
        k["okundu"], k["bu_calisma"] = veri["tarih"], True
        # listede kampanya var ama hiçbiri abonelikle ilgili değilse sorun yok (ör. Pokus'ta yalnız alışveriş)
        bos_ama_saglam = k.get("listede") and not k["hatalar"]
        if not k["kampanyalar"] and not bos_ama_saglam:
            print(f"UYARI: {kurum} kaynağından hiç kampanya okunamadı (site değişmiş olabilir). Hatalar: {k['hatalar'][:2]}")
            onceki = eski["kaynaklar"].get(kurum)
            if onceki and onceki["kampanyalar"]:
                onceki["korundu"], onceki["bu_calisma"] = True, True
                if eskimis(onceki, datetime.date.today()):
                    onceki["eski_veri"] = True
                else:
                    onceki.pop("eski_veri", None)
                veri["kaynaklar"][kurum] = onceki
                print(f"  {kurum}: önceki toplamanın {len(onceki['kampanyalar'])} kampanyası korundu")
        else:
            k.pop("eski_veri", None)
            # bazı sayfalar okunamadıysa (bot engeli, bağlantı kesildi) o sayfaların önceki kaydı korunur
            onceki = {c["url"]: c for c in (eski["kaynaklar"].get(kurum) or {}).get("kampanyalar", [])}
            okunan = {c["url"] for c in k["kampanyalar"]}
            for h in k["hatalar"]:
                u = h.split(": ", 1)[0]
                if u in onceki and u not in okunan:
                    k["kampanyalar"].append(onceki[u])
                    okunan.add(u)
                    k.setdefault("eski_sayfalar", []).append(u)
            if k.get("eski_sayfalar"):
                print(f"  {kurum}: okunamayan {len(k['eski_sayfalar'])} sayfanın önceki kaydı korundu")
    if secim:
        eski["kaynaklar"].update(veri["kaynaklar"])
        eski["tarih"] = veri["tarih"]
        veri = eski
    yol.write_text(json.dumps(veri, ensure_ascii=False, indent=1), encoding="utf-8")
    runpy.run_module("toplayici.yaz", run_name="__main__")


if __name__ == "__main__":
    main()
