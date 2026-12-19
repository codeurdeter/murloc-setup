$root=$PSScriptRoot
$startup=[Environment]::GetFolderPath('Startup')
$s=New-Object -ComObject WScript.Shell
$link=$s.CreateShortcut((Join-Path $startup 'Murloc.lnk'))
$link.TargetPath=Join-Path $root 'start.cmd'
$link.WorkingDirectory=$root
$link.WindowStyle=7
$link.Save()

$old=Join-Path $startup 'Murloc Voice.lnk'
if(Test-Path -LiteralPath $old){
    $previous=$s.CreateShortcut($old)
    if($previous.TargetPath -eq (Join-Path $root 'start.cmd')){Remove-Item -LiteralPath $old -Force}
}
