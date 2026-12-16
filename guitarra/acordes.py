"""Reconocimiento de acordes a partir del audio (cromagrama + plantillas + Viterbi)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

NOTAS_SOST = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
NOTAS_BEM = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"]
LATINO = {"C": "Do", "D": "Re", "E": "Mi", "F": "Fa", "G": "Sol", "A": "La", "B": "Si"}

# Tonalidades que se escriben con bemoles (mayores y menores relativas).
_TONOS_BEMOL = {5, 10, 3, 8, 1}  # F, Bb, Eb, Ab, Db

CALIDADES = {"": (0, 4, 7), "m": (0, 3, 7),
             "7": (0, 4, 7, 10), "maj7": (0, 4, 7, 11), "m7": (0, 3, 7, 10)}
TRIADAS = ("", "m")


@dataclass
class Acorde:
    inicio: float
    fin: float
    raiz: int | None  # 0=C … 11=B; None = sin acorde (silencio / percusión)
    calidad: str = ""  # "" mayor, "m" menor, "7", "maj7", "m7"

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

_PESOS = {0: 1.0, 3: 0.85, 4: 0.85, 7: 0.75, 10: 0.7, 11: 0.7}
PESO_BAJO = 0.22           # cuánto ayuda que la nota grave sea la raíz


def _plantillas(septimas: bool) -> tuple[np.ndarray, list[tuple[int | None, str]]]:
    filas, etiquetas = [], []
    calidades = CALIDADES if septimas else {k: CALIDADES[k] for k in TRIADAS}
    for calidad, intervalos in calidades.items():
        for raiz in range(12):
            v = np.zeros(12)
            for i in intervalos:
                v[(raiz + i) % 12] = _PESOS[i]
            filas.append(v / np.linalg.norm(v))
            etiquetas.append((raiz, calidad))
    return np.array(filas), etiquetas


def _grilla(beats: np.ndarray, n_frames: int, max_frames: int) -> np.ndarray:
    """Pulsos del tema, subdivididos para que ningún tramo sea más largo que max_frames."""
    import librosa

    beats = librosa.util.fix_frames(beats, x_min=0, x_max=n_frames)
    puntos = [int(beats[0])]
    for f in beats[1:]:
        f = int(f)
        partes = max(1, int(np.ceil((f - puntos[-1]) / max_frames)))
        paso = (f - puntos[-1]) / partes
        base = puntos[-1]
        puntos.extend(int(round(base + paso * k)) for k in range(1, partes + 1))
    return np.unique(np.array(puntos))


def detectar_acordes(y: np.ndarray, sr: int, progreso=None,
                     septimas: bool = True) -> tuple[list[Acorde], float]:
    """Devuelve (lista de acordes, tempo en BPM)."""
    import librosa

    hop = 512
    y_arm = librosa.effects.harmonic(y, margin=4)
    if progreso:
        progreso(0.25)
    chroma = librosa.feature.chroma_cqt(y=y_arm, sr=sr, hop_length=hop, bins_per_octave=36)
    # Cromagrama solo de los graves (E1 a E3) para saber qué nota hace el bajo.
    fmin = librosa.note_to_hz("E1")
    graves = np.abs(librosa.cqt(y_arm, sr=sr, hop_length=hop, fmin=fmin, n_bins=24,
                                bins_per_octave=12))
    bajo = librosa.feature.chroma_cqt(C=graves, sr=sr, hop_length=hop, fmin=fmin,
                                      bins_per_octave=12, n_octaves=2)
    if progreso:
        progreso(0.6)
    tempo, beats = librosa.beat.beat_track(y=y, sr=sr, hop_length=hop)
    tempo = float(np.atleast_1d(tempo)[0])
    n_frames = min(chroma.shape[1], bajo.shape[1])
    chroma, bajo = chroma[:, :n_frames], bajo[:, :n_frames]
    grilla = _grilla(beats, n_frames, max_frames=max(1, int(0.7 * sr / hop)))

    sync = librosa.util.sync(chroma, grilla, aggregate=np.median)
    sync_bajo = librosa.util.sync(bajo, grilla, aggregate=np.mean)
    rms = librosa.feature.rms(y=y, hop_length=hop)[0]
    energia = librosa.util.sync(rms[None, :n_frames], grilla, aggregate=np.mean)[0]

    plantillas, etiquetas = _plantillas(False)
    tiempos = librosa.frames_to_time(grilla, sr=sr, hop_length=hop)
    pulso = 60.0 / tempo if 40 < tempo < 220 else 0.5
    minimo = max(0.35, 0.9 * pulso)  # un acorde dura al menos ~un pulso

    # 1ª pasada: sin preferencias, solo para conocer la tonalidad.
    previos = _viterbi(sync, sync_bajo, energia, plantillas, etiquetas, tiempos, None)
    tono = estimar_tonalidad(_limpiar(previos, minimo))
    if progreso:
        progreso(0.85)
    # 2ª pasada: se favorecen los acordes propios de la tonalidad.
    acordes = _limpiar(_viterbi(sync, sync_bajo, energia, plantillas, etiquetas, tiempos, tono),
                       minimo)
    if septimas:
        _reforzar_septimas(acordes, sync, tiempos[:-1], tono)
        acordes = _limpiar(acordes, minimo)
    if progreso:
        progreso(0.95)
    return acordes, tempo


BONO_TONALIDAD = 0.03  # preferencia por los acordes de la tonalidad


def acordes_del_tono(t: Tonalidad) -> set[tuple[int, str]]:
    r = t.raiz
    if t.menor:  # i III iv v V VI VII
        grados = [(0, "m"), (3, ""), (5, "m"), (7, "m"), (7, ""), (8, ""), (10, "")]
    else:  # I ii iii IV V vi
        grados = [(0, ""), (2, "m"), (4, "m"), (5, ""), (7, ""), (9, "m")]
    return {((r + i) % 12, q) for i, q in grados}


def escala(t: Tonalidad) -> set[int]:
    pasos = (0, 2, 3, 5, 7, 8, 10, 11) if t.menor else (0, 2, 4, 5, 7, 9, 11)
    return {(t.raiz + i) % 12 for i in pasos}


def _viterbi(sync, sync_bajo, energia, plantillas, etiquetas, tiempos,
             tono: Tonalidad | None) -> list[Acorde]:
    import librosa

    norm = sync / (np.linalg.norm(sync, axis=0, keepdims=True) + 1e-9)
    sim = plantillas @ norm  # (n_acordes, n_tramos)
    bajo_rel = sync_bajo / (sync_bajo.max(axis=0, keepdims=True) + 1e-9)
    propios = acordes_del_tono(tono) if tono else set()
    for k, (raiz, calidad) in enumerate(etiquetas):
        sim[k] += PESO_BAJO * (bajo_rel[raiz] - 1)  # castiga si la raíz no está en el bajo
        if (raiz, calidad) in propios:
            sim[k] += BONO_TONALIDAD

    # Estado extra "sin acorde" para partes en silencio.
    umbral = 0.08 * (np.max(energia) + 1e-9)
    sin_acorde = np.where(energia < umbral, 1.0, 0.3)[None, :]
    puntajes = np.vstack([sim, sin_acorde])
    prob = np.exp(14 * puntajes)
    prob /= prob.sum(axis=0, keepdims=True)
    trans = librosa.sequence.transition_loop(prob.shape[0], 0.85)
    camino = librosa.sequence.viterbi(prob, trans)

    etiquetas = etiquetas + [(None, "")]
    acordes: list[Acorde] = []
    for i, estado in enumerate(camino):
        ini, fin = float(tiempos[i]), float(tiempos[i + 1])
        raiz, cal = etiquetas[estado]
        if acordes and acordes[-1].raiz == raiz and acordes[-1].calidad == cal:
            acordes[-1].fin = fin
        else:
            acordes.append(Acorde(ini, fin, raiz, cal))
    return acordes


def _reforzar_septimas(acordes: list[Acorde], sync: np.ndarray, inicios: np.ndarray,
                       tono: Tonalidad | None = None, rel_triada: float = 0.65,
                       rel_fondo: float = 3.0):
    """Segundo paso: una tríada pasa a séptima si esa nota suena casi como las del acorde.

    `rel_triada`: la séptima debe tener al menos ese % de la nota más débil de la tríada.
    `rel_fondo`: y ser varias veces más fuerte que las notas ajenas al acorde (evita que
    los armónicos o una nota de paso de la melodía la inventen).
    `tono`: si se conoce, solo se aceptan séptimas cuya nota pertenece a la escala.
    """
    notas_tono = escala(tono) if tono else set(range(12))
    for a in acordes:
        if a.raiz is None or a.calidad not in TRIADAS:
            continue
        sel = (inicios >= a.inicio - 1e-3) & (inicios < a.fin - 1e-3)
        if not sel.any():
            continue
        c = np.median(sync[:, sel], axis=1)
        c = c / (c.max() + 1e-9)
        nota = lambda i: c[(a.raiz + i) % 12]  # noqa: E731
        triada = CALIDADES[a.calidad]
        debil = min(nota(i) for i in triada)
        fondo = float(np.median([nota(i) for i in range(12) if i not in (*triada, 10, 11)]))
        candidatos = {"7": 10, "maj7": 11} if a.calidad == "" else {"m7": 10}
        mejor, valor = None, 0.0
        for nombre, i in candidatos.items():
            v = nota(i)
            if (a.raiz + i) % 12 not in notas_tono:
                continue
            if v >= rel_triada * debil and v >= rel_fondo * fondo and v >= 0.15 and v > valor:
                mejor, valor = nombre, v
        if mejor and a.calidad == "" and abs(nota(10) - nota(11)) < 0.1:
            mejor = None  # las dos séptimas parejas: dudoso, se deja la tríada
        if mejor:
            a.calidad = mejor


def _limpiar(acordes: list[Acorde], minimo: float = 0.35) -> list[Acorde]:
    """Une acordes muy cortos (ruido) con el vecino."""
    res: list[Acorde] = []
    for a in acordes:
        a = Acorde(a.inicio, a.fin, a.raiz, a.calidad)
        if res and (a.fin - a.inicio) < minimo:
            res[-1].fin = a.fin
            continue
        if res and (res[-1].fin - res[-1].inicio) < minimo and len(res) == 1:
            a.inicio = res[-1].inicio  # el primero muy corto se une al siguiente
            res[-1] = a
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
_FACILES = {(0, ""), (2, ""), (4, ""), (7, ""), (9, ""), (2, "m"), (4, "m"), (9, "m"),
            (0, "7"), (2, "7"), (4, "7"), (7, "7"), (9, "7"), (11, "7"),
            (0, "maj7"), (2, "maj7"), (5, "maj7"), (7, "maj7"), (9, "maj7"),
            (2, "m7"), (4, "m7"), (9, "m7")}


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
