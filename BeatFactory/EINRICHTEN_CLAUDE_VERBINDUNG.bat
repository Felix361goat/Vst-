@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"
echo Verbindet Claude Desktop mit deinen Kanal-Daten (lokal, nur lesend)...
python tools\register_mcp.py
pause
