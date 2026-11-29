@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title BeatFactory + Dashboard installieren
echo.
echo  === BeatFactory + Beat Dashboard: Installation ===
echo  (dauert beim ersten Mal 3-6 Minuten, danach nie wieder)
echo.

rem ---- Python --------------------------------------------------------------
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (where python >nul 2>nul && set "PY=python")
if not defined PY (
  echo  Python fehlt - wird jetzt installiert ...
  winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
  echo.
  echo  Python ist installiert. Bitte dieses Fenster schliessen und INSTALLIEREN.bat NOCHMAL doppelklicken.
  pause & exit /b
)

rem ---- ffmpeg --------------------------------------------------------------
where ffmpeg >nul 2>nul
if errorlevel 1 (
  echo  ffmpeg fehlt - wird jetzt installiert ...
  winget install -e --id Gyan.FFmpeg --accept-package-agreements --accept-source-agreements
  echo  Hinweis: ffmpeg ist ab dem naechsten Fenster verfuegbar.
)

rem ---- BeatFactory-Pakete (fuer die .bat-Dateien und Claude) ----------------
echo  Installiere BeatFactory-Pakete ...
%PY% -m pip install --upgrade pip -q
%PY% -m pip install -r BeatFactory\requirements.txt -q || (echo  Paket-Installation fehlgeschlagen & pause & exit /b 1)
for %%d in (00_inbox drums\detroit drums\emotional covers\pool\detroit covers\pool\emotional tags secrets state 01_beats _papierkorb) do if not exist "BeatFactory\%%d" mkdir "BeatFactory\%%d"

rem ---- Desktop-Verknuepfungen ---------------------------------------------
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$d=[Environment]::GetFolderPath('Desktop'); $s=New-Object -ComObject WScript.Shell;" ^
  "$l=$s.CreateShortcut(\"$d\Beat Dashboard.lnk\"); $l.TargetPath='%~dp0beat-dashboard\start.bat'; $l.WorkingDirectory='%~dp0beat-dashboard'; $l.IconLocation='shell32.dll,137'; $l.Save();" ^
  "$l=$s.CreateShortcut(\"$d\BeatFactory Ordner.lnk\"); $l.TargetPath='%~dp0BeatFactory'; $l.Save()"
echo  Desktop: "Beat Dashboard" + "BeatFactory Ordner" angelegt.
echo.
echo  Naechster Schritt: BeatFactory\START_HIER.md lesen (Einmal einrichten, ca. 45 Min).
echo  Das Dashboard startet jetzt ...
echo.
call "%~dp0beat-dashboard\start.bat"
