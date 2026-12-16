"""Transcripción de la letra con Whisper (faster-whisper), con tiempos por palabra."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass
class Palabra:
    texto: str
    inicio: float
    fin: float


@dataclass
class Verso:
    inicio: float
    fin: float
    palabras: list[Palabra] = field(default_factory=list)

    @property
    def texto(self) -> str:
        return "".join(p.texto for p in self.palabras).strip()


_MODELOS: dict[tuple[str, str], object] = {}
_SIN_GPU = False  # se activa si la tarjeta gráfica falla (p. ej. falta CUDA / cublas)


def _modelo(nombre: str, dispositivo: str):
    clave = (nombre, dispositivo)
    if clave not in _MODELOS:
        from faster_whisper import WhisperModel

        tipo = "int8" if dispositivo == "cpu" else "default"
        _MODELOS[clave] = WhisperModel(nombre, device=dispositivo, compute_type=tipo)
    return _MODELOS[clave]


def _es_error_gpu(e: Exception) -> bool:
    t = str(e).lower()
    return any(x in t for x in ("cublas", "cudnn", "cuda", "libcu", "gpu", "nvrtc"))


def transcribir(muestras: np.ndarray, modelo: str = "small", idioma: str | None = None,
                progreso=None) -> tuple[list[Verso], str]:
    """Devuelve (versos, idioma_detectado). Usa la tarjeta gráfica si funciona; si no, la CPU."""
    global _SIN_GPU
    if not _SIN_GPU:
        try:
            return _transcribir(muestras, modelo, idioma, progreso, "auto")
        except (RuntimeError, OSError, ValueError) as e:
            if not _es_error_gpu(e):
                raise
            print(f"La tarjeta gráfica no está disponible ({e}); se usará el procesador.")
            _SIN_GPU = True
            _MODELOS.pop((modelo, "auto"), None)
    return _transcribir(muestras, modelo, idioma, progreso, "cpu")


def _transcribir(muestras, modelo, idioma, progreso, dispositivo):
    m = _modelo(modelo, dispositivo)
    segmentos, info = m.transcribe(
        muestras,
        language=idioma or None,
        word_timestamps=True,
        vad_filter=True,  # ignora partes instrumentales
        condition_on_previous_text=False,  # evita repeticiones "alucinadas"
    )
    versos: list[Verso] = []
    total = max(info.duration, 1e-6)
    for seg in segmentos:  # la transcripción ocurre aquí (y aquí falla si la GPU no sirve)
        palabras = [Palabra(w.word, w.start, w.end) for w in (seg.words or []) if w.word.strip()]
        if not palabras:
            continue
        versos.extend(_partir_verso(Verso(palabras[0].inicio, palabras[-1].fin, palabras)))
        if progreso:
            progreso(min(seg.end / total, 1.0))
    return versos, info.language


def _partir_verso(v: Verso, max_chars: int = 48) -> list[Verso]:
    """Whisper a veces junta varios versos; los parte por pausas largas o largo excesivo."""
    resultado, actual = [], []
    for i, p in enumerate(v.palabras):
        if actual:
            pausa = p.inicio - actual[-1].fin
            largo = len("".join(x.texto for x in actual))
            if pausa > 0.7 or (largo > max_chars and p.texto.startswith(" ")):
                resultado.append(Verso(actual[0].inicio, actual[-1].fin, actual))
                actual = []
        actual.append(p)
    if actual:
        resultado.append(Verso(actual[0].inicio, actual[-1].fin, actual))
    return resultado
