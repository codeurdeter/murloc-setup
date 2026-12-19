@echo off
powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File "%~dp0Control.ps1" Copy
if errorlevel 1 pause
