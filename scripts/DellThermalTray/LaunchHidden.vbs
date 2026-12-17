' Starts ThermalTray.ps1 (same folder as this file) without a visible window
Set fso = CreateObject("Scripting.FileSystemObject")
script = fso.BuildPath(fso.GetParentFolderName(WScript.ScriptFullName), "ThermalTray.ps1")
CreateObject("WScript.Shell").Run "powershell.exe -STA -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File """ & script & """", 0, False