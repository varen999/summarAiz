@echo off
cd /d %~dp0\frontend
if not exist node_modules (echo Dependencies missing. Run setup_windows.bat first.& pause & exit /b 1)
npm.cmd run dev
pause
