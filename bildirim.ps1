# Okuma görevlerinin ortak parçası: Windows bildirimi, saatin yanındaki simge (simge.ps1) ve "Durdur".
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
$durBayragi = Join-Path $env:TEMP "subcash-dur-$PID.txt"   # simgedeki "Durdur" bunu yazar
Remove-Item $durBayragi -ErrorAction SilentlyContinue
function Test-Durduruldu { Test-Path $durBayragi }
function Start-Simge([string]$ne, [string]$birim, [int]$toplam, [string]$gunluk) {
    $yol = Join-Path $PSScriptRoot "simge.ps1"
    try {
        Start-Process powershell.exe -WindowStyle Hidden -ArgumentList "-NoProfile -STA -ExecutionPolicy Bypass -File `"$yol`" -Is $PID -Ne `"$ne`" -Birim `"$birim`" -Toplam $toplam -Gunluk `"$gunluk`" -Bayrak `"$durBayragi`""
    } catch { Write-Gunluk "Simge açılamadı: $_" }
}
