"""Uso:
    python -m guitarra                    -> abre la aplicación en el navegador
    python -m guitarra LINK [opciones]    -> genera el PDF directamente (línea de comandos)
"""

from __future__ import annotations

import argparse
import os
import sys


def main(argv=None):
    p = argparse.ArgumentParser(prog="guitarra",
                                description="Letra y acordes de guitarra desde YouTube, en PDF.")
    p.add_argument("origen", nargs="?", help="Link de YouTube o archivo de audio")
    p.add_argument("-o", "--salida", default=".", help="Carpeta donde guardar el PDF")
    p.add_argument("-m", "--modelo", default="small",
                   choices=["tiny", "base", "small", "medium", "large-v3"],
                   help="Modelo de voz (más grande = mejor letra pero más lento)")
    p.add_argument("-i", "--idioma", default=None, help="es, en, pt… (por defecto: detectar)")
    p.add_argument("-t", "--transponer", type=int, default=0, help="Semitonos (+/-)")
    p.add_argument("--sin-cejilla", action="store_true", help="No sugerir cejilla")
    p.add_argument("--latino", action="store_true", help="Usar Do Re Mi en vez de C D E")
    p.add_argument("--sin-letra", action="store_true", help="Solo acordes (más rápido)")
    p.add_argument("--sin-internet", action="store_true",
                   help="No buscar la letra en internet (solo la que se escucha en el audio)")
    p.add_argument("--sin-septimas", action="store_true",
                   help="Solo acordes mayores y menores (sin 7, maj7, m7)")
    p.add_argument("--puerto", type=int, default=int(os.environ.get("PORT", 8765)))
    p.add_argument("--no-abrir", action="store_true", help="No abrir el navegador")
    a = p.parse_args(argv)

    if not a.origen:
        from .web import iniciar

        iniciar(a.puerto, abrir=not a.no_abrir)
        return

    from .proceso import Opciones, procesar

    op = Opciones(a.modelo, a.idioma, a.transponer, not a.sin_cejilla, a.latino, a.sin_letra,
                  not a.sin_septimas, not a.sin_internet)
    os.makedirs(a.salida, exist_ok=True)
    cancion, pdf = procesar(a.origen, a.salida, op,
                            progreso=lambda paso, f: print(f"[{f*100:5.1f}%] {paso}", flush=True))
    print("\n" + cancion.como_texto())
    print(f"PDF guardado en: {os.path.abspath(pdf)}")


if __name__ == "__main__":
    sys.exit(main())
