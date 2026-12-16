"""Orquesta todo: audio -> letra + acordes -> cancionero -> PDF.

El análisis (lo lento) queda guardado en una memoria por canción, así que cambiar el tono,
la cejilla o el cifrado, o volver a pedir la misma canción, es instantáneo.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field

from . import letras_web
from .acordes import Acorde, detectar_acordes
from .cancionero import Cancion, armar_cancion
from .descarga import Audio, es_link_youtube, obtener_audio
from .letra import Palabra, Verso, transcribir
from .pdf import generar_pdf

MEMORIA = os.environ.get("GUITARRA_MEMORIA") or os.path.join(
    os.path.expanduser("~"), ".guitarra_music", "memoria")
VERSION_ANALISIS = 3  # subirlo cuando cambie la forma de analizar (invalida la memoria)
MODELO_RAPIDO = "base"  # para calzar la letra de internet basta un modelo liviano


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


@dataclass
class Analisis:
    """Resultado de escuchar la canción, independiente de tono, cejilla y cifrado."""
    titulo: str
    acordes: list[Acorde]
    tempo: float
    versos: list[Verso] = field(default_factory=list)
    fuente_letra: str = ""

    def a_json(self) -> str:
        return json.dumps({"v": VERSION_ANALISIS, **asdict(self)}, ensure_ascii=False)

    @classmethod
    def de_json(cls, texto: str) -> "Analisis | None":
        d = json.loads(texto)
        if d.pop("v", None) != VERSION_ANALISIS:
            return None
        return cls(titulo=d["titulo"], tempo=d["tempo"], fuente_letra=d["fuente_letra"],
                   acordes=[Acorde(**a) for a in d["acordes"]],
                   versos=[Verso(v["inicio"], v["fin"], [Palabra(**p) for p in v["palabras"]])
                           for v in d["versos"]])


def nombre_archivo(titulo: str) -> str:
    limpio = re.sub(r"[^\w\- ]+", "", titulo, flags=re.UNICODE).strip().replace(" ", "_")
    return (limpio or "cancion")[:80]


# ------------------------------------------------------------------ memoria

def _id_youtube(url: str) -> str | None:
    m = re.search(r"(?:v=|youtu\.be/|shorts/|embed/|live/)([\w-]{11})", url)
    return m.group(1) if m else None


def _clave(origen: str, op: Opciones) -> str | None:
    if es_link_youtube(origen):
        ident = _id_youtube(origen)
        if not ident:
            return None
    elif os.path.isfile(origen):
        h = hashlib.sha1()
        with open(origen, "rb") as f:
            for trozo in iter(lambda: f.read(1 << 20), b""):
                h.update(trozo)
        ident = h.hexdigest()
    else:
        return None
    ajustes = f"{op.modelo}|{op.idioma}|{op.sin_letra}|{op.septimas}|{op.letra_internet}"
    return hashlib.sha1(f"{ident}|{ajustes}".encode()).hexdigest()[:20]


def _leer_memoria(clave: str | None) -> Analisis | None:
    if not clave:
        return None
    try:
        with open(os.path.join(MEMORIA, clave + ".json"), encoding="utf-8") as f:
            return Analisis.de_json(f.read())
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _guardar_memoria(clave: str | None, analisis: Analisis):
    if not clave:
        return
    try:
        os.makedirs(MEMORIA, exist_ok=True)
        with open(os.path.join(MEMORIA, clave + ".json"), "w", encoding="utf-8") as f:
            f.write(analisis.a_json())
    except OSError:
        pass  # sin memoria no pasa nada: solo será más lento la próxima vez


# ------------------------------------------------------------------ análisis

def analizar(origen: str, carpeta: str, op: Opciones, aviso=None,
             titulo: str | None = None) -> Analisis:
    aviso = aviso or (lambda paso, f: None)
    clave = _clave(origen, op)
    guardado = _leer_memoria(clave)
    if guardado:
        aviso("Esta canción ya estaba analizada: usando la memoria…", 0.9)
        return guardado

    aviso("Descargando audio…", 0.02)
    audio = obtener_audio(origen, carpeta, titulo)

    # Los acordes se calculan en paralelo mientras se escucha la letra.
    with ThreadPoolExecutor(max_workers=1) as hilo:
        futuro = hilo.submit(detectar_acordes, audio.muestras, audio.sr, None, op.septimas)
        versos, fuente, titulo_final = [], "", letras_web.limpiar_titulo(audio.titulo)
        if op.sin_letra:
            aviso("Escuchando los acordes…", 0.3)
        else:
            versos, fuente, titulo_final = _letra(audio, op, aviso, titulo_final)
        aviso("Terminando los acordes…", 0.92)
        acordes, tempo = futuro.result()

    analisis = Analisis(titulo_final, acordes, tempo, versos, fuente)
    _guardar_memoria(clave, analisis)
    return analisis


def _letra(audio: Audio, op: Opciones, aviso, titulo: str) -> tuple[list[Verso], str, str]:
    def escuchar(muestras, modelo, desde, hasta, inicio=0.0):
        def prog(f):
            aviso("Escuchando la letra…", desde + (hasta - desde) * f)
        versos, _ = transcribir(muestras, modelo, op.idioma, progreso=prog)
        if inicio:  # tiempos relativos al trozo -> tiempos de la canción
            for v in versos:
                v.inicio += inicio
                v.fin += inicio
                for p in v.palabras:
                    p.inicio += inicio
                    p.fin += inicio
        return versos

    res = None
    if op.letra_internet:
        aviso("Buscando la letra exacta en internet…", 0.05)
        res = letras_web.buscar(audio.titulo, audio.duracion, audio.artista, audio.cancion)

    if res:
        lrc = letras_web.leer_lrc(res["syncedLyrics"])
        nombre = f"{res.get('artistName', '')} - {res.get('trackName', '')}".strip(" -") or titulo
        con_texto = [t for t, txt in lrc if txt]
        if con_texto:
            # Atajo: escuchar solo un trozo con el modelo rápido para calcular el desfase.
            extra = max(0.0, audio.duracion - (res.get("duration") or audio.duracion))
            ini = max(0.0, con_texto[0] - 3)
            fin = min(audio.duracion, con_texto[0] + extra + 80)
            aviso("Letra encontrada. Calzándola con el audio…", 0.1)
            trozo = audio.muestras[int(ini * audio.sr):int(fin * audio.sr)]
            versos_voz = escuchar(trozo, MODELO_RAPIDO, 0.1, 0.85, ini)
            desfase = letras_web.calcular_desfase(lrc, versos_voz, audio.duracion,
                                                  res.get("duration") or 0)
            if desfase is not None:
                versos = letras_web.versos_desde_lrc(lrc, desfase, audio.duracion, versos_voz)
                return versos, "LRCLIB (sincronizada)", nombre

        # No calzó con el trozo: se escucha toda la canción y se intenta de nuevo.
        aviso("Escuchando la canción completa…", 0.3)
        versos_voz = escuchar(audio.muestras, op.modelo, 0.3, 0.9)
        desfase = letras_web.calcular_desfase(lrc, versos_voz, audio.duracion,
                                              res.get("duration") or 0)
        if desfase is not None:
            versos = letras_web.versos_desde_lrc(lrc, desfase, audio.duracion, versos_voz)
            return versos, "LRCLIB (sincronizada)", nombre
        print("Se encontró la letra en internet, pero no se pudo calzar con este audio.")
        return versos_voz, "reconocida del audio", titulo

    aviso("Cargando el reconocedor de voz (la primera vez se descarga)…", 0.08)
    return escuchar(audio.muestras, op.modelo, 0.1, 0.9), "reconocida del audio", titulo


# ------------------------------------------------------------------ cancionero

def armar(analisis: Analisis, op: Opciones) -> Cancion:
    cancion = armar_cancion(analisis.titulo, analisis.versos, analisis.acordes, analisis.tempo,
                            op.transponer, op.cejilla, op.latino)
    cancion.fuente_letra = analisis.fuente_letra
    return cancion


def escribir_pdf(cancion: Cancion, carpeta: str, sufijo: str = "") -> str:
    os.makedirs(carpeta, exist_ok=True)
    base = os.path.join(carpeta, nombre_archivo(cancion.titulo) + sufijo)
    with open(base + ".txt", "w", encoding="utf-8") as f:
        f.write(cancion.como_texto())
    return generar_pdf(cancion, base + ".pdf")


def procesar(origen: str, carpeta: str, opciones: Opciones | None = None,
             progreso=None, titulo: str | None = None) -> tuple[Cancion, str]:
    """Devuelve (canción, ruta_del_pdf). `progreso(paso:str, fraccion:float)` es opcional."""
    op = opciones or Opciones()
    aviso = progreso or (lambda paso, f: None)
    analisis = analizar(origen, carpeta, op, aviso, titulo)
    aviso("Armando el cancionero…", 0.97)
    cancion = armar(analisis, op)
    ruta_pdf = escribir_pdf(cancion, carpeta)
    aviso("¡Listo!", 1.0)
    return cancion, ruta_pdf
