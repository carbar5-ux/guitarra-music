@echo off
chcp 65001 >nul
title Guitarra Music - Activar tarjeta grafica NVIDIA
cd /d "%~dp0"
echo.
echo  Esto instala las librerias de NVIDIA (CUDA) para que la letra salga mucho mas rapido.
echo  Solo sirve si tu PC tiene una tarjeta grafica NVIDIA. Descarga cerca de 1,5 GB.
echo.
where nvidia-smi >nul 2>&1
if errorlevel 1 (
  echo  No se encontro una tarjeta NVIDIA con su controlador instalado.
  echo  Si tienes una, actualiza el controlador desde https://www.nvidia.com/drivers
  pause
  exit /b 1
)
nvidia-smi --query-gpu=name --format=csv,noheader
echo.
"%~dp0python\python.exe" -m pip install --disable-pip-version-check --no-warn-script-location --upgrade nvidia-cublas-cu12 "nvidia-cudnn-cu12>=9,<10"
if errorlevel 1 (
  echo.
  echo  No se pudo instalar. Revisa tu conexion a internet y vuelve a intentar.
  pause
  exit /b 1
)
echo.
echo  Listo. Abre Guitarra Music desde el icono: usara la tarjeta grafica.
echo  Si algo falla, el programa vuelve solo al procesador normal.
pause
