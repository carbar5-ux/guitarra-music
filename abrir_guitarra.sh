#!/usr/bin/env bash
# Guitarra Miusic - Mac y Linux. Doble clic (Mac: "Abrir_Guitarra_Mac.command") o: ./abrir_guitarra.sh
set -e
cd "$(dirname "$0")"

PY=""
for v in python3.12 python3.13 python3.11 python3.10 python3; do
  if command -v "$v" >/dev/null 2>&1 && "$v" -c 'import sys; assert (3,10)<=sys.version_info[:2]<=(3,13)' 2>/dev/null; then
    PY="$v"; break
  fi
done
if [ -z "$PY" ]; then
  echo "Necesitas Python 3.10 a 3.13."
  echo "  Mac:   descarga Python 3.12 desde https://www.python.org/downloads/"
  echo "  Linux: sudo apt install python3 python3-venv   (o el gestor de tu distribución)"
  exit 1
fi

VERSION=v2
if [ ! -x .venv/bin/python ]; then
  echo "Primera vez: instalando Guitarra Miusic. Esto tarda unos minutos..."
  rm -rf .venv
  "$PY" -m venv .venv
fi
if [ "$(cat .venv/instalado.txt 2>/dev/null)" != "$VERSION" ]; then
  .venv/bin/python -m pip install --upgrade pip
  .venv/bin/python -m pip install -r requirements.txt
  echo "$VERSION" > .venv/instalado.txt
fi

# YouTube cambia seguido: actualizar el descargador en cada inicio (si hay internet).
echo "Buscando actualizaciones del descargador de YouTube..."
.venv/bin/python -m pip install -q --upgrade "yt-dlp[default]" deno || true

exec .venv/bin/python -m guitarra "$@"
