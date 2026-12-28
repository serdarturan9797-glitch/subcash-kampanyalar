"""GitHub ve sahibinin bilgisayarı aynı listeye yazar: birleştirme, ani kısalma, özet ve gerçek bir depoyla gönderme."""
import contextlib
import datetime
import io
import json
import pathlib
import subprocess
import tempfile
import unittest
from unittest import mock

from toplayici import calistir as c
from toplayici import gonderim as g

BUGUN = "2026-12-28"


def kay(ad, okundu, **ek):
    return {"adresler": 1, "kampanyalar": [{"url": f"https://x/{ad}", "baslik": ad, "metin": ad}], "hatalar": [], "okundu": okundu, **ek}


def kam(i, bitis="2027-01-31", oran=50, kurum="Papara", servisler=("Netflix",)):
    return {"id": i, "kurum": kurum, "baslik": i, "donem": {"baslangic": None, "bitis": bitis}, "odul": {"oran": oran, "tutar": None}, "limitler": {}, "servisler": list(servisler)}


class Birlestirme(unittest.TestCase):
    def test_her_okuyucu_kendi_okudugunu_yazar(self):
        # GitHub pazartesi okurken bilgisayar Papara'yı okuyup göndermiş: GitHub'ın okuyamadığı Papara eskisiyle ezilmez
        yayinda = {"tarih": "2026-12-28T13:30:00", "kaynaklar": {"Papara": kay("yeni", "2026-12-28T13:20:00"), "Tami": kay("eski", "2026-12-21T12:00:00")}}
        github = {"tarih": "2026-12-28T14:30:00", "kaynaklar": {"Papara": kay("bayat", "2026-12-04T10:00:00", korundu=True), "Tami": kay("taze", "2026-12-28T14:30:00")}}
        r = g.birlestir(yayinda, github)["kaynaklar"]
        self.assertEqual(("yeni", "taze"), (r["Papara"]["kampanyalar"][0]["baslik"], r["Tami"]["kampanyalar"][0]["baslik"]))

    def test_bilgisayar_yalniz_kendi_kurumlarini_degistirir(self):
        yayinda = {"tarih": "2", "kaynaklar": {"Tami": kay("taze", "2026-12-28T14:30:00"), "Papara": kay("bayat", "2026-12-04T10:00:00")}}
        pc = {"tarih": "1", "kaynaklar": {"Tami": kay("eski", "2026-12-21T12:00:00"), "Papara": kay("yeni", "2026-12-28T13:20:00")}}
        r = g.birlestir(yayinda, pc)
        self.assertEqual(("taze", "yeni", "2"), (r["kaynaklar"]["Tami"]["kampanyalar"][0]["baslik"], r["kaynaklar"]["Papara"]["kampanyalar"][0]["baslik"], r["tarih"]))


class Kisalma(unittest.TestCase):
    def test_biten_kampanya_kisalma_sayilmaz(self):
        eski = {"kampanyalar": [kam(f"b{i}", "2026-12-27") for i in range(90)] + [kam(f"s{i}") for i in range(20)]}
        self.assertIsNone(g.azalma(eski, {"kampanyalar": [kam(f"s{i}") for i in range(18)]}, BUGUN))

    def test_bozuk_okuma_gonderilmez(self):
        eski = {"kampanyalar": [kam(f"s{i}") for i in range(20)]}
        self.assertIn("20 iken 5", g.azalma(eski, {"kampanyalar": [kam(f"s{i}") for i in range(5)]}, BUGUN))


class Ozet(unittest.TestCase):
    def test_ne_geldi_ne_gitti_ne_degisti(self):
        s = g.ozet({"kampanyalar": [kam("kalan", "2026-12-31"), kam("giden")]}, {"kampanyalar": [kam("kalan", "2027-03-31", 25), kam("gelen")]},
                   {"kaynaklar": {"Papara": kay("x", "1"), "Hadi": kay("y", "1", korundu=True)}}, ["Papara", "Hadi"], BUGUN)
        for x in ("YENİ GELENLER (1)", "Papara: gelen (son gün 31.01.2027)", "- Papara: giden", "son gün 31.12.2026 → 31.03.2027", "oran %50 → 25", "Okunamayan kurum: Hadi"):
            self.assertIn(x, s)
        self.assertIn("BAKILACAK ŞARTLAR (0)\n- yok", s)

    def test_bakilacak_sart_yazilir(self):
        s = g.ozet({"kampanyalar": []}, {"kampanyalar": [], "bakilacak_sartlar": [{"kurum": "Papara", "baslik": "Platform", "cumle": "Yalnızca Altın üyeler."}]}, {"kaynaklar": {}}, [], BUGUN)
        self.assertIn("BAKILACAK ŞARTLAR (1)\n- Papara: Platform\n  Bankanın cümlesi: Yalnızca Altın üyeler.", s)


class Eskime(unittest.TestCase):
    def test_bilgisayar_gecen_hafta_okuduysa_eski_degil(self):
        b = datetime.date(2026, 12, 28)
        self.assertFalse(c.eskimis({"okundu": "2026-12-21T13:00:00"}, b))
        self.assertTrue(c.eskimis({"okundu": "2026-12-19T13:00:00"}, b))
        self.assertTrue(c.eskimis({}, b))


class Secim(unittest.TestCase):
    def test_bilgisayardan_okunanlarin_hepsi_kaynaklarda_var(self):
        from toplayici.kaynaklar import KAYNAKLAR
        adlar = {k.kurum.replace("İ", "i").replace("I", "ı").lower().replace(" ", "") for k in KAYNAKLAR}
        self.assertEqual([], [x for x in g.BILGISAYARDAN if x not in adlar])


class Gonderme(unittest.TestCase):
    """Gerçek git ile: iki kopya, bir ortak depo (internete çıkmaz)."""
    def git(self, yer, *a):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=yer, check=True, capture_output=True, text=True, encoding="utf-8").stdout

    def test_okurken_obur_okuyucu_gondermisse_birlesir(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            d = pathlib.Path(d); ana = d / "ana.git"; self.git(d, "init", "--quiet", "--bare", "-b", "main", str(ana))
            def yaz(yer, ham, liste, okuma=None):
                (yer / "veri").mkdir(exist_ok=True)
                (yer / g.HAM).write_text(json.dumps(ham), encoding="utf-8"); (yer / g.LISTE).write_text(json.dumps(liste), encoding="utf-8")
            ilk = {"tarih": "1", "kaynaklar": {"Papara": kay("p0", "2026-12-04"), "Tami": kay("t0", "2026-12-21")}}
            for ad in ("pc", "github"):
                self.git(d, "clone", "--quiet", str(ana), ad); self.git(d / ad, "checkout", "--quiet", "-B", "main")
                self.git(d / ad, "config", "user.name", "t"); self.git(d / ad, "config", "user.email", "t@t")
                if ad == "pc":
                    yaz(d / ad, ilk, {"kampanyalar": []}); self.git(d / ad, "add", "."); self.git(d / ad, "commit", "-qm", "ilk"); self.git(d / ad, "push", "-q", "origin", "main")
                else:
                    self.git(d / ad, "pull", "-q", "origin", "main")
            def gonder(yer, kaynaklar, sonuc=0):
                ham = json.loads((yer / g.HAM).read_text(encoding="utf-8")); ham["kaynaklar"].update(kaynaklar); yaz(yer, ham, {"kampanyalar": []})
                with mock.patch.object(g, "KOK", yer), mock.patch.object(g.runpy, "run_module") as yeniden:
                    with contextlib.redirect_stdout(io.TextIOWrapper(io.BytesIO(), encoding="utf-8")):
                        self.assertEqual(sonuc, g.main(["--mesaj", "deneme"]))
                return yeniden.called
            self.assertFalse(gonder(d / "pc", {"Papara": kay("p1", "2026-12-28T13:20", bu_calisma=True)}))
            self.assertTrue(gonder(d / "github", {"Papara": kay("p0", "2026-12-04", bu_calisma=True, korundu=True), "Tami": kay("t1", "2026-12-28T14:30", bu_calisma=True)}), "liste yeniden yazılır")
            gonder(d / "pc", {"Papara": kay("p0", "2026-12-04", bu_calisma=True, korundu=True)}, sonuc=3)   # hiçbiri okunamadı: gönderilmez
            son = json.loads(self.git(ana, "show", f"main:{g.HAM}"))["kaynaklar"]
            self.assertEqual(("p1", "t1"), (son["Papara"]["kampanyalar"][0]["baslik"], son["Tami"]["kampanyalar"][0]["baslik"]))


if __name__ == "__main__":
    unittest.main()
