"""Descarga del audio de YouTube y decodificación (sin necesitar ffmpeg instalado)."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass

import numpy as np

SR = 16000  # frecuencia de muestreo usada en todo el programa


@dataclass
class Audio:
    titulo: str
    ruta: str
    muestras: np.ndarray  # mono, float32, SR Hz
    sr: int = SR

    @property
    def duracion(self) -> float:
        return len(self.muestras) / self.sr


def es_link_youtube(texto: str) -> bool:
    return bool(re.search(r"(youtube\.com|youtu\.be|music\.youtube\.com)", texto or ""))


def descargar_youtube(url: str, carpeta: str) -> tuple[str, str]:
    """Descarga solo el audio (formato original, sin conversión). Devuelve (ruta, título)."""
    import yt_dlp

    os.makedirs(carpeta, exist_ok=True)
    opciones = {
        "format": "bestaudio[ext=m4a]/bestaudio/best",
        "outtmpl": os.path.join(carpeta, "%(id)s.%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
    }
    with yt_dlp.YoutubeDL(opciones) as ydl:
        info = ydl.extract_info(url, download=True)
        ruta = ydl.prepare_filename(info)
    return ruta, info.get("title") or "Canción"


def decodificar(ruta: str) -> np.ndarray:
    """Convierte cualquier archivo de audio/video a mono float32 a 16 kHz (PyAV, sin ffmpeg)."""
    import av

    trozos = []
    with av.open(ruta, mode="r") as contenedor:
        flujo = next(s for s in contenedor.streams if s.type == "audio")
        remuestreo = av.AudioResampler(format="s16", layout="mono", rate=SR)
        for paquete in contenedor.demux(flujo):
            try:
                cuadros = paquete.decode()
            except av.error.InvalidDataError:
                continue  # paquete dañado: se salta
            for cuadro in cuadros:
                for c in remuestreo.resample(cuadro):
                    trozos.append(c.to_ndarray().reshape(-1))
        for c in remuestreo.resample(None):  # vaciar el remuestreador
            trozos.append(c.to_ndarray().reshape(-1))
    if not trozos:
        raise ValueError("El archivo no tiene audio que se pueda leer.")
    return (np.concatenate(trozos).astype(np.float32) / 32768.0)


def obtener_audio(origen: str, carpeta: str, titulo: str | None = None) -> Audio:
    """`origen` puede ser un link de YouTube o la ruta de un archivo local."""
    if es_link_youtube(origen):
        ruta, titulo_yt = descargar_youtube(origen, carpeta)
        titulo = titulo or titulo_yt
    else:
        ruta = origen
        titulo = titulo or os.path.splitext(os.path.basename(origen))[0]
    return Audio(titulo=titulo, ruta=ruta, muestras=decodificar(ruta))
