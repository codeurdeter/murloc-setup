@echo off
cd /d "%~dp0"
if not exist "models\ggml-base-q5_1.bin" (echo Whisper Base non installe. & exit /b 1)
if not exist ".venv\Scripts\pythonw.exe" (echo Environnement Python absent. & exit /b 1)
start "Murloc Voice" ".venv\Scripts\pythonw.exe" "%~dp0app.py" --minimized
