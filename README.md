# SubCash kampanya toplayıcı

Bankaların ve cüzdanların **kendi** kampanya sayfalarını okur, yalnız **abonelikle ilgili** kampanyaları seçer
(dijital platform, müzik, yapay zekâ, oyun üyeliği, App Store / Google Play) ve koşullarını alanlara ayırır.
Başka bir derleme sitesine bağlı değildir; yapay zekâ kullanmaz, emin olamadığı alanı "kontrol" diye işaretler.

## Kaynaklar

- **Cüzdan / ödeme:** Papara, Paycell, Tami, Uption, TKPAY, Vodafone Pay, Pep, iyzico, Pokus
- **Banka / kart programı:** Bonus (Garanti BBVA), Maximum (İş Bankası), World (Yapı Kredi), Axess (Akbank), VakıfBank,
  Bankkart (Ziraat), Enpara, QNB, ON Dijital (Burgan), Hayat Finans, TEB (+ CEPTETEB), N Kolay
- Bankaların yüzlerce kampanyası var; listede adresinde/yazısında abonelik izi olanlar açılır (`aday()` ön süzgeci).
- Vodafone Pay'in "Faturana Yansıt" kampanyaları kart adı **Vodafone Pay** ile kaydedilir (`odeme_yolu`: "Faturana Yansıt (Vodafone Pay)").

## Çalıştırma

```
python -m pip install playwright   # bir kez (bilgisayardaki Chrome kullanılır, ayrı tarayıcı indirmez)
python -m toplayici.calistir        # hepsini oku ve yaz
python -m toplayici.calistir tami   # yalnız bir kurumu yeniden oku (boşluklu adlar bitişik de yazılır: vodafonepay)
python -m toplayici.yaz             # siteleri okumadan, son ham veriden yeniden ayır
```

## Çıktılar (`veri/`)

| Dosya | İçerik |
|---|---|
| `ham.json` | Her kurumun okunan kampanya sayfaları: başlık, adres, koşul metni |
| `kampanyalar.json` | Uygulamanın indireceği dosya: etkin abonelik kampanyaları, alanlarına ayrılmış |
| `rapor.md` | İnsan için okunur özet + elenen kampanyalar ve nedenleri |
| `servisler.json` | SubCash'in servis kataloğundan (kimlik, ad, kategori) |

## Kampanya alanları (`kampanyalar.json` → `kampanyalar[]`)

- `id` (kurum:sayfa), `kurum`, `baslik`, `kaynak` (resmi sayfa)
- `servisler`: katalog kimlikleri (Netflix, Amazon Prime, ChatGPT…); `magaza_kampanyasi`: mağazanın kendisine verilen kampanya (`app_store` / `google_play`)
- `odul`: `tur` (NAKIT / PUAN / INDIRIM / BEDAVA_DONEM), `birim`, `deger_tipi` (YUZDE / SABIT), `oran`, `tutar`
- `limitler`: `toplam_tavan`, `aylik_tavan`, `islem_tavani`, `harcama_tabani` ("300 TL'ye kadar harcamanın %50'si"), `en_az_harcama`, `tek_islemde`,
  `aylik_islem_siniri`, `musteri_basina_bir_kez`, `ilk_harcama`, `yenilenme` (AYLIK / KAMPANYA)
- `donem`: `baslangic`, `bitis`
- `kanal`: `kanallar` (direct / google_play / app_store), `yalniz_web`, `not`
- `uygunluk`: `yeni_musteri`, `servise_yeni`, `katilim_gerekli`, `kimlik_dogrulama`, `odeme_yolu` (örn. Faturana Yansıt), `operator`, `on_kosul`, `kart_notu`, `birlesmez`
- `odeme` (iade ne zaman gelir): `tip` (HEMEN / HARCAMADAN_SONRA / ERTESI_AY_GUNU / SABIT_TARIH), `gun`, `is_gunu`, `tarih`
- `kosullar`: koşul cümleleri (ekranda madde madde gösterilir); `kontrol`: emin olunamayan alanlar

## Yeni kurum eklemek

`toplayici/kaynaklar.py` içinde `Kaynak`'tan bir sınıf: liste adresi, kampanya bağlantısı deseni, metnin başlangıç / bitiş işaretleri.
Liste sayfası tıklamayla açılıyorsa `adresler()`, ayrıntı JavaScript ile doluyorsa `tarayiciyla = True`.

## GitHub'da çalışma

- `.github/workflows/topla.yml` her **pazartesi 06:00**'da (Türkiye) çalışır; **Actions → Kampanyaları topla → Run workflow** ile elle de başlatılır
  (isteğe bağlı: yalnız bazı kurumlar, örn. `tami tkpay`). Sonuç değiştiyse `veri/` klasörünü kendisi kaydeder.
- Uygulamanın indireceği adres: `https://raw.githubusercontent.com/serdarturan9797-glitch/subcash-kampanyalar/main/veri/kampanyalar.json`
- Bir kurum okunamazsa (site değişti ya da erişimi engelledi) o kurumun **son başarılı verisi korunur** ve `kampanyalar.json` → `eski_veri` listesinde adı yazar.
  Güvenlik kontrolü / bot engeli sayfaları kampanya sayılmaz ve **aşılmaya çalışılmaz**.
  Yalnız bazı sayfalar okunamazsa o sayfaların önceki kaydı korunur.
- **Papara, Pep, Axess** GitHub sunucularını engelliyor (403 / bot kontrolü / bağlantı kesme).
  Bunları bu bilgisayardan güncellemek için: `.\yerelde_guncelle.ps1`
