Set WshShell = CreateObject("WScript.Shell")
scriptPath = WshShell.ExpandEnvironmentStrings("%USERPROFILE%") & "\Tools\DellThermalTray\ThermalTray.ps1"
WshShell.Run "powershell.exe -STA -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File """ & scriptPath & """", 0, False
