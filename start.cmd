@echo off
setlocal
cd /d "%~dp0"
set "PY=%LOCALAPPDATA%\CapacityLab-local\venv312\Scripts\python.exe"
set "PYTHONUTF8=1"
if not exist "%PY%" (
 echo Please run setup.cmd first.
 pause
 exit /b 1
)
"%PY%" -m streamlit run app.py --server.address 127.0.0.1 --server.port 8503 --browser.gatherUsageStats false
if errorlevel 1 pause
