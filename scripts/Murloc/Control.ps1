param([ValidateSet("Copy","Rotate","Stop","Start")]$Action="Copy")
$ErrorActionPreference="Stop"
$ts="C:\Program Files\Tailscale\tailscale.exe"
$file=Join-Path $PSScriptRoot connector.txt
$task="MurlocWindows"
if($Action -eq "Copy"){
    Add-Type -AssemblyName System.Windows.Forms
    $data=New-Object Windows.Forms.DataObject
    $data.SetText([IO.File]::ReadAllText($file).Trim())
    foreach($key in 'CanIncludeInClipboardHistory','CanUploadToCloudClipboard'){
        $data.SetData($key,[IO.MemoryStream]::new([byte[]](0,0,0,0)))
    }
    [Windows.Forms.Clipboard]::SetDataObject($data,$true,5,150)
    Write-Host "Private URL copied. Paste only into your personal MCP connector settings."
    exit
}
if($Action -eq 'Stop'){
    Disable-ScheduledTask $task | Out-Null
    Stop-ScheduledTask $task
    & $ts funnel --https=443 off *> $null
    if($LASTEXITCODE){throw 'Check Tailscale Funnel status.'}
    Write-Host "Murloc Windows stopped and disabled."
    exit
}
if($Action -eq 'Rotate'){
    $bytes=New-Object byte[] 32
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    $token=[BitConverter]::ToString($bytes).Replace('-','').ToLowerInvariant()
    $dns=(& $ts status --json|ConvertFrom-Json).Self.DNSName.TrimEnd('.')
    if(!$dns.EndsWith('.ts.net')){throw 'Check Tailscale login.'}
    $restart=(Get-ScheduledTask $task).State -eq 'Running'
    if($restart){Stop-ScheduledTask $task;Start-Sleep 2}
    [IO.File]::WriteAllText($file,"https://$dns/$token/mcp")
    if($restart){Start-ScheduledTask $task}
    Write-Host 'URL replaced. Copy the new URL and update both connectors.'
    exit
}
Enable-ScheduledTask $task | Out-Null
Start-ScheduledTask $task
& $ts funnel --bg --https=443 8787 *> $null
if($LASTEXITCODE){throw 'Check Tailscale Funnel.'}
Write-Host "Murloc Windows starting."
