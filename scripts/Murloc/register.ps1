$ErrorActionPreference='Stop'
$root=$PSScriptRoot
$me=[Security.Principal.WindowsIdentity]::GetCurrent().Name
$a=New-ScheduledTaskAction -Execute "$root\.venv\Scripts\pythonw.exe" -Argument ('"'+$root+'\server.py"') -WorkingDirectory $root
$t=New-ScheduledTaskTrigger -AtLogOn -User $me
$p=New-ScheduledTaskPrincipal -UserId $me -LogonType Interactive -RunLevel Limited
$s=New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -RestartCount 5 -RestartInterval (New-TimeSpan -Minutes 1) -MultipleInstances IgnoreNew -StartWhenAvailable
Register-ScheduledTask -TaskName MurlocWindows -Action $a -Trigger $t -Principal $p -Settings $s -Description 'Murloc Windows MCP for this interactive user via Tailscale Funnel' -Force | Out-Null
