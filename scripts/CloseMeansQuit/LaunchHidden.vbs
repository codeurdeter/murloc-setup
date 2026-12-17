Set WshShell = CreateObject("WScript.Shell")
WshShell.Run "powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File ""C:\Users\basto\Tools\CloseMeansQuit\CloseMeansQuit.ps1""", 0, False
