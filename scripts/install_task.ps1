# Memasang jadwal PanganHarian: Senin-Jumat pukul 16.00. Aman dijalankan ulang.
# Melepas jadwal: Unregister-ScheduledTask PanganHarian
$script = Join-Path $PSScriptRoot 'run_daily.ps1'
$action = New-ScheduledTaskAction -Execute 'powershell.exe' `
    -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$script`""
$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday, Tuesday, Wednesday, Thursday, Friday -At '16:00'
# StartWhenAvailable: bila laptop mati pukul 16.00, tugas berjalan setelah laptop menyala.
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 30)
Register-ScheduledTask -TaskName 'PanganHarian' -Action $action -Trigger $trigger -Settings $settings `
    -Description 'Menarik harga pangan PIHPS ke MySQL' -Force | Select-Object TaskName, State
