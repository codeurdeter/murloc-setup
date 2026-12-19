@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (echo Environnement Python absent. & exit /b 1)
start "Murloc Voice" ".venv\Scripts\pythonw.exe" "%~dp0murloc_ai.py" --minimized
