@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"
echo Notfall-Modus: Texte kommen aus der Vorlage statt von Claude.
python tools\arrange.py
python tools\meta.py auto
python tools\render.py
python tools\schedule.py
python tools\upload.py
echo.
set /p OK=Wirklich hochladen? (j/n): 
if /i "%OK%"=="j" python tools\upload.py --go
pause
