@echo off
chcp 65001 >nul
title Guitarra Miusic
cd /d "%~dp0"

rem ---- Buscar Python (3.10 a 3.13) ----
set "PY="
for %%V in (3.12 3.13 3.11 3.10) do (
  if not defined PY ( py -%%V -c "import sys" >nul 2>&1 && set "PY=py -%%V" )
)
if not defined PY ( python -c "import sys; assert (3,10)<=sys.version_info[:2]<=(3,13)" >nul 2>&1 && set "PY=python" )

if not defined PY (
  echo No se encontro Python. Intentando instalarlo automaticamente...
  winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
  if errorlevel 1 (
    echo.
    echo  No se pudo instalar Python automaticamente.
    echo  Descargalo de https://www.python.org/downloads/  ^(version 3.12^)
    echo  y marca la casilla "Add Python to PATH". Luego vuelve a abrir este archivo.
    start https://www.python.org/downloads/
    pause
    exit /b 1
  )
  set "PY=py -3.12"
)

rem ---- Instalar (primera vez) o completar lo que falte tras una actualizacion ----
set "VERSION=v2"
set "MARCA="
if exist ".venv\instalado.txt" set /p MARCA=<".venv\instalado.txt"
if not exist ".venv\Scripts\python.exe" (
  echo.
  echo  Primera vez: instalando Guitarra Miusic. Esto tarda unos minutos...
  echo.
  %PY% -m venv .venv || goto :error
  set "MARCA="
)
if not "%MARCA%"=="%VERSION%" (
  ".venv\Scripts\python.exe" -m pip install --upgrade pip
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :error
  echo %VERSION%> ".venv\instalado.txt"
)

rem ---- YouTube cambia seguido: actualizar el descargador en cada inicio ----
echo Buscando actualizaciones del descargador de YouTube...
".venv\Scripts\python.exe" -m pip install -q --upgrade "yt-dlp[default]" deno

".venv\Scripts\python.exe" -m guitarra %*
pause
exit /b 0

:error
echo.
echo  Hubo un problema durante la instalacion. Revisa tu conexion a internet y vuelve a intentar.
rmdir /s /q .venv 2>nul
pause
exit /b 1
