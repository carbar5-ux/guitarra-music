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
    artista: str | None = None  # si YouTube lo informa (videos de música)
    cancion: str | None = None

    @property
    def duracion(self) -> float:
        return len(self.muestras) / self.sr


def es_link_youtube(texto: str) -> bool:
    return bool(re.search(r"(youtube\.com|youtu\.be|music\.youtube\.com)", texto or ""))


def _js_runtimes() -> dict:
    """YouTube exige resolver desafíos en JavaScript: se usa el Deno instalado con pip."""
    try:
        import deno

        return {"deno": {"path": deno.find_deno_bin()}}
    except Exception:  # noqa: BLE001 - sin Deno de pip, yt-dlp busca uno en el sistema
        return {"deno": {}}


# Si YouTube bloquea una forma de descarga (HTTP 403), se prueban otras.
_INTENTOS = [
    {},
    {"extractor_args": {"youtube": {"player_client": ["tv"]}}},
    {"extractor_args": {"youtube": {"player_client": ["web_safari"]}}},
    {"extractor_args": {"youtube": {"player_client": ["android_vr"]}}},
    {"format": "18/best", "extractor_args": {"youtube": {"player_client": ["web_embedded"]}}},
]


def descargar_youtube(url: str, carpeta: str) -> tuple[str, dict]:
    """Descarga solo el audio (formato original, sin conversión). Devuelve (ruta, info)."""
    import yt_dlp

    os.makedirs(carpeta, exist_ok=True)
    base = {
        "format": "bestaudio[ext=m4a]/bestaudio/best",
        "outtmpl": os.path.join(carpeta, "%(id)s.%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "no_color": True,
        "js_runtimes": _js_runtimes(),
        "remote_components": ["ejs:github"],
        "retries": 3,
        "fragment_retries": 3,
    }
    primer_error = None
    for extra in _INTENTOS:
        try:
            with yt_dlp.YoutubeDL({**base, **extra}) as ydl:
                info = ydl.extract_info(url, download=True)
                ruta = ydl.prepare_filename(info)
            if os.path.exists(ruta):
                return ruta, info
        except yt_dlp.utils.DownloadError as e:
            primer_error = primer_error or e
            texto = str(e)
            if "Unsupported URL" in texto or "Video unavailable" in texto or "Private video" in texto:
                break  # no tiene sentido reintentar
    raise primer_error or RuntimeError("No se pudo descargar el audio de YouTube.")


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
    artista = cancion = None
    if es_link_youtube(origen):
        ruta, info = descargar_youtube(origen, carpeta)
        titulo = titulo or info.get("title") or "Canción"
        artista = info.get("artist") or info.get("creator")
        cancion = info.get("track")
    else:
        ruta = origen
        titulo = titulo or os.path.splitext(os.path.basename(origen))[0]
    return Audio(titulo=titulo, ruta=ruta, muestras=decodificar(ruta), artista=artista,
                 cancion=cancion)
