# SubCash kampanya toplayıcı

Bankaların ve cüzdanların **kendi** kampanya sayfalarını okur, yalnız **abonelikle ilgili** kampanyaları seçer
(dijital platform, müzik, yapay zekâ, oyun üyeliği, App Store / Google Play) ve koşullarını alanlara ayırır.
Başka bir derleme sitesine bağlı değildir; yapay zekâ kullanmaz, emin olamadığı alanı "kontrol" diye işaretler.

## Kaynaklar

- **Cüzdan / ödeme:** Papara, Paycell, Tami, Uption, TKPAY, Vodafone Pay, Pep, iyzico, Pokus, İstanbulkart
- **Banka / kart programı:** Bonus (Garanti BBVA), Maximum (İş Bankası), World (Yapı Kredi), Axess (Akbank), VakıfBank,
  Bankkart (Ziraat), Enpara, QNB, ON Dijital (Burgan), Hayat Finans, TEB (+ CEPTETEB), N Kolay, Paraf (Halkbank),
  Hadi (TOM Bank), Getirfinans, DenizBank (DenizKartım)
- **Operatör / üyelik:** Turkcell (TV+, lifebox, fizy… kampanyaları), Türk Telekom, Vodafone (hat), Trendyol Plus (Spotify'ın teklif sayfasından)
- **Katılım bankaları:** Kuveyt Türk, Türkiye Finans (Happy Card), Albaraka Türk, Vakıf Katılım, Ziraat Katılım, Emlak Katılım, Dünya Katılım
- **Diğer bankalar:** Ziraat Dinamik, HSBC, Odeabank, Şekerbank, Anadolubank, Alternatif Bank, American Express
- **Cüzdan / sadakat / akaryakıt:** AHL Pay, Poca, Hopi, Money Kart, Zubizu, Opet, Shell, Petrol Ofisi, Hayhay (hayhay.com), Rubikpara
- **Üyelik / bilet / iş yeri ağı:** Pazarama (Pazarama Plus avantajları; bağlantılar ana sayfada, ad sayfa içeriğinden), Chippin (liste
  Next.js: kampanyalar sayfadaki `__NEXT_DATA__` verisinden), Passo (koşullar tek sayfada, "… Kampanya Koşulları" bölümleri; `TekSayfa`)
- **Kaynağı olmayan (kart havuzunda var, kampanyası toplanmıyor):** Visa (visa.com.tr'de yalnız yurt dışı Visa Offers teklifleri var),
  Mastercard (mastercard.com.tr küresel siteye yönleniyor, Türkiye bireysel kampanya listesi yok), TotalEnergies (site eski şifreleme
  kullanıyor: Chrome da bağlanamıyor, ERR_SSL_VERSION_OR_CIPHER_MISMATCH)
- Bitiş işareti (`son`) verilmeyen kaynakta asıl içerik, başlığın ardından en çok madde (•) gelen geçişten alınır (`_madde_yogun`).
- Bankaların yüzlerce kampanyası var; listede adresinde/yazısında abonelik izi olanlar açılır (`aday()` ön süzgeci).
- Vodafone Pay'in "Faturana Yansıt" kampanyaları kart adı **Vodafone Pay** ile kaydedilir (`odeme_yolu`: "Faturana Yansıt (Vodafone Pay)").

## Kampanya resmi (`gorsel`)

Her kampanyaya sayfasındaki resmin **adresi** yazılır (paylaşım resmi `og:image`, yoksa `ortak.DESEN`'deki kuruma özel yer).
Resmin kendisi bu depoya konmaz; uygulama kurumun sitesinden indirir. Logo, QR, genel paylaşım resmi ve aynı kurumun birden çok
kampanyasında tekrar eden resim kampanya resmi sayılmaz (`null`). Eski ham veriyi siteleri baştan okumadan doldurmak:
`python -m toplayici.gorseller` sonra `python -m toplayici.yaz`.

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

**Yazmadan önce denetim** (`ayirici.denetle`): yüzde ödülün oranı 0 / okunamadıysa ya da kampanyada hiç servis ve mağaza yoksa
kampanya yayına çıkmaz (`kampanyalar.json` → `denetim_elenenler`). Başlangıç da bitiş de yoksa yayında kalır ama `kontrol`a
"tarih yok" yazılır (`denetim_uyarilar`). İkisi de `rapor.md`'nin başında listelenir.
Şemada karşılığı olmayan durumlarda güvenli değer seçilir ve `kontrol`a yazılır: harcama tutarına göre kademe → en düşük kademe;
dövizle tavan ("en fazla 5$") → TCMB alış kuruyla TL'ye çevrilip aşağı yuvarlanır (kur okunamazsa boş kalır).
| `servisler.json` | Uygulamanın indirdiği servis kataloğu: servisler, paketler, fiyatlar (`toplayici/fiyat_yayin.py`) |

## Servis fiyatları (ayda bir)

```
python -m toplayici.fiyatlar        # oku, karşılaştır: veri/fiyat/okuma.json, oneri.json, rapor.md
python -m toplayici.fiyat_yayin     # taslak + veri/fiyat/bekleyen.md ; --yaz: denetimden geçerse veri/servisler.json
python -m unittest discover -s testler -t .
```

Aylık okuma sahibinin bilgisayarında çalışır: `fiyat_gorevi_kur.ps1` bir kez kurar (her ayın 1'i 15:00), `fiyat_gorevi.ps1` okur ve
gönderir. GitHub'daki `fiyat.yml` yalnız elle başlatılan yedektir.

Kaynaklar `toplayici/fiyat_kaynaklari.json`, sahibinin kararları `toplayici/fiyat_kararlari.json`. Kurallar iki dosyanın başında yazılıdır.
Google Play'in genel sayfası yalnız fiyat aralığı verir; Play fiyatı ancak "elle" kararıyla girer.

## Kampanya alanları (`kampanyalar.json` → `kampanyalar[]`)

- `id` (kurum:sayfa), `kurum`, `baslik`, `kaynak` (resmi sayfa)
- `servisler`: katalog kimlikleri (Netflix, Amazon Prime, ChatGPT…); `magaza_kampanyasi`: mağazanın kendisine verilen kampanya (`app_store` / `google_play`)
- `odul`: `tur` (NAKIT / PUAN / INDIRIM / BEDAVA_DONEM), `birim`, `deger_tipi` (YUZDE / SABIT), `oran`, `tutar`,
  `kademeler`: ödül kişiye ya da ödemenin sırasına göre değişiyorsa her kademe (`kosul`: ODEME_YOLUNA_YENI / ODEME_YOLUNU_KULLANMIS /
  ILK_ODEME / SONRAKI_ODEMELER, `tutar`, `yuzde_yuz`: "harcama tutarı kadar", `satir`: kaynaktaki cümle). Kademeli kampanyada
  `tutar` / `toplam_tavan` **az olan** kademedir; uygulama hangisinin geçerli olduğunu sorar
- `limitler`: `toplam_tavan`, `aylik_tavan`, `islem_tavani`, `harcama_tabani` ("300 TL'ye kadar harcamanın %50'si"), `en_az_harcama`, `tek_islemde`,
  `aylik_islem_siniri`, `musteri_basina_bir_kez`, `ilk_harcama` (yalnız ilk ödeme sayılır), `yenilenme` (AYLIK / KAMPANYA),
  `limit_kime` (HAT: telefon numarası / KART: her kart ayrı / KISI: müşteri), `ortak_limit` (kişinin kartları için tek limit)
- `donem`: `baslangic`, `bitis`
- `kanal`: `kanallar` (direct / google_play / app_store), `yalniz_web`, `not`, `belirsiz`: kaynak ödeme yerini söylemiyor
  (`kanallar` boş kalır, üçü birden **yazılmaz**; uygulama sorar)
- `uygunluk`: `yeni_musteri`, `servise_yeni`, `odeme_yoluna_yeni` (ödeme yolunu ilk kez kullanana), `katilim_gerekli`, `kimlik_dogrulama`,
  `odeme_yolu` (örn. Faturana Yansıt), `operator`, `on_kosul`, `kart_notu`, `birlesmez`
- `odeme` (iade ne zaman gelir): `tip` (HEMEN / HARCAMADAN_SONRA / ERTESI_AY_GUNU / SABIT_TARIH), `gun`, `is_gunu`, `tarih`
- `kosullar`: koşul cümleleri (ekranda madde madde gösterilir); `kontrol`: emin olunamayan alanlar
- `kopyalar`, `kaynaklar`: yalnız ödeme yeri farklı kopyalar (aynı kurumun App Store / Google Play sayfaları) tek kampanyada
  birleşir; kanallar birleşir, öbür sayfaların kimlikleri ve adresleri burada kalır
- `sorulacak`: uygulamanın "Kullan" derken kullanıcıya soracakları (`kod`: kanal / katilim / ilk_odeme / yeni_musteri / odul / kademe,
  `soru`; kademe sorusunda `secenekler`: cevap → kademenin `kosul`u)

## Kart havuzu (`veri/kartlar.json`)

`python -m toplayici.kartlar` yazar (kaynak: `toplayici/kartlar.py`, görünüm: `toplayici/kart_gorunum.py`).
Uygulama kart eklerken bu listeden seçtirir: kurum → kart.

- `kurumlar[]`: `id`, `ad`, `tur` (banka / katilim / dijital_banka / cuzdan / operator / odeme_agi / sadakat / akaryakit), `kaynak`, `kampanya_toplaniyor`,
  `dogrulama` (resmi = bankanın sitesinden; referans = yalnız referans uygulamanın kart listesinde görüldü)
- `kartlar[]`: `id` (asla yeniden kullanılmaz, silinmez), `kurum`, `ad`, `tur` (kredi / sanal_kredi / banka / sanal_banka / kredi_banka / on_odemeli / cuzdan / operator / odeme_agi / sadakat / akaryakit), `dogrulama`,
  `segment` (standart / gold / platinum / premium / genc / aidatsiz / emekli / taraftar / ticari), `aktif`, `eski_idler`,
  `programlar[]` (`id` = kampanyalar.json'daki `kurum`; isteğe bağlı `baslangic` / `bitis`: TEB kredi kartları 10 Ocak 2027'de Bonus'tan Maximum'a geçer; `ortak: true` = başka bankanın programı: Şeker Bonus, Odea Axess, ON Maximum, Anadolubank / Albaraka / VakıfBank World, Dünya / Emlak Katılım Paraf — o programın kampanyası karta geçebilir, koşullarına bakılmalı),
  `odeme_yollari` (cüzdanlarda: kart, faturana_yansit), `renk` (çizilmiş kartın zemini), `gorsel` (bankanın sitesindeki **resmi görselin adresi**;
  görsel buraya konmaz, uygulama indirir), `ag` (mastercard / visa / troy / amex), `grup` (kart eklerken tek satırda toplanan varyantın ana kartı), `not`
- Kampanya kartlara programla eşlenir: Bonus kampanyası bütün Bonus kartlarına.
- 59 kurum (referans uygulamanın kart ekleme listesindeki kurumların hepsi); kampanyası toplananlar `kampanya_toplaniyor: true`.
- `python -m toplayici.kart_gorunum` bütün görsel adreslerini yoklar.

## Yeni kurum eklemek

`toplayici/kaynaklar.py` içinde `Kaynak`'tan bir sınıf: liste adresi, kampanya bağlantısı deseni, metnin başlangıç / bitiş işaretleri.
Liste sayfası tıklamayla açılıyorsa `adresler()`, ayrıntı JavaScript ile doluyorsa `tarayiciyla = True`.

## GitHub'da çalışma

- `.github/workflows/topla.yml` her **pazartesi 06:00**'da ve **her ayın 1'i 20:00**'de (Türkiye; kampanyalar genelde ayın 1'inde yenilenir) çalışır; **Actions → Kampanyaları topla → Run workflow** ile elle de başlatılır
  (isteğe bağlı: yalnız bazı kurumlar, örn. `tami tkpay`). Sonuç değiştiyse `veri/` klasörünü kendisi kaydeder.
- Uygulamanın indireceği adres: `https://raw.githubusercontent.com/serdarturan9797-glitch/subcash-kampanyalar/main/veri/kampanyalar.json`
- Bir kurum okunamazsa (site değişti ya da erişimi engelledi) o kurumun **son başarılı verisi korunur** ve `kampanyalar.json` → `eski_veri` listesinde adı yazar.
  Güvenlik kontrolü / bot engeli sayfaları kampanya sayılmaz ve **aşılmaya çalışılmaz**.
  Yalnız bazı sayfalar okunamazsa o sayfaların önceki kaydı korunur.
- **Papara, Pep, Axess, Türkiye Finans, Ziraat Katılım, Opet** GitHub sunucularını engelliyor ya da onlara boş liste gösteriyor (403 / bot kontrolü / bağlantı kesme).
  Bunları bu bilgisayardan güncellemek için: `.\yerelde_guncelle.ps1`

## Eksik bildir (`veri/bildirim.json`)

Uygulamada elle eklenen (kişisel olmayan) bir kampanyanın sayfasında **Eksik bildir**, havuzdaki bir kampanyada **Hata bildir** var.
Uygulama sahibinin Google Form'unu **doldurulmuş** açar; kullanıcı formda Gönder'e basar. Ad, hesap gönderilmez; yalnız kampanya
bilgisi ve rastgele bir numara (`SB-XXXXXX`).

**Form (bir kez):** Sorular (başlıklar bu sözcüklerle başlamalı): *Bildirim no*, *Tür* (çoktan seçmeli: `Eksik kampanya`, `Hatalı bilgi`),
*Kart programı*, *Kampanya adı*, *Servisler*, *Ödül*, *Aylık limit*, *Bitiş tarihi*, *Kaynak bağlantısı*, *Açıklama*. E-posta toplama kapalı.
Formun "Önceden doldurulmuş bağlantı"sındaki `entry.N` kimlikleri `bildirim.json` → `form.alanlar`'a
(`no, tur, program, baslik, servisler, odul, limit, bitis, kaynak, not`), formun adresi `form.adres`'e yazılır.

**Yanıtlar:** Formun yanıt tablosu → Dosya → Paylaş → Web'de yayınla → CSV. Bu adres depoya yazılmaz; GitHub'da
Settings → Secrets and variables → Actions → `BILDIRIM_CSV`.

**Her taramada** (`toplayici/bildirimler.py`, `yaz` aşamasında): eksik kampanya toplananlar arasında varsa `zaten_havuzda`,
süresi geçmişse `suresi_doldu`, yoksa `kampanyalar.json`'a eklenir (`id`: `bildirim:SB-…`, `kontrol`: kullanıcı bildirdi) → `havuza_eklendi`.
Hatalı bilgi bildirimi `alindi` olur; sahibinin kararı `durumlar` içine `"elle": true` ile yazılır (`duzeltildi` / `reddedildi`, `not`).
Uygulama bu dosyayı havuzla birlikte indirir ve Ayarlar → Yönetim → *Bildirdiklerim*'de durumları gösterir.
