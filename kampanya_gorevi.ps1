# Kampanya okuması, sahibinin bilgisayarından (Türkiye bağlantısı). Ayın 1, 2, 3'ü ve her pazartesi 13:00; bilgisayar kapalıysa açılınca başlar.
# Elle: masaüstü "SubCash Otomatik GitHub" → "Kampanyaları tara" (GitHub'ın okuyamadığı kurumlar) ya da "Bütün kampanyaları tara".
# YALNIZ bu iş için ayrılmış kopyada çalışır (otomatik_kur.ps1 hazırlar): başlarken GitHub'daki son hâle döner.
# Okuma, sınama ya da denetim başarısızsa hiçbir şey gönderilmez; yayındaki liste kalır.
param([switch]$Hepsi, [switch]$Otomatik)
$ErrorActionPreference = "Continue"
$env:PYTHONUTF8 = "1"; $env:GIT_TERMINAL_PROMPT = "0"; $env:GCM_INTERACTIVE = "never"
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$is = "C:\SubCashWork"; $depo = "$is\kampanya-gorevi"; $yerel = "$is\kampanya-toplayici"; $damga = "$is\otomatik\son-okuma.txt"
$masa = Join-Path ([Environment]::GetFolderPath("Desktop")) "SubCash Otomatik GitHub"
New-Item -ItemType Directory -Force $masa | Out-Null
$gunluk = Join-Path $masa "Kampanya son çalışma.txt"; $rapor = Join-Path $masa "Kampanya raporu.txt"
$bugun = Get-Date -Format "yyyy-MM-dd"
if ($Otomatik -and (Test-Path $damga) -and (Get-Content $damga -Raw).Trim() -eq $bugun) { exit 0 }   # bugün zaten okundu

$kilit = New-Object System.Threading.Mutex($false, "SubCashKampanyaGorevi")
if (-not $kilit.WaitOne(0)) { exit 0 }   # zaten çalışıyor
"Başladı: $(Get-Date -Format 'dd.MM.yyyy HH:mm') ($(if ($Hepsi) { 'bütün kurumlar' } else { 'GitHub''ın okuyamadığı kurumlar' }))" | Out-File $gunluk -Encoding utf8

function Write-Gunluk([string]$s) { $s | Out-File $gunluk -Append -Encoding utf8 }
function Show-Bildirim([string]$baslik, [string]$yazi) {
    try {
        [void][Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime]
        $x = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02)
        $t = $x.GetElementsByTagName("text")
        [void]$t.Item(0).AppendChild($x.CreateTextNode($baslik)); [void]$t.Item(1).AppendChild($x.CreateTextNode($yazi))
        $id = "{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe"
        [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($id).Show([Windows.UI.Notifications.ToastNotification]::new($x))
    } catch { Write-Gunluk "Bildirim gösterilemedi: $_" }
}
function Stop-Is([string]$neden) {
    Write-Gunluk "DURDU: $neden. GitHub'a bir şey gönderilmedi, liste değişmedi."
    Show-Bildirim "SubCash kampanyaları okunamadı" "$neden. Yayındaki liste değişmedi."
    exit 1
}
function Invoke-Adim([string]$ad, [scriptblock]$ne) {
    Write-Gunluk "--- $ad"
    & $ne 2>&1 | ForEach-Object { if ($_ -is [Management.Automation.ErrorRecord]) { $_.Exception.Message } else { "$_" } } | Where-Object { $_ -ne "System.Management.Automation.RemoteException" } | Out-File $gunluk -Append -Encoding utf8
    return $LASTEXITCODE
}

if (-not (Test-Path "$depo\.git")) { Stop-Is "Kurulum eksik (otomatik_kur.ps1 çalıştırılmalı)" }
Set-Location $depo
$py = "$is\fiyat-gorevi\.venv\Scripts\python.exe"   # fiyat okumasının hazır kütüphaneleri
if (-not (Test-Path $py)) { $py = "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" }
if (-not (Test-Path $py)) { $py = "python" }
if (-not $Otomatik) { Show-Bildirim "SubCash: tarama başladı" "Arka planda çalışıyor, bitince haber vereceğim." }

if ((Invoke-Adim "GitHub'daki son hâl" { git fetch --quiet origin main; if ($LASTEXITCODE -eq 0) { git checkout --quiet -B main origin/main; git reset --quiet --hard origin/main; git clean -fdq toplayici testler veri } }) -ne 0) { Stop-Is "GitHub'a bağlanılamadı" }
$gonderme = @()
git cat-file -e origin/main:toplayici/gonderim.py 2>$null
if ($LASTEXITCODE -ne 0) {
    # düzeltilmiş okuyucu daha GitHub'a gönderilmedi: bilgisayardaki düzeltilmiş hâliyle okunur, HİÇBİR ŞEY gönderilmez
    Copy-Item "$yerel\toplayici\*" "$depo\toplayici" -Recurse -Force; Copy-Item "$yerel\testler\*" "$depo\testler" -Recurse -Force; Copy-Item "$yerel\veri\servisler.json" "$depo\veri" -Force
    $gonderme = @("--gonderme")
}
elseif (Test-Path "$depo\kampanya_gorevi.ps1") { Copy-Item "$depo\kampanya_gorevi.ps1" "$is\otomatik" -Force }   # betiğin kendisi de güncellenir
if ((Invoke-Adim "Sınamalar" { & $py -W ignore -m unittest discover -s testler -t . }) -ne 0) { Stop-Is "Program sınamadan geçmedi" }
[string[]]$kurumlar = @(); if (-not $Hepsi) { $kurumlar += "bilgisayardan" }   # tek öğeli liste yazıya dönüşüp harf harf gidiyordu
if ((Invoke-Adim "Okuma" { & $py -m toplayici.calistir @kurumlar }) -ne 0) { Stop-Is "Okuma yarıda kaldı" }
$sonuc = Invoke-Adim "Denetim ve gönderme" { & $py -m toplayici.gonderim --mesaj "Kampanyalar güncellendi, bilgisayardan" --ozet $rapor @gonderme }
if ($sonuc -eq 2) { Stop-Is "Liste bir anda çok kısaldı, okuma bozulmuş olabilir" }
if ($sonuc -eq 3) { Stop-Is "Hiçbir kurum okunamadı" }
if ($sonuc -ne 0) { Stop-Is "GitHub'a gönderilemedi" }
$bugun | Out-File $damga -Encoding ascii
Write-Gunluk "Bitti: $(Get-Date -Format 'dd.MM.yyyy HH:mm')"
$sayi = @{}; foreach ($m in (Select-String -Path $rapor -Pattern '^(YENİ GELENLER|LİSTEDEN ÇIKANLAR|DEĞİŞENLER) \((\d+)\)' -Encoding utf8)) { $sayi[$m.Matches[0].Groups[1].Value] = [int]$m.Matches[0].Groups[2].Value }
$yazi = "$($sayi['YENİ GELENLER']) yeni, $($sayi['LİSTEDEN ÇIKANLAR']) çıkan, $($sayi['DEĞİŞENLER']) değişen kampanya."
if ($gonderme) { $yazi += " Yalnız okundu, GitHub'a gönderilmedi." }
if (-not $Otomatik) { Show-Bildirim "SubCash kampanyaları okundu" "$yazi Ayrıntı: masaüstü, SubCash Otomatik GitHub." }
