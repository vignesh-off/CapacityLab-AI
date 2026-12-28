@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "VENV=%LOCALAPPDATA%\CapacityLab-local\venv312"
set "PY=%VENV%\Scripts\python.exe"
echo [1/4] Preparing Python 3.12 outside OneDrive
if exist "%PY%" goto packages
py -3.12 -m venv "%VENV%" || goto failed
:packages
"%PY%" -c "import sys; assert sys.version_info[:2] == (3,12) and sys.maxsize > 2**32" || goto failed
echo [2/4] Installing CPU PyTorch and project dependencies
"%PY%" -m pip install torch==2.8.0 --index-url https://download.pytorch.org/whl/cpu || goto failed
"%PY%" -m pip install -r requirements.txt || goto failed
"%PY%" -m pip check || goto failed
echo [3/4] Downloading pinned MiniLM model
"%PY%" download_model.py || goto modelerror
echo [4/4] Running checks
set "MODEL_TEST=1"
"%PY%" -m pytest -q || goto failed
echo Setup passed. Starting CapacityLab on http://127.0.0.1:8503
call start.cmd
exit /b
:modelerror
echo Model unavailable. Run start.cmd and use the dropdown controls or retry setup when connected.
pause
exit /b 1
:failed
echo Setup stopped. Check the first error above. See README.md for troubleshooting.
pause
exit /b 1
