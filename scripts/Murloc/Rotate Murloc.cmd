@echo off
powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File "%~dp0Control.ps1" Rotate
if errorlevel 1 pause
