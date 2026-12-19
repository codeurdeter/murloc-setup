$ErrorActionPreference='Stop'
$log=Join-Path $PSScriptRoot 'configure-admin-lid.log'
function Note($s){Add-Content -LiteralPath $log -Value ((Get-Date -Format s)+' '+$s);Write-Host $s}
function Power([string[]]$a){& powercfg.exe @a;if($LASTEXITCODE -ne 0){throw "powercfg failed: $a ($LASTEXITCODE)"}}
try {
 if(-not ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)){throw 'Administrator rights required'}
 $old=Get-ScheduledTask -TaskName MurlocWindows -TaskPath '\'
 $user=$old.Principal.UserId
 $name='MurlocLidLock'
 if(Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue){throw 'Lid task already exists; refusing to overwrite'}
 $exe=Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
 $watch=Join-Path $PSScriptRoot 'lid-lock.ps1'
 $action=New-ScheduledTaskAction -Execute $exe -Argument ('-NoProfile -NonInteractive -WindowStyle Hidden -STA -File "'+$watch+'"') -WorkingDirectory $PSScriptRoot
 $trigger=New-ScheduledTaskTrigger -AtLogOn -User $user
 $principal=New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
 $settings=New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -MultipleInstances IgnoreNew
 Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Description 'Lock interactive Windows session when lid closes' | Out-Null
 Start-ScheduledTask -TaskName $name
 $watchLog=Join-Path $PSScriptRoot 'lid-lock.log'
 for($i=0;$i -lt 15;$i++){if((Test-Path $watchLog) -and (Select-String -LiteralPath $watchLog -SimpleMatch 'Lid notification registered' -Quiet)){break};Start-Sleep -Seconds 1}
 if(-not (Test-Path $watchLog) -or -not (Select-String -LiteralPath $watchLog -SimpleMatch 'Lid notification registered' -Quiet)){throw 'Lid watcher did not confirm registration; power settings unchanged'}
 Note 'Lid watcher registered'
 Power @('/setacvalueindex','SCHEME_CURRENT','SUB_BUTTONS','LIDACTION','0')
 Power @('/setdcvalueindex','SCHEME_CURRENT','SUB_BUTTONS','LIDACTION','2')
 Power @('/setacvalueindex','SCHEME_CURRENT','SUB_SLEEP','STANDBYIDLE','0')
 Power @('/setactive','SCHEME_CURRENT')
 Note 'AC lid no sleep; DC lid hibernate; AC idle no sleep'
 $p=New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Highest
 Set-ScheduledTask -TaskName MurlocWindows -TaskPath '\' -Principal $p | Out-Null
 Note ('Murloc RunLevel='+(Get-ScheduledTask -TaskName MurlocWindows -TaskPath '\').Principal.RunLevel)
 Note 'Configuration complete; Murloc restart pending'
} catch {Note ('ERROR: '+$_);exit 1}
