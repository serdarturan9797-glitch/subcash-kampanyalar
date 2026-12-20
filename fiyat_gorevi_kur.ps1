# Aylık fiyat görevini bu bilgisayara kurar (bir kez çalıştırılır; yeniden çalıştırmak zararsızdır).
# Kaldırmak: Unregister-ScheduledTask -TaskName "SubCash fiyat okuma"
param([string]$Yer = "C:\SubCashWork\fiyat-gorevi", [string]$Saat = "15:00")
$ErrorActionPreference = "Stop"
$depo = "https://github.com/serdarturan9797-glitch/subcash-kampanyalar.git"
if (-not (Test-Path "$Yer\.git")) { git clone --quiet $depo $Yer; if ($LASTEXITCODE -ne 0) { throw "Kopya alınamadı" } }
$betik = "$Yer\fiyat_gorevi.ps1"
$kullanici = "$env:USERDOMAIN\$env:USERNAME"
$arg = "--headless powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$betik`""
$xml = @"
<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Description>Her ayın 1'inde SubCash servis fiyatlarını okur ve GitHub'a gönderir.</Description></RegistrationInfo>
  <Triggers><CalendarTrigger><StartBoundary>2027-01-01T${Saat}:00</StartBoundary><Enabled>true</Enabled>
    <ScheduleByMonth><DaysOfMonth><Day>1</Day></DaysOfMonth><Months><January/><February/><March/><April/><May/><June/><July/><August/><September/><October/><November/><December/></Months></ScheduleByMonth>
  </CalendarTrigger></Triggers>
  <Principals><Principal id="Author"><UserId>$kullanici</UserId><LogonType>InteractiveToken</LogonType><RunLevel>LeastPrivilege</RunLevel></Principal></Principals>
  <Settings><MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy><DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries><StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable><RunOnlyIfNetworkAvailable>true</RunOnlyIfNetworkAvailable><ExecutionTimeLimit>PT4H</ExecutionTimeLimit>
    <RestartOnFailure><Interval>PT1H</Interval><Count>3</Count></RestartOnFailure></Settings>
  <Actions Context="Author"><Exec><Command>conhost.exe</Command><Arguments>$($arg.Replace('"','&quot;'))</Arguments><WorkingDirectory>$Yer</WorkingDirectory></Exec></Actions>
</Task>
"@
Register-ScheduledTask -TaskName "SubCash fiyat okuma" -Xml $xml -Force | Out-Null
$masa = Join-Path ([Environment]::GetFolderPath("Desktop")) "SubCash Fiyatlar"
New-Item -ItemType Directory -Force $masa | Out-Null
$k = (New-Object -ComObject WScript.Shell).CreateShortcut("$env:TEMP\subcash-simdi-oku.lnk")
$k.TargetPath = "$env:SystemRoot\System32\schtasks.exe"; $k.Arguments = '/Run /TN "SubCash fiyat okuma"'; $k.WindowStyle = 7; $k.Save()
Move-Item "$env:TEMP\subcash-simdi-oku.lnk" (Join-Path $masa "Şimdi oku.lnk") -Force   # COM Türkçe harfli yolu yazamayabiliyor
@"
SubCash Fiyatlar

Her ayın 1'inde saat $Saat'te servis fiyatları kendiliğinden okunur. Bilgisayar o an kapalıysa açılınca başlar.

Şimdi oku          okumayı hemen başlatır (arka planda çalışır, bitince bildirim çıkar)
son-rapor          okunan fiyatların tam listesi
onay-bekleyen      senin kararını bekleyen fiyatlar
son-calisma        son çalışmanın günlüğü
"@ | Out-File (Join-Path $masa "OKU.txt") -Encoding utf8
Write-Host "Kuruldu."
