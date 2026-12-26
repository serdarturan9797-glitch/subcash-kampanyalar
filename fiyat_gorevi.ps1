# Aylık servis fiyatı okuması, sahibinin bilgisayarından (Türkiye bağlantısı). Görev Zamanlayıcı her ayın 1'i 15:00'te çalıştırır;
# bilgisayar kapalıysa açılınca başlar. Elle: masaüstü "SubCash Otomatik GitHub" → "Fiyatları tara".
# YALNIZ bu iş için ayrılmış kopyada çalışır (fiyat_gorevi_kur.ps1 hazırlar): başlarken GitHub'daki son hâle döner.
# Okuma, sınama ya da denetim başarısızsa hiçbir şey gönderilmez; yayındaki fiyatlar kalır.
$ErrorActionPreference = "Continue"
$env:PYTHONUTF8 = "1"; $env:TARAYICI_PENCERE = "1"; $env:GIT_TERMINAL_PROMPT = "0"; $env:GCM_INTERACTIVE = "never"
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Set-Location $PSScriptRoot
$masa = Join-Path ([Environment]::GetFolderPath("Desktop")) "SubCash Otomatik GitHub"
New-Item -ItemType Directory -Force $masa | Out-Null
$gunluk = Join-Path $masa "Fiyat son çalışma.txt"
"Başladı: $(Get-Date -Format 'dd.MM.yyyy HH:mm')" | Out-File $gunluk -Encoding utf8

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
    Write-Gunluk "DURDU: $neden. GitHub'a bir şey gönderilmedi, fiyatlar değişmedi."
    Show-Bildirim "SubCash fiyatları okunamadı" "$neden. Yayındaki fiyatlar değişmedi."
    exit 1
}
function Invoke-Adim([string]$ad, [scriptblock]$is) {
    Write-Gunluk "--- $ad"
    & $is 2>&1 | ForEach-Object { "$_" } | Out-File $gunluk -Append -Encoding utf8
    return $LASTEXITCODE
}

$kilit = New-Object System.Threading.Mutex($false, "SubCashFiyatGorevi")
if (-not $kilit.WaitOne(0)) { exit 0 }   # zaten çalışıyor
$ana = "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe"
if (-not (Test-Path $ana)) { $ana = "python" }
$py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"   # görevin kendi kütüphaneleri; bilgisayardaki başka kurulumlara bağlı değil

if ((Invoke-Adim "GitHub'daki son hâl" { git fetch --quiet origin main; if ($LASTEXITCODE -eq 0) { git checkout --quiet -B main origin/main; git reset --quiet --hard origin/main } }) -ne 0) { Stop-Is "GitHub'a bağlanılamadı" }
if ((Invoke-Adim "Kütüphaneler" { if (-not (Test-Path $py)) { & $ana -m venv .venv }; & $py -m pip install --quiet --disable-pip-version-check -r requirements.txt }) -ne 0) { Stop-Is "Kütüphaneler kurulamadı" }
if ((Invoke-Adim "Sınamalar" { & $py -m unittest discover -s testler -t . }) -ne 0) { Stop-Is "Program sınamadan geçmedi" }
if ((Invoke-Adim "Okuma" { & $py -m toplayici.fiyatlar }) -ne 0) { Stop-Is "Okuma yarıda kaldı" }
if ((Invoke-Adim "Denetim" { & $py -m toplayici.fiyat_yayin --yaz }) -ne 0) { Stop-Is "Okunan fiyatlar denetimden geçmedi" }

Copy-Item veri/fiyat/rapor.md (Join-Path $masa "Fiyat raporu.txt") -Force
Copy-Item veri/fiyat/bekleyen.md (Join-Path $masa "Onay bekleyen fiyatlar.txt") -Force
git add veri/
git diff --cached --quiet
if ($LASTEXITCODE -ne 0) {
    if ((Invoke-Adim "Gönderme" { git -c user.name="SubCash fiyat okuma" -c user.email="serdarturan9797-glitch@users.noreply.github.com" commit --quiet -m "Servis fiyatları okundu, bilgisayardan ($(Get-Date -Format yyyy-MM-dd))"; git -c user.name="SubCash fiyat okuma" -c user.email="serdarturan9797-glitch@users.noreply.github.com" pull --rebase --quiet origin main; if ($LASTEXITCODE -eq 0) { git push --quiet origin main } }) -ne 0) { Stop-Is "GitHub'a gönderilemedi" }
}
$soru = @(Select-String -Path veri/fiyat/bekleyen.md -Pattern '^\| (?!Servis|No |-)' -Encoding utf8).Count
Write-Gunluk "Bitti: $(Get-Date -Format 'dd.MM.yyyy HH:mm'). Sorulacak fiyat: $soru"
if ($soru -gt 0) { Show-Bildirim "SubCash: $soru fiyat onayını bekliyor" "Masaüstü → SubCash Otomatik GitHub → Onay bekleyen fiyatlar" }
else { Show-Bildirim "SubCash fiyatları güncellendi" "Sorulacak bir şey yok." }
