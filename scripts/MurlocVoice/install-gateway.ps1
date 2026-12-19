$ErrorActionPreference='Stop'
$root=$PSScriptRoot
$data=Join-Path $env:LOCALAPPDATA 'MurlocAI'
$bin=Join-Path $HOME '.local\bin'
New-Item -ItemType Directory -Force $data,$bin,(Join-Path $root 'downloads') | Out-Null
$cfg=@{}
foreach($name in 'claude','codex','agy'){
    $found=Get-Command ($name+'.exe') -All -ErrorAction SilentlyContinue | Where-Object {$_.Source -and -not $_.Source.StartsWith($bin,[StringComparison]::OrdinalIgnoreCase)} | Select-Object -First 1
    if(!$found){throw "CLI natif absent: $name"}
    $cfg[$name]=$found.Source
}
$cfg.gateway_root=$root
$cfg.python=Join-Path $root '.venv\Scripts\python.exe'
$cfg.claude_client=Join-Path $root 'claude_gateway.py'
$cfg | ConvertTo-Json | Set-Content (Join-Path $data 'native.json') -Encoding utf8
$compiled=Join-Path $root 'downloads\murloc-client.exe'
& "$env:windir\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:exe /optimize+ /r:System.Web.Extensions.dll /out:$compiled (Join-Path $root 'gateway_client.cs')
if($LASTEXITCODE -ne 0){throw 'Compilation clients échouée'}
foreach($name in 'claude','codex','agy'){
    foreach($suffix in '','-native'){
        $dest=Join-Path $bin ($name+$suffix+'.exe')
        if(Test-Path $dest){
            $backup=Join-Path $data ('backup-'+$name+$suffix+'.exe')
            if(!(Test-Path $backup)){Copy-Item $dest $backup}
        }
        Copy-Item $compiled $dest -Force
    }
}
$userPath=[Environment]::GetEnvironmentVariable('Path','User')
if(-not (($userPath -split ';') -contains $bin)){
    [Environment]::SetEnvironmentVariable('Path',"$bin;$userPath",'User')
}
Write-Output 'Clients Murloc installés dans le PATH utilisateur.'
