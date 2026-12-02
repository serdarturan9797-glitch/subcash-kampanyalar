# GitHub sunucularını engelleyen kurumları (şu an Papara) bu bilgisayardan okuyup GitHub'a gönderir.
# Kullanım:  .\yerelde_guncelle.ps1            (Papara)
#            .\yerelde_guncelle.ps1 papara tami (birden çok kurum)
param([string[]]$Kurumlar = @("papara"))
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$py = "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe"
if (-not (Test-Path $py)) { $py = "python" }

git pull --rebase --quiet
& $py -m toplayici.calistir @Kurumlar
if ($LASTEXITCODE -ne 0) { throw "Toplayıcı hata verdi" }

git add veri/
git diff --cached --quiet
if ($LASTEXITCODE -eq 0) { Write-Host "Değişiklik yok"; exit 0 }
git commit --quiet -m "Kampanyalar güncellendi, bilgisayardan: $($Kurumlar -join ', ') ($(Get-Date -Format yyyy-MM-dd))"
git push --quiet
Write-Host "Gönderildi."
