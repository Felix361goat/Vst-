@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo === BeatFactory Einrichtung ===
where python >nul 2>nul
if errorlevel 1 (
  echo Python fehlt. Installiere es jetzt...
  winget install -e --id Python.Python.3.12
  echo Bitte dieses Fenster schliessen und setup.bat NOCHMAL starten.
  pause & exit /b
)
where ffmpeg >nul 2>nul
if errorlevel 1 (
  echo ffmpeg fehlt. Installiere es jetzt...
  winget install -e --id Gyan.FFmpeg
  echo Bitte dieses Fenster schliessen und setup.bat NOCHMAL starten.
  pause & exit /b
)
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
for %%d in (00_inbox drums covers\pool tags secrets state 01_beats) do if not exist "%%d" mkdir "%%d"
echo.
echo Fertig! Lies jetzt ANLEITUNG.md
pause
