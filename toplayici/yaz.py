"""3. aşama: ayrılmış kampanyaları veri/kampanyalar.json'a (uygulamanın indireceği dosya) ve veri/rapor.md'ye (insan için) yazar."""
import json
import sys

from . import bildirimler
from .ayirici import KOK, calistir, uygulamada_olmayanlar

KANAL = {"direct": "web/uygulama", "google_play": "Google Play", "app_store": "App Store"}


def tl(x):
    if x is None:
        return "—"
    return (f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")).removesuffix(",00") + " TL"


def satir(k: dict) -> str:
    o, l, d = k["odul"], k["limitler"], k["donem"]
    deger = f"%{o['oran']:g}" if o["deger_tipi"] == "YUZDE" else (tl(o["tutar"]) if o["tutar"] else "?")
    tavan = []
    if l["aylik_tavan"]:
        tavan.append(f"ayda en çok {tl(l['aylik_tavan'])}")
    if l["toplam_tavan"]:
        tavan.append(f"toplam en çok {tl(l['toplam_tavan'])}")
    if l["islem_tavani"]:
        tavan.append(f"işlem başı en çok {tl(l['islem_tavani'])}")
    if l["harcama_tabani"]:
        tavan.append(f"{tl(l['harcama_tabani'])} harcamaya kadar")
    if l["en_az_harcama"]:
        tavan.append(("tek işlemde " if l["tek_islemde"] else "") + f"en az {tl(l['en_az_harcama'])}")
    if l["aylik_islem_siniri"]:
        tavan.append(f"ayda {l['aylik_islem_siniri']} işlem")
    if l["musteri_basina_bir_kez"]:
        tavan.append("kişi başı bir kez")
    u = k["uygunluk"]
    rozet = [r for r, v in [("yeni müşteri", u["yeni_musteri"]), ("servise ilk kez abone olana", u["servise_yeni"]),
                            ("önce katıl", u["katilim_gerekli"]), ("kimlik doğrulama", u["kimlik_dogrulama"]),
                            (f"ödeme: {u['odeme_yolu']}", u["odeme_yolu"]), (f"{u['operator']} müşterisi", u["operator"]),
                            ("ödeme yolunu ilk kez kullanana", u.get("odeme_yoluna_yeni")), ("yalnız ilk ödeme", l.get("ilk_harcama")),
                            ({"HAT": "telefon numarası başına", "KART": "kart başına", "KISI": "kişi başına"}.get(l.get("limit_kime") or ""), l.get("limit_kime")),
                            ("kartlar için ortak limit", l.get("ortak_limit"))] if v]
    od = k["odeme"]
    odeme = {"HEMEN": "hemen", "SABIT_TARIH": f"{od['tarih']} tarihinde", "ERTESI_AY_GUNU": f"ertesi ayın {od['gun']}. {'iş ' if od['is_gunu'] else ''}günü" if od["gun"] else "ertesi ay",
             "HARCAMADAN_SONRA": f"harcamadan {od['gun']} {'iş ' if od['is_gunu'] else ''}gün sonra"}.get(od["tip"], "?")
    return (f"### {k['kurum']} · {k['baslik']}\n"
            f"- **Servisler:** {', '.join(k['servisler']) or '—'}{' · mağaza: ' + ', '.join(KANAL[m] for m in k['magaza_kampanyasi']) if k['magaza_kampanyasi'] else ''}\n"
            f"- **Ödül:** {o['tur'] or '?'} {deger}{' (' + o['birim'] + ')' if o['birim'] != 'TL' else ''} · {'; '.join(tavan) or 'sınır yok/okunamadı'}"
            f"{' · yenilenme: ' + l['yenilenme'].lower() if l['yenilenme'] else ''}\n"
            f"- **Dönem:** {d['baslangic'] or '?'} → {d['bitis'] or '?'} · **İade:** {odeme}\n"
            f"- **Kanal:** {', '.join(KANAL[c] for c in k['kanal']['kanallar']) or 'belirsiz'}{' — ' + k['kanal']['not'] if k['kanal']['not'] else ''}\n"
            + ("".join(f"- **Kademe:** {x['satir']}\n" for x in k["odul"].get("kademeler") or []))
            + (f"- **Sorulacak:** {'; '.join(s['soru'] for s in k.get('sorulacak') or [])}\n" if k.get("sorulacak") else "")
            + (f"- **Şartlar:** {', '.join(rozet)}\n" if rozet else "")
            + (f"- **Ön koşul:** {u['on_kosul']}\n" if u["on_kosul"] else "")
            + (f"- **Kart:** {u['kart_notu']}\n" if u["kart_notu"] else "")
            + (f"- ⚠️ **Kontrol:** {', '.join(k['kontrol'])}\n" if k["kontrol"] else "")
            + f"- [Kaynak]({k['kaynak']})\n")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sonuc = calistir()
    ham = json.loads((KOK / "veri" / "ham.json").read_text(encoding="utf-8"))
    # bu çalışmada okunamayıp önceki verisi korunan kurumlar (uygulama "güncel olmayabilir" diyebilsin)
    sonuc["eski_veri"] = sorted(k for k, v in ham["kaynaklar"].items() if v.get("eski_veri"))
    # her kurumun gerçekten en son okunduğu an: uygulama "art arda iki okumada yok" derken buna bakar (KURALLAR 57)
    sonuc["okundular"] = {k: v["okundu"] for k, v in ham["kaynaklar"].items() if v.get("okundu")}
    # uygulamadan "Eksik bildir"le gelen kampanyalar (Google Form yanıtları) ve bildirimlerin durumları
    bildirimler.yaz(bildirimler.isle(sonuc, bildirimler.indir_csv()))
    (KOK / "veri" / "kampanyalar.json").write_text(json.dumps(sonuc, ensure_ascii=False, indent=1), encoding="utf-8")
    ks = sonuc["kampanyalar"]
    rapor = [f"# Abonelik kampanyaları ({len(ks)} etkin)\n", f"Toplama: {sonuc['uretim']}"
             + (f" · ⚠️ okunamadı, önceki veri: {', '.join(sonuc['eski_veri'])}" if sonuc["eski_veri"] else "")
             + f" · biten: {len(sonuc['bitenler'])} · elenen (abonelikle ilgisiz): {len(sonuc['elenenler'])}"
             + f" · denetimde elenen: {len(sonuc['denetim_elenenler'])}\n"]
    # yazmadan önceki denetim (ayirici.denetle): neyi eledi, neyi uyarıyla bıraktı
    rapor.append("## Denetim: yayına çıkmayanlar\n")
    rapor.append("Kurallar: yüzde ödülün oranı 0 / okunamadıysa ya da kampanyada hiç servis ve mağaza yoksa kampanya yayına çıkmaz.\n")
    rapor += [f"- ⛔ {e['kurum']} · {e['baslik']} — {'; '.join(e['denetim'])} ([kaynak]({e['kaynak']}))" for e in sonuc["denetim_elenenler"]] or ["- yok"]
    rapor.append("\n## Denetim: tarihi olmayan, yayında kalanlar (elle bakılmalı)\n")
    rapor.append("Kaynak başlangıç da bitiş de yazmıyor: çoğu süresiz teklif, ama kampanya bitmiş olabilir.\n")
    rapor += [f"- ⚠️ {e['kurum']} · {e['baslik']} ([kaynak]({e['kaynak']}))" for e in sonuc["denetim_uyarilar"]] or ["- yok"]
    rapor.append("")
    rapor.append(f"## Bakılacak şartlar ({len(sonuc['bakilacak_sartlar'])})\n")
    rapor.append("Şart olabilecek ama tanınmayan cümleler. Bakılınca izi toplayici/sart_bakilanlar.json'a yazılır, bir daha çıkmaz.\n")
    rapor += [f"- ❔ {b['kurum']} · {b['baslik']}: “{b['cumle']}” `{b['iz']}` ([kaynak]({b['kaynak']}))" for b in sonuc["bakilacak_sartlar"]] or ["- yok"]
    rapor.append("")
    # madde 7: uygulamada karşılığı olmayan servis adları (uygulamaya servis ya da eş ad eklenmeli)
    olmayan = uygulamada_olmayanlar(ks)
    rapor.append("## Uygulamada karşılığı olmayan servis adları\n")
    rapor += [f"- **{ad}** ({len(ids)} kampanya): {', '.join(ids[:5])}" for ad, ids in olmayan.items()] or ["- yok, hepsi eşleşti"]
    rapor.append("")
    for k in sorted(ks, key=lambda x: (x["kurum"], x["baslik"])):
        rapor.append(satir(k))
    rapor.append("\n## Elenenler\n")
    rapor += [f"- {e['kurum']} · {e['baslik']} ({e['neden']})" for e in sonuc["elenenler"]]
    if sonuc.get("hatalar"):   # okunamayan sayfa listeyi durdurmaz ama gizli de kalmaz
        rapor += ["", f"## Okunurken hata veren sayfalar ({len(sonuc['hatalar'])})", ""] + [f"- {h['kurum']}: [{h['baslik']}]({h['kaynak']}): {h['hata']}" for h in sonuc["hatalar"]]
        print(f"UYARI: {len(sonuc['hatalar'])} sayfa okunurken hata verdi")
    (KOK / "veri" / "rapor.md").write_text("\n".join(rapor), encoding="utf-8")
    print(f"{len(ks)} etkin kampanya, {len(sonuc['bitenler'])} biten, {len(sonuc['elenenler'])} elenen, "
          f"{len(sonuc['denetim_elenenler'])} denetimde elenen, {len(sonuc['denetim_uyarilar'])} tarihsiz uyarı; "
          f"kontrol isteyen: {sum(1 for k in ks if k['kontrol'])}")
    if olmayan:
        print("Uygulamada karşılığı olmayan servis adları: " + ", ".join(f"{ad} ({len(ids)})" for ad, ids in olmayan.items()))
