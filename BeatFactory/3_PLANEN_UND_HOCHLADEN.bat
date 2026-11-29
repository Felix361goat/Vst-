@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"
python tools\schedule.py
echo.
python tools\upload.py
echo.
set /p OK=Alles passt? Wirklich hochladen? (j/n): 
if /i "%OK%"=="j" python tools\upload.py --go
pause
