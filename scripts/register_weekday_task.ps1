# Bonus B1: Register Windows Scheduled Task to fetch live mfapi.in NAV every weekday at 8:00 PM
# Equivalent Linux/macOS cron expression:
#   0 20 * * 1-5 /path/to/python /path/to/scripts/live_nav_fetch.py --weekday-only

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$ScriptPath = Join-Path $ProjectRoot "scripts\live_nav_fetch.py"
$PythonExe = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $PythonExe) {
    $PythonExe = "C:\Users\NIC Infotech\AppData\Local\Python\pythoncore-3.15-64\python.exe"
}

$Action = New-ScheduledTaskAction -Execute $PythonExe -Argument "`"$ScriptPath`" --weekday-only" -WorkingDirectory $ProjectRoot
$Trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At 8:00PM
Register-ScheduledTask -TaskName "Bluestock_MF_Live_NAV_Weekday_8PM" -Action $Action -Trigger $Trigger -Description "Fetch daily mutual fund NAVs from mfapi.in every weekday at 8 PM" -Force
