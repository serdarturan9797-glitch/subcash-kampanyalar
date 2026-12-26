# Masaüstünde "SubCash Otomatik GitHub" klasörünü ve kampanya okumasını (ayın 1, 2, 3'ü ve her pazartesi) kurar. Yeniden çalıştırmak zararsızdır.
# Kaldırmak: Unregister-ScheduledTask -TaskName "SubCash kampanya okuma"   (fiyat görevini fiyat_gorevi_kur.ps1 kurar)
param([string]$Saat = "13:00")
$ErrorActionPreference = "Stop"
$is = "C:\SubCashWork"; $depo = "$is\kampanya-gorevi"; $oto = "$is\otomatik"
$masaustu = [Environment]::GetFolderPath("Desktop"); $masa = Join-Path $masaustu "SubCash Otomatik GitHub"; $eski = Join-Path $masaustu "SubCash Fiyatlar"
New-Item -ItemType Directory -Force $masa, $oto | Out-Null
if (-not (Test-Path "$depo\.git")) { git clone --quiet "https://github.com/serdarturan9797-glitch/subcash-kampanyalar.git" $depo; if ($LASTEXITCODE -ne 0) { throw "Kopya alınamadı" } }
git -C $depo config user.name "SubCash kampanya okuma"; git -C $depo config user.email "serdarturan9797-glitch@users.noreply.github.com"
foreach ($d in "kampanya_gorevi.ps1", "bildirim.ps1", "simge.ps1") { Copy-Item (Join-Path $PSScriptRoot $d) $oto -Force }
$betik = "$oto\kampanya_gorevi.ps1"; $ortak = "--headless powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$betik`""

$xml = @"
<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Description>Ayın 1, 2, 3'ü ve her pazartesi, GitHub'ın okuyamadığı kurumların kampanyalarını bu bilgisayardan okur ve SubCash kampanya listesine gönderir.</Description></RegistrationInfo>
  <Triggers>
    <CalendarTrigger><StartBoundary>$(Get-Date -Format yyyy-MM-dd)T${Saat}:00</StartBoundary><Enabled>true</Enabled><ScheduleByMonth><DaysOfMonth><Day>1</Day><Day>2</Day><Day>3</Day></DaysOfMonth><Months><January/><February/><March/><April/><May/><June/><July/><August/><September/><October/><November/><December/></Months></ScheduleByMonth></CalendarTrigger>
    <CalendarTrigger><StartBoundary>$(Get-Date -Format yyyy-MM-dd)T${Saat}:00</StartBoundary><Enabled>true</Enabled><ScheduleByWeek><WeeksInterval>1</WeeksInterval><DaysOfWeek><Monday/></DaysOfWeek></ScheduleByWeek></CalendarTrigger>
  </Triggers>
  <Principals><Principal id="Author"><UserId>$env:USERDOMAIN\$env:USERNAME</UserId><LogonType>InteractiveToken</LogonType><RunLevel>LeastPrivilege</RunLevel></Principal></Principals>
  <Settings><MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy><DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries><StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable><RunOnlyIfNetworkAvailable>true</RunOnlyIfNetworkAvailable><ExecutionTimeLimit>PT4H</ExecutionTimeLimit><Priority>7</Priority></Settings>
  <Actions Context="Author"><Exec><Command>conhost.exe</Command><Arguments>$(($ortak + ' -Otomatik').Replace('"','&quot;'))</Arguments><WorkingDirectory>$oto</WorkingDirectory></Exec></Actions>
</Task>
"@
Register-ScheduledTask -TaskName "SubCash kampanya okuma" -Xml $xml -Force | Out-Null

function New-Kisayol([string]$ad, [string]$hedef, [string]$arg, [string]$aciklama, [string]$simge) {
    $gecici = "$env:TEMP\subcash-kisayol.lnk"   # COM Türkçe harfli yolu yazamayabiliyor
    $k = (New-Object -ComObject WScript.Shell).CreateShortcut($gecici)
    $k.TargetPath = $hedef; $k.Arguments = $arg; $k.Description = $aciklama; $k.WindowStyle = 7; if ($simge) { $k.IconLocation = $simge }; $k.Save()
    Move-Item $gecici (Join-Path $masa "$ad.lnk") -Force
}
$sys = "$env:SystemRoot\System32"
New-Kisayol "Kampanyaları tara" "$sys\conhost.exe" $ortak "GitHub'ın okuyamadığı kurumları şimdi okur" "$sys\shell32.dll,22"
New-Kisayol "Bütün kampanyaları tara" "$sys\conhost.exe" "$ortak -Hepsi" "Bütün kurumları şimdi okur, uzun sürer" "$sys\shell32.dll,13"
New-Kisayol "Fiyatları tara" "$sys\schtasks.exe" '/Run /TN "SubCash fiyat okuma"' "Servis fiyatlarını şimdi okur" "$sys\shell32.dll,238"
# fiyat okuması raporlarını daha eski klasöre yazıyorsa oradaki dosyalara kısayol
foreach ($c in @(@("Fiyat raporu", "son-rapor.txt"), @("Onay bekleyen fiyatlar", "onay-bekleyen.txt"))) {
    if (Test-Path (Join-Path $masa "$($c[0]).txt")) { Remove-Item (Join-Path $masa "$($c[0]).lnk") -ErrorAction SilentlyContinue }
    elseif (Test-Path (Join-Path $eski $c[1])) { New-Kisayol $c[0] (Join-Path $eski $c[1]) "" "Son fiyat okumasının dosyası" "" }
}
$oku = @"
SubCash Otomatik GitHub

KENDİLİĞİNDEN ÇALIŞANLAR
Kampanyalar   ayın 1, 2, 3'ü ve her pazartesi $Saat, bu bilgisayardan: GitHub'ın okuyamadığı kurumlar (Papara, Paraf, Pep, Hadi...)
Kampanyalar   her pazartesi 06:00 ve her ayın 1'i 20:00, GitHub'dan: bütün kurumlar (bilgisayar kapalı olabilir, birkaç saat geç başlayabilir)
Fiyatlar      her ayın 1'i 15:00, bu bilgisayardan
Bilgisayar o saatte kapalıysa açılınca başlar. O gün hiç açılmasa da sorun olmaz, son sağlam liste durur.

OKUMA SÜRERKEN
Başlarken ve bitince bildirim çıkar. Okuma boyunca saatin yanında mavi bir S durur: üstüne gelince nerede olduğunu yazar,
sağ tıklayınca Günlüğü aç ve Durdur çıkar. Durdurursan hiçbir şey gönderilmez.

ELLE TARAMA (çift tıkla, arka planda çalışır)
Kampanyaları tara          GitHub'ın okuyamadığı kurumlar
Bütün kampanyaları tara    hepsi, uzun sürer
Fiyatları tara             bütün servis fiyatları

DOSYALAR
Kampanya raporu            ne geldi, ne çıktı, ne değişti, hangi kurum okunamadı
Kampanya son çalışma       son çalışmanın günlüğü
Fiyat raporu               okunan fiyatların tam listesi
Onay bekleyen fiyatlar     senin kararını bekleyen fiyatlar

Liste bir anda çok kısalırsa ya da okuma bozulursa hiçbir şey gönderilmez.
"@
for ($n = 1; ; $n++) {   # OneDrive dosyayı eşitlerken bir an kilitliyor
    try { $oku | Out-File (Join-Path $masa "OKU.txt") -Encoding utf8; break } catch { if ($n -ge 10) { throw }; Start-Sleep 3 }
}
Write-Host "Kuruldu."
