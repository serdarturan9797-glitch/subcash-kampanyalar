# Okuma sürerken saatin yanında duran simge. Okuma bitince (süreç kapanınca) kendiliğinden kaybolur.
param([int]$Is, [string]$Ne, [string]$Birim, [int]$Toplam, [string]$Gunluk, [string]$Bayrak)
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$okunan = if ($Birim -eq "servis") { "^.+ \{'hata'" } else { "^\S.*: \d+ adres, \d+ okundu" }

function New-Resim {   # mavi yuvarlak, içinde beyaz S
    $b = New-Object System.Drawing.Bitmap 32, 32; $g = [System.Drawing.Graphics]::FromImage($b); $g.SmoothingMode = "AntiAlias"; $g.TextRenderingHint = "AntiAliasGridFit"
    $g.FillEllipse((New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(37, 99, 235))), 0, 0, 31, 31)
    $f = New-Object System.Drawing.Font "Segoe UI", 21, ([System.Drawing.FontStyle]::Bold), ([System.Drawing.GraphicsUnit]::Pixel)
    $o = New-Object System.Drawing.StringFormat; $o.Alignment = "Center"; $o.LineAlignment = "Center"
    $g.DrawString("S", $f, [System.Drawing.Brushes]::White, (New-Object System.Drawing.RectangleF 0, 0, 32, 32), $o); $g.Dispose()
    [System.Drawing.Icon]::FromHandle($b.GetHicon())
}
function Get-Altlar([int]$ust, $hepsi) {   # bu simgenin kendisi dışında, okumanın açtığı bütün süreçler
    foreach ($p in $hepsi | Where-Object { $_.ParentProcessId -eq $ust -and $_.ProcessId -ne $PID -and $_.Name -ne "conhost.exe" }) { Get-Altlar $p.ProcessId $hepsi; $p.ProcessId }
}
function Stop-Okuma {
    $dur.Enabled = $false; $simge.Text = "SubCash: durduruluyor"
    "dur" | Out-File $Bayrak -Encoding ascii
    foreach ($id in Get-Altlar $Is (Get-CimInstance Win32_Process)) { Stop-Process -Id $id -Force -ErrorAction SilentlyContinue }
}

$simge = New-Object System.Windows.Forms.NotifyIcon; $simge.Icon = New-Resim; $simge.Text = "SubCash: $Ne okunuyor"
$menu = New-Object System.Windows.Forms.ContextMenuStrip
$ac = $menu.Items.Add("Günlüğü aç"); $dur = $menu.Items.Add("Durdur")
$ac.add_Click({ Start-Process notepad.exe "`"$Gunluk`"" })
$dur.add_Click({ Stop-Okuma })
$simge.ContextMenuStrip = $menu; $simge.Visible = $true

$saat = New-Object System.Windows.Forms.Timer; $saat.Interval = 3000
$saat.add_Tick({
    if (-not (Get-Process -Id $Is -ErrorAction SilentlyContinue)) { $saat.Stop(); $simge.Visible = $false; $simge.Dispose(); [System.Windows.Forms.Application]::Exit(); return }
    if (Test-Path $Bayrak) { return }
    $satir = @(Get-Content $Gunluk -Encoding UTF8 -ErrorAction SilentlyContinue)
    $n = @($satir -match $okunan | ForEach-Object { ($_ -split ": \d+ adres| \{'hata'")[0] } | Select-Object -Unique).Count
    $adim = @($satir -match "^--- ") | Select-Object -Last 1
    if ($adim -match "önderme|Denetim") { $dur.Enabled = $false; $simge.Text = "SubCash: $Ne denetleniyor ve gönderiliyor" }   # yarıda kesilmesin
    elseif ($Toplam -gt 0) { $simge.Text = "SubCash: $Ne okunuyor, $n / $Toplam $Birim bitti" }
})
$saat.Start()
[System.Windows.Forms.Application]::Run()
