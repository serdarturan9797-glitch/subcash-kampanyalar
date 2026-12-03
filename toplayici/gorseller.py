"""Son ham veride resmi hiç aranmamış kampanya sayfalarının resim ADRESİNİ doldurur (siteleri baştan okumadan).
Yalnız kampanyalar.json'daki (abonelikle ilgili) sayfalara bakar. Sonra `python -m toplayici.yaz` ile yeniden ayrılır.
`python -m toplayici.gorseller`"""
import json
import sys

from .ayirici import KOK
from .kaynaklar import KAYNAKLAR
from .ortak import SAYFALAR, Tarayici, getir, gorsel


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    yol = KOK / "veri" / "ham.json"
    ham = json.loads(yol.read_text(encoding="utf-8"))
    ilgili = {k["kaynak"] for k in json.loads((KOK / "veri" / "kampanyalar.json").read_text(encoding="utf-8"))["kampanyalar"]}
    tarayiciyla = {k.kurum for k in KAYNAKLAR if k.tarayiciyla}
    t = Tarayici()
    bulunan = bakilan = 0
    try:
        for kurum, kayit in ham["kaynaklar"].items():
            for h in kayit["kampanyalar"]:
                if "gorsel" in h or h["url"] not in ilgili:
                    continue
                bakilan += 1
                try:
                    SAYFALAR.clear()
                    html = t.icerik(h["url"]) if kurum in tarayiciyla else getir(h["url"], deneme=2)
                    h["gorsel"] = gorsel(html, h["url"], kurum)
                except Exception as e:
                    print(f"{kurum}: {h['url']}: {e}")
                    continue
                bulunan += bool(h["gorsel"])
                print(f"{kurum}: {h['gorsel']}", flush=True)
    finally:
        t.kapat()
        yol.write_text(json.dumps(ham, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{bakilan} sayfa, {bulunan} resim")


if __name__ == "__main__":
    main()
