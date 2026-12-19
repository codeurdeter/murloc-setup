# Fresh install only. Run in PowerShell 7 under the Windows account that will host MCP.
#Requires -Version 7.0
$ErrorActionPreference = 'Stop'
$root = Join-Path $HOME 'Tools\Murloc'
$ts = "$env:ProgramFiles\Tailscale\tailscale.exe"
if ((Test-Path $root) -or (Get-ScheduledTask -TaskName MurlocWindows -ErrorAction SilentlyContinue)) {
    throw 'Existing Murloc installation. Follow the update instructions instead.'
}
foreach ($name in 'pwsh.exe','uv.exe','ffmpeg.exe') {
    Get-Command $name -ErrorAction Stop | Out-Null
}
$status = & $ts status --json | ConvertFrom-Json
if ($status.BackendState -ne 'Running' -or !$status.Self.Online) { throw 'Sign in to Tailscale first.' }
if (Get-NetTCPConnection -State Listen -LocalPort 8787 -ErrorAction SilentlyContinue) {
    throw 'Port 8787 is already in use.'
}
$routes = & $ts serve status --json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or $routes.TCP.'443') { throw 'Review the existing Tailscale configuration on 443 first.' }
New-Item -ItemType Directory -Path $root | Out-Null
$who = [Security.Principal.WindowsIdentity]::GetCurrent().Name
icacls $root /inheritance:r /grant:r "$($who):(OI)(CI)F" '*S-1-5-18:(OI)(CI)F' | Out-Null
if ($LASTEXITCODE) { throw 'Could not restrict directory permissions.' }
foreach ($name in 'server.py','murloc_jobs.py','ai_router.py','install-ai-router.ps1','Control.ps1','register.ps1','Copy Murloc.cmd','Rotate Murloc.cmd','Start Murloc.cmd','Stop Murloc.cmd','check.py') {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot $name) -Destination $root
}
uv venv --python 3.15 "$root\.venv"
if ($LASTEXITCODE) { throw 'Python environment creation failed.' }
$python = "$root\.venv\Scripts\python.exe"
uv pip install --python $python -r "$PSScriptRoot\requirements.txt"
if ($LASTEXITCODE) { throw 'Dependency installation failed.' }
& $python -m py_compile "$root\server.py" "$root\murloc_jobs.py"
if ($LASTEXITCODE) { throw 'Script validation failed.' }
& "$root\register.ps1"
Disable-ScheduledTask -TaskName MurlocWindows | Out-Null
& "$root\Control.ps1" Rotate
Write-Host "Installed locally in $root. Remote access stays off until you run Start Murloc.cmd."
