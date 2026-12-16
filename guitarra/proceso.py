"""Orquesta todo: audio -> letra + acordes -> cancionero -> PDF."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass

from .acordes import detectar_acordes
from .cancionero import Cancion, armar_cancion
from .descarga import obtener_audio
from .letra import transcribir
from . import letras_web
from .pdf import generar_pdf


@dataclass
class Opciones:
    modelo: str = "small"        # tiny | base | small | medium (más grande = mejor letra, más lento)
    idioma: str | None = None    # "es", "en"... o None para detectar
    transponer: int = 0          # semitonos
    cejilla: bool = True         # sugerir cejilla para usar acordes fáciles
    latino: bool = False         # False = cifrado americano (C, D, E...)
    sin_letra: bool = False      # solo acordes (más rápido)
    septimas: bool = True        # detectar acordes de séptima (7, maj7, m7)
    letra_internet: bool = True  # buscar la letra exacta y sincronizada en LRCLIB


def nombre_archivo(titulo: str) -> str:
    limpio = re.sub(r"[^\w\- ]+", "", titulo, flags=re.UNICODE).strip().replace(" ", "_")
    return (limpio or "cancion")[:80]


def procesar(origen: str, carpeta: str, opciones: Opciones | None = None,
             progreso=None, titulo: str | None = None) -> tuple[Cancion, str]:
    """Devuelve (canción, ruta_del_pdf). `progreso(paso:str, fraccion:float)` es opcional."""
    op = opciones or Opciones()
    aviso = progreso or (lambda paso, f: None)

    aviso("Descargando audio…", 0.02)
    audio = obtener_audio(origen, carpeta, titulo)

    aviso("Escuchando los acordes…", 0.10)
    acordes, tempo = detectar_acordes(audio.muestras, audio.sr,
                                      progreso=lambda f: aviso("Escuchando los acordes…",
                                                               0.10 + 0.25 * f),
                                      septimas=op.septimas)
    versos, fuente, titulo_final = [], "", letras_web.limpiar_titulo(audio.titulo)
    if not op.sin_letra:
        aviso("Cargando el reconocedor de voz (la primera vez se descarga)…", 0.36)
        versos, _ = transcribir(audio.muestras, op.modelo, op.idioma,
                                progreso=lambda f: aviso("Escuchando la letra…", 0.38 + 0.5 * f))
        fuente = "reconocida del audio"
        if op.letra_internet:
            aviso("Buscando la letra exacta en internet…", 0.9)
            versos_web, titulo_web = _letra_de_internet(audio, versos)
            if versos_web:
                versos, fuente, titulo_final = versos_web, "LRCLIB (sincronizada)", titulo_web

    aviso("Armando el cancionero…", 0.95)
    cancion = armar_cancion(titulo_final, versos, acordes, tempo, op.transponer, op.cejilla,
                            op.latino)
    os.makedirs(carpeta, exist_ok=True)
    cancion.fuente_letra = fuente
    base = os.path.join(carpeta, nombre_archivo(titulo_final))
    with open(base + ".txt", "w", encoding="utf-8") as f:
        f.write(cancion.como_texto())
    ruta_pdf = generar_pdf(cancion, base + ".pdf")
    aviso("¡Listo!", 1.0)
    return cancion, ruta_pdf


def _letra_de_internet(audio, versos_voz):
    """Letra exacta de LRCLIB calzada con este audio. Devuelve (versos, título) o (None, None)."""
    res = letras_web.buscar(audio.titulo, audio.duracion, audio.artista, audio.cancion)
    if not res:
        return None, None
    lrc = letras_web.leer_lrc(res["syncedLyrics"])
    desfase = letras_web.calcular_desfase(lrc, versos_voz, audio.duracion,
                                          res.get("duration") or 0)
    if desfase is None:
        print("Se encontró la letra en internet, pero no se pudo calzar con este audio.")
        return None, None
    titulo = f"{res.get('artistName', '')} - {res.get('trackName', '')}".strip(" -")
    return letras_web.versos_desde_lrc(lrc, desfase, audio.duracion, versos_voz), titulo
