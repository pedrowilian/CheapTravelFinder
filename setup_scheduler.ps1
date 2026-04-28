param(
    [string]$Time = "08:00",
    [string]$TaskName = "CheapTravelFinder-DailyScrape"
)

$scriptRoot = $PSScriptRoot
$batPath = Join-Path $scriptRoot "run_daily.bat"

if (-not (Test-Path $batPath)) {
    Write-Error "run_daily.bat not found at: $batPath"
    exit 1
}

Write-Host "Registering scheduled task '$TaskName' to run daily at $Time..."

$action = New-ScheduledTaskAction `
    -Execute $batPath `
    -WorkingDirectory $scriptRoot

$trigger = New-ScheduledTaskTrigger -Daily -At $Time

$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $action `
    -Trigger $trigger `
    -Settings $settings `
    -Description "Daily flight price scraping and email report — CheapTravelFinder v0.2.0" `
    -Force

Write-Host "Scheduled task '$TaskName' registered successfully."
Write-Host "  Trigger: Daily at $Time"
Write-Host "  Action:  $batPath"
Write-Host "  Working Directory: $scriptRoot"
