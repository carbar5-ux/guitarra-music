@echo off
chcp 65001 >nul
title Guitarra Music
cd /d "%~dp0"
set "PYTHONPATH=%~dp0app"
set "PYTHONUTF8=1"
echo.
echo  Abriendo Guitarra Music...
echo  (buscando actualizaciones del descargador de YouTube)
"%~dp0python\python.exe" -m pip install -q --disable-pip-version-check --no-warn-script-location --upgrade "yt-dlp[default]" deno >nul 2>&1
"%~dp0python\python.exe" -m guitarra %*
pause
