$ErrorActionPreference='Stop'
# Explicit opt-in; run as the interactive account. Existing jobs are not restarted.
$root=$PSScriptRoot
$me=[Security.Principal.WindowsIdentity]::GetCurrent().Name
$name='MurlocAIRouter'
$exe=Join-Path $root '.venv\Scripts\pythonw.exe'
if(!(Test-Path $exe) -or !(Test-Path "$root\ai_router.py")){throw 'Missing router files'}
$old=Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
if($old -and $old.State -eq 'Running'){throw 'Stop the router only after its missions finish'}
$a=New-ScheduledTaskAction -Execute $exe -Argument ('"'+$root+'\ai_router.py"') -WorkingDirectory $root
$t=New-ScheduledTaskTrigger -AtLogOn -User $me
$p=New-ScheduledTaskPrincipal -UserId $me -LogonType Interactive -RunLevel Limited
$s=New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -MultipleInstances IgnoreNew -StartWhenAvailable
Register-ScheduledTask -TaskName $name -Action $a -Trigger $t -Principal $p -Settings $s -Force -Description 'Limited user AI mission worker; no administrative token' | Out-Null
Start-ScheduledTask -TaskName $name
Get-ScheduledTask -TaskName $name | Select-Object State,@{n='RunLevel';e={$_.Principal.RunLevel}}
