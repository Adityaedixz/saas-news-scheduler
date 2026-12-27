$ErrorActionPreference = 'Stop'
$projectPath = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$pythonPath = Join-Path $projectPath '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $pythonPath)) { throw 'Python environment not found.' }
$nextRun = (Get-Date).Date.AddHours((([math]::Floor((Get-Date).Hour / 2) + 1) * 2))
$action = New-ScheduledTaskAction -Execute $pythonPath -Argument '-m scripts.scheduled_run' -WorkingDirectory $projectPath
$trigger = New-ScheduledTaskTrigger -Once -At $nextRun -RepetitionInterval (New-TimeSpan -Hours 2)
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 1)
$userName = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal = New-ScheduledTaskPrincipal -UserId $userName -LogonType Interactive
Register-ScheduledTask -TaskName 'SaaS News Scheduler' -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Description 'Collect and prepare SaaS news every two hours.' -Force | Out-Null
Get-ScheduledTask -TaskName 'SaaS News Scheduler' | Select-Object TaskName,State
Get-ScheduledTaskInfo -TaskName 'SaaS News Scheduler' | Select-Object NextRunTime
