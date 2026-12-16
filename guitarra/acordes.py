"""Reconocimiento de acordes a partir del audio (cromagrama + plantillas + Viterbi)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

NOTAS_SOST = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
NOTAS_BEM = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"]
LATINO = {"C": "Do", "D": "Re", "E": "Mi", "F": "Fa", "G": "Sol", "A": "La", "B": "Si"}

# Tonalidades que se escriben con bemoles (mayores y menores relativas).
_TONOS_BEMOL = {5, 10, 3, 8, 1}  # F, Bb, Eb, Ab, Db

CALIDADES = {"": (0, 4, 7), "m": (0, 3, 7)}


@dataclass
class Acorde:
    inicio: float
    fin: float
    raiz: int | None  # 0=C … 11=B; None = sin acorde (silencio / percusión)
    calidad: str = ""  # "" mayor, "m" menor

    def transponer(self, semitonos: int) -> "Acorde":
        if self.raiz is None:
            return self
        return Acorde(self.inicio, self.fin, (self.raiz + semitonos) % 12, self.calidad)


@dataclass
class Tonalidad:
    raiz: int
    menor: bool

    def transponer(self, semitonos: int) -> "Tonalidad":
        return Tonalidad((self.raiz + semitonos) % 12, self.menor)


def usa_bemoles(ton: Tonalidad) -> bool:
    raiz_mayor = (ton.raiz + 3) % 12 if ton.menor else ton.raiz
    return raiz_mayor in _TONOS_BEMOL


def nombre_nota(raiz: int, bemoles: bool = False, latino: bool = False) -> str:
    n = (NOTAS_BEM if bemoles else NOTAS_SOST)[raiz % 12]
    if latino:
        n = LATINO[n[0]] + n[1:]
    return n


def nombre_acorde(a: Acorde, bemoles: bool = False, latino: bool = False) -> str:
    if a.raiz is None:
        return "N.C."
    return nombre_nota(a.raiz, bemoles, latino) + a.calidad


def nombre_tonalidad(t: Tonalidad, latino: bool = False) -> str:
    base = nombre_nota(t.raiz, usa_bemoles(t), latino)
    return f"{base} {'menor' if t.menor else 'mayor'}"


# ---------------------------------------------------------------- detección

def _plantillas() -> tuple[np.ndarray, list[tuple[int | None, str]]]:
    filas, etiquetas = [], []
    for calidad, intervalos in CALIDADES.items():
        for raiz in range(12):
            v = np.zeros(12)
            for i, peso in zip(intervalos, (1.0, 0.8, 0.9)):
                v[(raiz + i) % 12] = peso
            filas.append(v / np.linalg.norm(v))
            etiquetas.append((raiz, calidad))
    return np.array(filas), etiquetas


def detectar_acordes(y: np.ndarray, sr: int, progreso=None) -> tuple[list[Acorde], float]:
    """Devuelve (lista de acordes, tempo en BPM)."""
    import librosa

    hop = 512
    y_arm = librosa.effects.harmonic(y, margin=4)
    if progreso:
        progreso(0.3)
    chroma = librosa.feature.chroma_cqt(y=y_arm, sr=sr, hop_length=hop, bins_per_octave=36)
    if progreso:
        progreso(0.6)
    tempo, beats = librosa.beat.beat_track(y=y, sr=sr, hop_length=hop)
    tempo = float(np.atleast_1d(tempo)[0])
    n_frames = chroma.shape[1]
    beats = librosa.util.fix_frames(beats, x_min=0, x_max=n_frames)
    if len(beats) < 3:  # sin pulso claro: ventanas fijas de ~0.5 s
        beats = np.arange(0, n_frames + 1, max(1, int(0.5 * sr / hop)))
        beats = librosa.util.fix_frames(beats, x_min=0, x_max=n_frames)

    sync = librosa.util.sync(chroma, beats, aggregate=np.median)
    rms = librosa.feature.rms(y=y, hop_length=hop)[0]
    energia = librosa.util.sync(rms[None, :n_frames], beats, aggregate=np.mean)[0]

    plantillas, etiquetas = _plantillas()
    norm = sync / (np.linalg.norm(sync, axis=0, keepdims=True) + 1e-9)
    sim = plantillas @ norm  # (24, n_beats)

    # Estado extra "sin acorde" para partes en silencio.
    umbral = 0.08 * (np.max(energia) + 1e-9)
    sin_acorde = np.where(energia < umbral, 1.0, 0.35)[None, :]
    puntajes = np.vstack([sim, sin_acorde])
    prob = np.exp(12 * puntajes)
    prob /= prob.sum(axis=0, keepdims=True)

    n_estados = prob.shape[0]
    trans = librosa.sequence.transition_loop(n_estados, 0.75)
    camino = librosa.sequence.viterbi(prob, trans)
    if progreso:
        progreso(0.9)

    tiempos = librosa.frames_to_time(beats, sr=sr, hop_length=hop)
    etiquetas = etiquetas + [(None, "")]
    acordes: list[Acorde] = []
    for i, estado in enumerate(camino):
        ini, fin = float(tiempos[i]), float(tiempos[i + 1])
        raiz, cal = etiquetas[estado]
        if acordes and acordes[-1].raiz == raiz and acordes[-1].calidad == cal:
            acordes[-1].fin = fin
        else:
            acordes.append(Acorde(ini, fin, raiz, cal))
    return _limpiar(acordes), tempo


def _limpiar(acordes: list[Acorde], minimo: float = 0.35) -> list[Acorde]:
    """Une acordes muy cortos (ruido) con el anterior."""
    res: list[Acorde] = []
    for a in acordes:
        if res and (a.fin - a.inicio) < minimo:
            res[-1].fin = a.fin
            continue
        if res and res[-1].raiz == a.raiz and res[-1].calidad == a.calidad:
            res[-1].fin = a.fin
            continue
        res.append(a)
    return res


# Perfiles de Krumhansl-Kessler para estimar la tonalidad.
_PERFIL_MAYOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
_PERFIL_MENOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])


def estimar_tonalidad(acordes: list[Acorde]) -> Tonalidad:
    hist = np.zeros(12)
    for a in acordes:
        if a.raiz is None:
            continue
        for i in CALIDADES[a.calidad]:
            hist[(a.raiz + i) % 12] += a.fin - a.inicio
    mejor, puntaje = Tonalidad(0, False), -np.inf
    for raiz in range(12):
        for menor, perfil in ((False, _PERFIL_MAYOR), (True, _PERFIL_MENOR)):
            r = np.corrcoef(hist, np.roll(perfil, raiz))[0, 1]
            if np.nan_to_num(r, nan=-1) > puntaje:
                mejor, puntaje = Tonalidad(raiz, menor), r
    return mejor


# ---------------------------------------------------------------- cejilla

# Acordes "fáciles" en posición abierta (sin cejilla).
_FACILES = {(0, ""), (2, ""), (4, ""), (7, ""), (9, ""), (2, "m"), (4, "m"), (9, "m")}


def sugerir_cejilla(acordes: list[Acorde], maximo: int = 7) -> int:
    """Traste de cejilla (capo) que deja más acordes en formas abiertas fáciles."""
    duracion = {}
    for a in acordes:
        if a.raiz is not None:
            duracion[(a.raiz, a.calidad)] = duracion.get((a.raiz, a.calidad), 0) + a.fin - a.inicio
    if not duracion:
        return 0

    def dificultad(capo: int) -> float:
        return sum(d for (r, c), d in duracion.items() if ((r - capo) % 12, c) not in _FACILES)

    total = sum(duracion.values())
    mejor = min(range(maximo + 1), key=lambda c: (round(dificultad(c), 1), c))
    # Solo vale la pena si hoy hay bastante cejilla y la mejora es grande.
    if dificultad(0) > 0.3 * total and dificultad(mejor) <= 0.5 * dificultad(0):
        return mejor
    return 0
