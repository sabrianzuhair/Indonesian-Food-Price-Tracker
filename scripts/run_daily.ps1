# Menjalankan proses harian dan mencatat hasilnya di logs\daily.log.
Set-Location (Split-Path $PSScriptRoot)
New-Item -ItemType Directory -Force logs | Out-Null
$env:PYTHONUTF8 = '1'
Add-Content logs\daily.log "=== $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')" -Encoding UTF8
cmd /c '.venv\Scripts\python.exe -m pangan daily >> logs\daily.log 2>&1'
exit $LASTEXITCODE
