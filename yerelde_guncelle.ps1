# GitHub sunucularını engelleyen kurumları (şu an Papara, Pep, Axess) bu bilgisayardan okuyup GitHub'a gönderir.
# Kullanım:  .\yerelde_guncelle.ps1            (Papara, Pep, Axess)
#            .\yerelde_guncelle.ps1 tami tkpay (başka kurumlar)
param([string[]]$Kurumlar = @("papara", "pep", "axess", "türkiyefinans", "ziraatkatılım", "opet"))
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
