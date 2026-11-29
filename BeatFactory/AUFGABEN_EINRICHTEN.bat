@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Richtet die automatischen Aufgaben in der Windows-Aufgabenplanung ein (nur fuer deinen Benutzer).
set PY=python
where py >nul 2>nul && set PY=py -3
for /f "delims=" %%i in ('%PY% -c "import sys;print(sys.executable)"') do set PYEXE=%%i
schtasks /Create /F /SC DAILY /ST 08:15 /TN "BeatFactory\Sync taeglich" /TR "\"%PYEXE%\" \"%~dp0tools\daily.py\""
schtasks /Create /F /SC WEEKLY /D WED /ST 18:10 /TN "BeatFactory\Trend-Scout Mittwoch" /TR "\"%PYEXE%\" \"%~dp0tools\daily.py\" mittwoch"
schtasks /Create /F /SC WEEKLY /D SUN /ST 10:10 /TN "BeatFactory\Briefs Sonntag" /TR "\"%PYEXE%\" \"%~dp0tools\daily.py\" sonntag"
echo.
echo Fertig. Aufgaben ansehen/aendern: Windows-Suche "Aufgabenplanung" -^> Ordner BeatFactory.
echo Wichtig: Die Aufgaben laufen, wenn der PC an ist. Verpasste Laeufe holt Windows nicht automatisch nach.
pause
