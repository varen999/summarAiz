@echo off
cd /d %~dp0
echo [1/4] Creating Python environment...
py -3 -m venv .venv
if errorlevel 1 python -m venv .venv
echo [2/4] Installing backend dependencies...
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
echo [3/4] Installing frontend dependencies...
cd frontend
npm.cmd install
cd ..
echo [4/4] Setup complete.
echo Start run_backend.bat and run_frontend.bat in two terminals/windows.
pause
