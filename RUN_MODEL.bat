@echo off
cd /d "%~dp0"
python -u run_all.py --reproduce
if errorlevel 1 exit /b 1
pause
