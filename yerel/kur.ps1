# MAÜ Bilim tarayıcısı: bu bilgisayarda her gün çalışacak görevi kurar.
# Yönetici izni gerekmez; görev yalnızca bu kullanıcı için çalışır.
$ErrorActionPreference = "Stop"
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $dir
$log = Join-Path $dir "kurulum-kaydi.txt"
"Kurulum: $(Get-Date -Format s)" | Out-File $log -Encoding utf8
try {
  $py = "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe"
  if (-not (Test-Path $py)) { $py = (Get-Command python -ErrorAction SilentlyContinue).Source }
  if (-not $py) { throw "Python bulunamadı." }
  $pyw = Join-Path (Split-Path $py) "pythonw.exe"; if (-not (Test-Path $pyw)) { $pyw = $py }
  "Python: $py" | Out-File $log -Append -Encoding utf8
  $ErrorActionPreference = "Continue"
  & $py -m pip install --user --disable-pip-version-check --no-warn-script-location -q -r (Join-Path $dir "requirements.txt") 2>&1 | Out-File $log -Append -Encoding utf8
  $ErrorActionPreference = "Stop"
  & $py -c "import requests, bs4"
  if ($LASTEXITCODE -ne 0) { throw "Python paketleri kurulamadı." }
  $eylem = New-ScheduledTaskAction -Execute $pyw -Argument "`"$dir\tarayici.py`" --sayfa 2 --kayit son-calisma.txt" -WorkingDirectory $dir
  $zaman = New-ScheduledTaskTrigger -Daily -At "09:45"
  $ayar = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 30)
  Register-ScheduledTask -TaskName "MAU Bilim tarayici" -Description "artuklu.edu.tr etkinliklerini tarar (MAÜ Bilim)" -Action $eylem -Trigger $zaman -Settings $ayar -Force | Out-Null
  "Görev kuruldu: her gün 09.45 (bilgisayar kapalıysa açılınca)." | Out-File $log -Append -Encoding utf8
  & $py (Join-Path $dir "tarayici.py") --sayfa 3 --kayit son-calisma.txt
  "İlk tarama bitti, ayrıntı son-calisma.txt içinde." | Out-File $log -Append -Encoding utf8
  "TAMAM" | Out-File $log -Append -Encoding utf8
} catch {
  "HATA: $($_.Exception.Message)" | Out-File $log -Append -Encoding utf8
}
