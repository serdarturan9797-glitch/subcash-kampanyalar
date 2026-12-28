"""Okunan listeyi güvenle gönderir. Aynı listeye iki okuyucu yazar: GitHub (pazartesi ve ayın 1'i) ve sahibinin bilgisayarı (ayın 1, 2, 3'ü ve pazartesi,
GitHub'ın okuyamadığı kurumlar). Biri okurken öbürü göndermiş olabilir; o zaman iki okuma kurum kurum birleştirilir, kimse ötekini ezmez.

  python -m toplayici.gonderim --mesaj "Kampanyalar güncellendi" [--gonderme] [--ozet dosya.txt]

Göndermeden önce bakılır: liste bir anda çok kısaldıysa (site değişmiş, okuma bozulmuş) hiçbir şey gönderilmez, yayındaki liste kalır.
Çıkış: 0 tamam, 1 gönderilemedi, 2 liste çok kısaldı, 3 hiçbir kurum okunamadı.
"""
import argparse
import copy
import datetime
import json
import runpy
import subprocess
import sys

from .ayirici import KOK

# GitHub'ın sunucularından okunamayan, Türkiye'deki bağlantıdan okunan kurumlar (calistir'ın anladığı adlarla)
BILGISAYARDAN = ["papara", "pep", "hadi", "istanbulkart", "paraf", "ziraatkatılım", "şekerbank", "poca", "opet", "pazarama", "passo", "axess", "türkiyefinans"]
EN_AZ_KALAN = 0.6   # yayındaki, hâlâ süren kampanyaların en az bu kadarı yeni listede de olmalı
HAM, LISTE = "veri/ham.json", "veri/kampanyalar.json"


def birlestir(yayinda: dict, okunan: dict) -> dict:
    """Yayındaki ham okuma + bu çalışmada gerçekten okunan kurumlar. Bu çalışmada okunamayıp eskisi korunan kurumda yayındaki kalır."""
    sonuc = copy.deepcopy(yayinda)
    for kurum, k in okunan["kaynaklar"].items():
        eski = sonuc["kaynaklar"].get(kurum)
        if eski is None or (not k.get("korundu") and (k.get("okundu") or "") >= (eski.get("okundu") or "")):
            sonuc["kaynaklar"][kurum] = k
    sonuc["tarih"] = max(yayinda.get("tarih", ""), okunan.get("tarih", ""))
    return sonuc


def suren(liste: dict, bugun: str) -> dict[str, dict]:
    return {k["id"]: k for k in liste.get("kampanyalar", []) if not k["donem"].get("bitis") or k["donem"]["bitis"] >= bugun}


def azalma(yayinda: dict, yeni: dict, bugun: str) -> str | None:
    """Liste bir anda çok mu kısaldı? Süresi dolanlar sayılmaz (yılbaşında listenin çoğu biter)."""
    a, b = suren(yayinda, bugun), suren(yeni, bugun)
    if len(a) >= 10 and len(b) < len(a) * EN_AZ_KALAN:
        return f"süren kampanya {len(a)} iken {len(b)} oldu"
    return None


def _gun(d: str | None) -> str:
    return "-" if not d else ".".join(reversed(d.split("-")))


def ozet(yayinda: dict, yeni: dict, ham: dict, kurumlar: list[str], bugun: str) -> str:
    """Sahibinin okuyacağı kısa yazı: ne geldi, ne gitti, ne değişti, ne okunamadı."""
    a, b = suren(yayinda, bugun), suren(yeni, bugun)
    def ad(k): return f"{k['kurum']}: {k['baslik']}"
    gelen = [f"{ad(b[i])} (son gün {_gun(b[i]['donem'].get('bitis'))})" for i in b if i not in a]
    giden = [ad(a[i]) for i in a if i not in b]
    degisen = []
    for i in a.keys() & b.keys():
        x, y, fark = a[i], b[i], []
        if x["donem"].get("bitis") != y["donem"].get("bitis"):
            fark.append(f"son gün {_gun(x['donem'].get('bitis'))} → {_gun(y['donem'].get('bitis'))}")
        for alan, soz in (("oran", "oran %"), ("tutar", "tutar TL ")):
            if x["odul"].get(alan) != y["odul"].get(alan):
                fark.append(f"{soz}{x['odul'].get(alan) or '-'} → {y['odul'].get(alan) or '-'}")
        for alan, soz in (("aylik_tavan", "aylık üst sınır"), ("toplam_tavan", "toplam üst sınır")):
            if x["limitler"].get(alan) != y["limitler"].get(alan):
                fark.append(f"{soz} {x['limitler'].get(alan) or '-'} → {y['limitler'].get(alan) or '-'}")
        if sorted(x["servisler"]) != sorted(y["servisler"]):
            fark.append("servisler: " + ", ".join(y["servisler"]))
        if fark:
            degisen.append(f"{ad(y)} ({'; '.join(fark)})")
    okunan = [k for k in kurumlar if not ham["kaynaklar"].get(k, {}).get("korundu")]
    olmayan = [k for k in kurumlar if ham["kaynaklar"].get(k, {}).get("korundu")]
    s = [f"Süren kampanya: {len(b)}", f"Okunan kurum: {len(okunan)} ({', '.join(okunan) or '-'})"]
    s.append("Okunamayan kurum: " + (", ".join(olmayan) + " (son sağlam bilgi duruyor)" if olmayan else "yok"))
    for baslik, l in (("YENİ GELENLER", gelen), ("LİSTEDEN ÇIKANLAR", giden), ("DEĞİŞENLER", degisen)):
        s += ["", f"{baslik} ({len(l)})"] + ([f"- {x}" for x in sorted(l)] or ["- yok"])
    bak = yeni.get("bakilacak_sartlar") or []
    s += ["", f"BAKILACAK ŞARTLAR ({len(bak)})"] + ([f"- {b['kurum']}: {b['baslik']}\n  Bankanın cümlesi: {b['cumle']}" for b in bak] or ["- yok"])
    return "\n".join(s) + "\n"


def _git(*a: str, sessiz: bool = False) -> str:
    r = subprocess.run(["git", *a], cwd=KOK, capture_output=True, text=True, encoding="utf-8")
    if r.returncode and not sessiz:
        raise RuntimeError(f"git {a[0]}: {r.stderr.strip()[:300]}")
    return r.stdout if not r.returncode else ""


def _yaz(yol: str, veri: dict) -> None:
    (KOK / yol).write_text(json.dumps(veri, ensure_ascii=False, indent=1), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(); p.add_argument("--mesaj", default="Kampanyalar güncellendi"); p.add_argument("--gonderme", action="store_true"); p.add_argument("--ozet")
    a = p.parse_args(argv)
    bugun = datetime.date.today().isoformat()
    okunan = json.loads((KOK / HAM).read_text(encoding="utf-8"))
    kurumlar = [k for k, v in okunan["kaynaklar"].items() if v.get("bu_calisma")]
    if not any(not okunan["kaynaklar"][k].get("korundu") for k in kurumlar):
        print("GÖNDERİLMEDİ: bu çalışmada hiçbir kurum okunamadı.")
        return 3
    for deneme in range(3):
        _git("fetch", "--quiet", "origin", "main")
        yayinda = json.loads(_git("show", f"origin/main:{LISTE}"))
        if _git("rev-parse", "HEAD").strip() != _git("rev-parse", "origin/main").strip() and not a.gonderme:
            # okuma sürerken öbür okuyucu göndermiş: onun üstüne yalnız bu çalışmada okunanlar konur
            print("GitHub'daki liste okuma sırasında değişmiş, iki okuma birleştiriliyor")
            yeni_ham = birlestir(json.loads(_git("show", f"origin/main:{HAM}")), okunan)
            _git("reset", "--quiet", "--hard", "origin/main")
            _yaz(HAM, yeni_ham)
            runpy.run_module("toplayici.yaz", run_name="__main__")
        yeni = json.loads((KOK / LISTE).read_text(encoding="utf-8"))
        if a.ozet:
            with open(a.ozet, "w", encoding="utf-8-sig") as f:
                f.write(ozet(yayinda, yeni, okunan, kurumlar, bugun))
        if neden := azalma(yayinda, yeni, bugun):
            print(f"GÖNDERİLMEDİ: {neden}. Okuma bozulmuş olabilir; yayındaki liste kalıyor.")
            return 2
        if a.gonderme:
            print("Gönderme kapalı: yalnız okundu.")
            return 0
        _git("add", "veri/")
        if not _git("diff", "--cached", "--name-only").strip():
            print("Değişiklik yok")
            return 0
        _git("commit", "--quiet", "-m", f"{a.mesaj} ({bugun})")
        try:
            _git("push", "--quiet", "origin", "HEAD:main")
            print("Gönderildi")
            return 0
        except RuntimeError as e:
            print(f"Gönderilemedi, yeniden denenecek: {e}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
