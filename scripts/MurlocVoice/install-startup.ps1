$root=$PSScriptRoot
$startup=[Environment]::GetFolderPath('Startup')
$s=New-Object -ComObject WScript.Shell
$link=$s.CreateShortcut((Join-Path $startup 'Murloc Voice.lnk'))
$link.TargetPath=Join-Path $root 'start.cmd'
$link.WorkingDirectory=$root
$link.WindowStyle=7
$link.Save()
