"""Servis kataloğu yayına girmeden önceki denetim (toplayici.fiyat_yayin kullanır): biçim, dönem, fiyat aralığı, logo dosyaları,
listenin yanlışlıkla kısalması (%80), aynı paketin fiyatında 5 kattan fazla değişim (yazım hatası koruması) ve bir servisde aynı adla
iki paket (uygulama paketi adından tanır: aylık ve yıllık aynı adı taşırsa karışır)."""
import re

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
        adlar = set()
        for p in s.get("paketler") or []:
            ad = str(p.get("ad", "")).strip().lower()
            if ad and ad in adlar:
                hatalar.append(f"{sid} / {p.get('ad')}: bu adla iki paket var.")
            adlar.add(ad)
            if p.get("yer") not in (None, "app_store", "google_play"):
                hatalar.append(f"{sid} / {p.get('ad')}: yer tanınmadı ({p.get('yer')}).")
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
