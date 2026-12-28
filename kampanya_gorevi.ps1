# Kampanya okuması, sahibinin bilgisayarından (Türkiye bağlantısı). Ayın 1, 2 ve 15'inde 13:00; bilgisayar kapalıysa açılınca başlar.
# Elle: masaüstü "SubCash Otomatik GitHub" → "Kampanyaları tara" (GitHub'ın okuyamadığı kurumlar) ya da "Bütün kampanyaları tara".
# YALNIZ bu iş için ayrılmış kopyada çalışır (otomatik_kur.ps1 hazırlar): başlarken GitHub'daki son hâle döner.
# Okuma, sınama ya da denetim başarısızsa hiçbir şey gönderilmez; yayındaki liste kalır.
param([switch]$Hepsi, [switch]$Otomatik, [switch]$Dene)   # -Dene: üç küçük kurumu okur, hiçbir şey göndermez, masaüstündeki raporlara dokunmaz
$ErrorActionPreference = "Continue"
$env:PYTHONUTF8 = "1"; $env:GIT_TERMINAL_PROMPT = "0"; $env:GCM_INTERACTIVE = "never"
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$is = "C:\SubCashWork"; $depo = "$is\kampanya-gorevi"; $yerel = "$is\kampanya-toplayici"; $damga = "$is\otomatik\son-okuma.txt"
$masa = Join-Path ([Environment]::GetFolderPath("Desktop")) "SubCash Otomatik GitHub"
New-Item -ItemType Directory -Force $masa | Out-Null
# Yazılar önce burada tutulur, bitince masaüstüne kopyalanır: bilgisayar yeni açılmışken masaüstü klasörü bir an yazılamıyor, okuma bu yüzden duruyordu.
$gunluk = "$is\otomatik\Kampanya son çalışma.txt"; $rapor = "$is\otomatik\Kampanya raporu.txt"
if ($Dene) { $gunluk = "$is\otomatik\deneme-gunlugu.txt"; $rapor = "$is\otomatik\deneme-raporu.txt" }
$bugun = Get-Date -Format "yyyy-MM-dd"
if ($Otomatik -and (Test-Path $damga) -and (Get-Content $damga -Raw).Trim() -eq $bugun) { exit 0 }   # bugün zaten okundu

$kilit = New-Object System.Threading.Mutex($false, "SubCashKampanyaGorevi")
if (-not $kilit.WaitOne(0)) { exit 0 }   # zaten çalışıyor
"Başladı: $(Get-Date -Format 'dd.MM.yyyy HH:mm') ($(if ($Hepsi) { 'bütün kurumlar' } else { 'GitHub''ın okuyamadığı kurumlar' }))" | Out-File $gunluk -Encoding utf8

function Copy-Masa {
    if ($Dene) { return }
    foreach ($d in $gunluk, $rapor) { for ($n = 1; (Test-Path $d) -and $n -le 5; $n++) { try { Copy-Item $d $masa -Force -ErrorAction Stop; break } catch { Start-Sleep 3 } } }
}
function Write-Gunluk([string]$s) { $s | Out-File $gunluk -Append -Encoding utf8 }
. (@("$PSScriptRoot\bildirim.ps1", "$depo\bildirim.ps1") | Where-Object { Test-Path $_ } | Select-Object -First 1)
function Stop-Is([string]$neden) {
    if (Test-Durduruldu) {
        Remove-Item $durBayragi -ErrorAction SilentlyContinue
        Write-Gunluk "DURDURULDU: sen durdurdun. GitHub'a bir şey gönderilmedi, liste değişmedi."; Copy-Masa
        Show-Bildirim "SubCash: kampanya okuması durduruldu" "GitHub'a bir şey gönderilmedi, yayındaki liste değişmedi."
        exit 0
    }
    Write-Gunluk "DURDU: $neden. GitHub'a bir şey gönderilmedi, liste değişmedi."; Copy-Masa
    Show-Bildirim "SubCash kampanyaları okunamadı" "$neden. Yayındaki liste değişmedi."
    exit 1
}
function Invoke-Adim([string]$ad, [scriptblock]$ne) {
    if (Test-Durduruldu) { return 1 }
    Write-Gunluk "--- $ad"
    & $ne 2>&1 | ForEach-Object { if ($_ -is [Management.Automation.ErrorRecord]) { $_.Exception.Message } else { "$_" } } | Where-Object { $_ -ne "System.Management.Automation.RemoteException" } | Out-File $gunluk -Append -Encoding utf8
    return $LASTEXITCODE
}

if (-not (Test-Path "$depo\.git")) { Stop-Is "Kurulum eksik (otomatik_kur.ps1 çalıştırılmalı)" }
Set-Location $depo
$py = "$is\fiyat-gorevi\.venv\Scripts\python.exe"   # fiyat okumasının hazır kütüphaneleri
if (-not (Test-Path $py)) { $py = "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" }
if (-not (Test-Path $py)) { $py = "python" }

if ((Invoke-Adim "GitHub'daki son hâl" { git fetch --quiet origin main; if ($LASTEXITCODE -eq 0) { git checkout --quiet -B main origin/main; git reset --quiet --hard origin/main; git clean -fdq toplayici testler veri } }) -ne 0) { Stop-Is "GitHub'a bağlanılamadı" }
$gonderme = @()
git cat-file -e origin/main:toplayici/gonderim.py 2>$null
if ($LASTEXITCODE -ne 0) {
    # düzeltilmiş okuyucu daha GitHub'a gönderilmedi: bilgisayardaki düzeltilmiş hâliyle okunur, HİÇBİR ŞEY gönderilmez
    Copy-Item "$yerel\toplayici\*" "$depo\toplayici" -Recurse -Force; Copy-Item "$yerel\testler\*" "$depo\testler" -Recurse -Force; Copy-Item "$yerel\veri\servisler.json" "$depo\veri" -Force
    $gonderme = @("--gonderme")
}
elseif (Test-Path "$depo\kampanya_gorevi.ps1") { Copy-Item "$depo\kampanya_gorevi.ps1", "$depo\bildirim.ps1", "$depo\simge.ps1" "$is\otomatik" -Force }   # betiğin kendisi de güncellenir
if ($Dene) { $gonderme = @("--gonderme") }
[string[]]$kurumlar = @(); if ($Dene) { $kurumlar += "opet", "poca", "şekerbank" } elseif (-not $Hepsi) { $kurumlar += "bilgisayardan" }   # tek öğeli liste yazıya dönüşüp harf harf gidiyordu
$say = if ($Hepsi) { "from toplayici.topla import KAYNAKLAR as k; print(len({x.kurum for x in k}))" } else { "from toplayici.gonderim import BILGISAYARDAN as b; print(len(b))" }
$toplam = if ($Dene) { 3 } else { [int]("0" + (& $py -c $say 2>$null)) }
$sure = if ($Dene) { "1 dakika" } elseif ($Hepsi) { "2 saat" } else { "20 dakika" }
Show-Bildirim "SubCash: kampanyalar okunuyor" "$toplam kurum, yaklaşık $sure. Saatin yanındaki simgeden izleyebilirsin."
Start-Simge "kampanyalar" "kurum" $toplam $gunluk
if ((Invoke-Adim "Sınamalar" { & $py -W ignore -m unittest discover -s testler -t . }) -ne 0) { Stop-Is "Program sınamadan geçmedi" }
if ((Invoke-Adim "Okuma" { & $py -m toplayici.calistir @kurumlar }) -ne 0) { Stop-Is "Okuma yarıda kaldı" }
$sonuc = Invoke-Adim "Denetim ve gönderme" { & $py -m toplayici.gonderim --mesaj "Kampanyalar güncellendi, bilgisayardan" --ozet $rapor @gonderme }
if ($sonuc -eq 2) { Stop-Is "Liste bir anda çok kısaldı, okuma bozulmuş olabilir" }
if ($sonuc -eq 3) { Stop-Is "Hiçbir kurum okunamadı" }
if ($sonuc -ne 0) { Stop-Is "GitHub'a gönderilemedi" }
if (-not $Dene) { $bugun | Out-File $damga -Encoding ascii }
Write-Gunluk "Bitti: $(Get-Date -Format 'dd.MM.yyyy HH:mm')"; Copy-Masa
$sayi = @{}; foreach ($m in (Select-String -Path $rapor -Pattern '^(YENİ GELENLER|LİSTEDEN ÇIKANLAR|DEĞİŞENLER|BAKILACAK ŞARTLAR) \((\d+)\)' -Encoding utf8)) { $sayi[$m.Matches[0].Groups[1].Value] = [int]$m.Matches[0].Groups[2].Value }
$yazi = "$($sayi['YENİ GELENLER']) yeni, $($sayi['LİSTEDEN ÇIKANLAR']) çıkan, $($sayi['DEĞİŞENLER']) değişen kampanya."
$yazi += if ($gonderme) { " Yalnız okundu, GitHub'a gönderilmedi." } elseif (Select-String -Path $gunluk -Pattern "^Gönderildi" -Encoding utf8 -Quiet) { " GitHub'a gönderildi." } else { " Liste aynı, göndermeye gerek olmadı." }
if ($sayi["BAKILACAK ŞARTLAR"]) { $yazi += " $($sayi['BAKILACAK ŞARTLAR']) yeni şarta bakılmalı." }
Show-Bildirim "SubCash: kampanyalar okundu" $yazi
