"""
Telefondan gelen servis kataloğunu kontrol eder ve uygunsa yayına alır (2026-12-12).

Telefon (SubCash → Ayarlar → Yedekleme → Katalog yöneticisi) dosyaları `veri/gelen/` klasörüne yazar:
  veri/gelen/servisler.json  ve  veri/gelen/logolar/*.png
Bu program gelen kataloğu yayındakiyle (`veri/servisler.json`) karşılaştırır:
  - biçim: sürüm 1, boş / tekrar eden servis yok, dönem month/year/week, fiyat 0..₺1.000.000 (kuruş)
  - liste yayındakinin en az %80'i kadar uzun (yanlışlıkla boşalmış bir liste yayına girmez)
  - aynı paketin fiyatı bir anda 5 katından fazla artmamış ya da beşte birinden aza düşmemiş (yazım hatası koruması)
  - logolar gerçekten PNG / JPEG / WebP, her biri en fazla 512 KB, adı servisle eşleşiyor
Uygunsa: servisler.json ve logolar `veri/` altına kopyalanır, `veri/gelen/RED.txt` silinir. Çıkış kodu 0.
Uygun değilse: yayındaki dosyalara dokunulmaz, nedenler `veri/gelen/RED.txt` dosyasına yazılır. Çıkış kodu 0
(iş "başarısız" görünmesin diye; neden dosyada). Gelen klasörde yeni katalog yoksa hiçbir şey yapmaz.
"""
import json, os, re, shutil, sys

KOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "veri")
GELEN = os.path.join(KOK, "gelen")
DONEMLER = {"month", "year", "week"}
MAKS_FIYAT = 100_000_000
MAKS_LOGO = 512 * 1024


def tl(kurus: int) -> str:
    """₺2.599,00 biçimi."""
    return "₺" + f"{kurus / 100:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def resim_mi(b: bytes) -> bool:
    return b[:8] == b"\x89PNG\r\n\x1a\n" or b[:3] == b"\xff\xd8\xff" or (b[:4] == b"RIFF" and b[8:12] == b"WEBP")


def kontrol(gelen: dict, yayinda: dict | None, logo_dosyalari: dict[str, bytes]) -> list[str]:
    hatalar = []
    if gelen.get("surum") != 1:
        return ["Sürüm 1 değil."]
    servisler = gelen.get("servisler")
    if not isinstance(servisler, list) or not servisler:
        return ["Servis listesi yok."]
    gorulen = set()
    for s in servisler:
        sid = str(s.get("id", "")).strip()
        if not sid:
            hatalar.append("Adı boş bir servis var."); continue
        if sid in gorulen:
            hatalar.append(f"{sid}: iki kez yazılmış.")
        gorulen.add(sid)
        for p in s.get("paketler") or []:
            if not str(p.get("ad", "")).strip():
                hatalar.append(f"{sid}: adı boş bir paket var.")
            if p.get("donem") not in DONEMLER:
                hatalar.append(f"{sid} / {p.get('ad')}: dönem tanınmadı ({p.get('donem')}).")
            f = p.get("fiyat")
            if f is not None and (not isinstance(f, int) or not 0 <= f <= MAKS_FIYAT):
                hatalar.append(f"{sid} / {p.get('ad')}: fiyat aralık dışında ({f}).")
        logo = s.get("logo")
        if logo:
            yol = logo.split("?")[0]
            if not re.fullmatch(r"logolar/[A-Za-z0-9_\-]+\.png", yol):
                hatalar.append(f"{sid}: logo adı geçersiz ({logo}).")
            elif yol not in logo_dosyalari:
                hatalar.append(f"{sid}: logo dosyası gönderilmemiş ({yol}).")
    for yol, b in logo_dosyalari.items():
        if len(b) > MAKS_LOGO:
            hatalar.append(f"{yol}: logo çok büyük ({len(b) // 1024} KB).")
        elif not resim_mi(b):
            hatalar.append(f"{yol}: resim dosyası değil.")
    if yayinda:
        eski = yayinda.get("servisler") or []
        if len(servisler) < len(eski) * 8 // 10:
            hatalar.append(f"Liste kısalmış: yayında {len(eski)}, gelen {len(servisler)} servis.")
        eski_fiyat = {(s["id"], p["ad"], p["donem"]): p.get("fiyat") for s in eski for p in s.get("paketler") or []}
        for s in servisler:
            for p in s.get("paketler") or []:
                once = eski_fiyat.get((s.get("id"), p.get("ad"), p.get("donem")))
                simdi = p.get("fiyat")
                if once and simdi and isinstance(simdi, int) and (simdi > once * 5 or simdi * 5 < once):
                    hatalar.append(f"{s['id']} / {p['ad']}: fiyat {tl(once)} → {tl(simdi)} (5 kattan fazla değişim; yazım hatası olabilir).")
    return hatalar


def main() -> int:
    gelen_yol = os.path.join(GELEN, "servisler.json")
    if not os.path.isfile(gelen_yol):
        print("Gelen katalog yok."); return 0
    red = os.path.join(GELEN, "RED.txt")
    logolar = {}
    ldir = os.path.join(GELEN, "logolar")
    if os.path.isdir(ldir):
        for ad in os.listdir(ldir):
            with open(os.path.join(ldir, ad), "rb") as f:
                logolar["logolar/" + ad] = f.read()
    try:
        with open(gelen_yol, encoding="utf-8") as f:
            gelen = json.load(f)
    except Exception as e:
        hatalar = [f"Dosya okunamadı: {e}"]
    else:
        yayinda = None
        yy = os.path.join(KOK, "servisler.json")
        if os.path.isfile(yy):
            with open(yy, encoding="utf-8") as f:
                yayinda = json.load(f)
        hatalar = kontrol(gelen, yayinda, logolar)
    if hatalar:
        with open(red, "w", encoding="utf-8") as f:
            f.write("Telefondan gelen katalog YAYINA ALINMADI. Nedenler:\n" + "\n".join("- " + h for h in hatalar[:50]) + "\n")
        print("Reddedildi:", *hatalar[:50], sep="\n  ")
        return 0
    shutil.copyfile(gelen_yol, os.path.join(KOK, "servisler.json"))
    if logolar:
        os.makedirs(os.path.join(KOK, "logolar"), exist_ok=True)
        for yol, b in logolar.items():
            with open(os.path.join(KOK, yol), "wb") as f:
                f.write(b)
    if os.path.isfile(red):
        os.remove(red)
    print(f"Yayına alındı: {len(gelen['servisler'])} servis, {len(logolar)} logo.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
