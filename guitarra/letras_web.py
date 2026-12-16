"""Letra real y sincronizada desde LRCLIB (base de datos libre de letras, lrclib.net).

La letra de internet es exacta, pero sus tiempos son los de la versión de estudio: un video
oficial puede tener segundos extra al inicio. Por eso se calcula el desfase comparando con
lo que el reconocedor de voz escuchó en el audio.
"""

from __future__ import annotations

import json
import re
import unicodedata
import urllib.parse
import urllib.request
from difflib import SequenceMatcher

from .letra import Palabra, Verso

API = "https://lrclib.net/api"
AGENTE = "GuitarraMiusic/1.2"

_BASURA = re.compile(
    r"[\(\[][^\)\]]*(video|oficial|official|lyric|letra|audio|hd|4k|remaster|live|en vivo|"
    r"visuali[sz]er|mv|clip)[^\)\]]*[\)\]]", re.IGNORECASE)


def limpiar_titulo(titulo: str) -> str:
    t = _BASURA.sub("", titulo)
    if " - " in t:
        t = re.sub(r"\s*\|.*$", "", t)  # "Artista - Canción | Canal"
    else:
        t = t.replace(" | ", " - ", 1)  # "Artista | Canción"
    t = re.sub(r"\s+(ft\.?|feat\.?|featuring)\s+[^\-\(\[]*", " ", t, flags=re.IGNORECASE)
    t = re.sub(r"\s+", " ", t).strip(" -–—")
    return t or titulo


def separar_artista(titulo: str) -> tuple[str | None, str]:
    t = limpiar_titulo(titulo)
    for sep in (" - ", " – ", " — ", " ~ "):
        if sep in t:
            a, c = t.split(sep, 1)
            return a.strip(), c.strip()
    return None, t


def _pedir(ruta: str, params: dict) -> object:
    url = f"{API}/{ruta}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": AGENTE})
    with urllib.request.urlopen(req, timeout=12) as r:
        return json.loads(r.read().decode("utf-8"))


def buscar(titulo: str, duracion: float, artista: str | None = None,
           cancion: str | None = None) -> dict | None:
    """Devuelve el resultado de LRCLIB con letra sincronizada que mejor calza, o None."""
    a_tit, c_tit = separar_artista(titulo)
    artista, cancion = artista or a_tit, cancion or c_tit
    candidatos: list[dict] = []
    try:
        if artista:
            try:
                r = _pedir("get", {"artist_name": artista, "track_name": cancion,
                                   "duration": round(duracion)})
                if isinstance(r, dict):
                    candidatos.append(r)
            except Exception:  # noqa: BLE001 - 404 si no hay coincidencia exacta
                pass
        q = f"{artista} {cancion}" if artista else cancion
        r = _pedir("search", {"q": q})
        if isinstance(r, list):
            candidatos.extend(r[:20])
    except Exception as e:  # noqa: BLE001 - sin internet o servicio caído: se sigue sin ella
        print(f"No se pudo buscar la letra en internet: {e}")
        return None

    def puntaje(c: dict) -> float:
        nombre = _norm(f"{c.get('artistName', '')} {c.get('trackName', '')}")
        sim = SequenceMatcher(None, nombre, _norm(f"{artista or ''} {cancion}")).ratio()
        dif = abs((c.get("duration") or 0) - duracion)
        return sim - min(dif, 60) / 60  # parecido del nombre menos diferencia de duración

    buenos = [c for c in candidatos if c.get("syncedLyrics") and not c.get("instrumental")]
    if not buenos:
        return None
    mejor = max(buenos, key=puntaje)
    if abs((mejor.get("duration") or 0) - duracion) > 45 or puntaje(mejor) < 0.2:
        return None
    return mejor


def leer_lrc(lrc: str) -> list[tuple[float, str]]:
    lineas = []
    for fila in lrc.splitlines():
        marcas = re.findall(r"\[(\d+):(\d+(?:[.:]\d+)?)\]", fila)
        texto = re.sub(r"\[[^\]]*\]", "", fila).strip()
        for m, s in marcas:
            lineas.append((int(m) * 60 + float(s.replace(":", ".")), texto))
    return sorted(lineas)


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFKD", t.lower())
    t = "".join(ch for ch in t if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9 ]+", "", t).strip()


def calcular_desfase(lrc: list[tuple[float, str]], versos: list[Verso],
                     dur_audio: float, dur_letra: float) -> float | None:
    """Segundos a sumar a los tiempos de la letra para que calcen con este audio."""
    difs = []
    for v in versos:
        tv = _norm(v.texto)
        if len(tv) < 8:
            continue
        mejor, sim = None, 0.0
        for t, texto in lrc:
            r = SequenceMatcher(None, tv, _norm(texto)).ratio()
            if r > sim:
                mejor, sim = t, r
        if mejor is not None and sim >= 0.6:
            difs.append(v.inicio - mejor)
    if difs:
        difs.sort()
        med = difs[len(difs) // 2]
        cerca = [d for d in difs if abs(d - med) < 2.5]
        if len(cerca) >= max(1, len(difs) // 3):
            return sum(cerca) / len(cerca)
    if dur_letra and abs(dur_audio - dur_letra) < 3:
        return 0.0
    return None


def versos_desde_lrc(lrc: list[tuple[float, str]], desfase: float, dur_audio: float,
                     versos_voz: list[Verso] | None = None) -> list[Verso]:
    """Convierte la letra sincronizada en versos con tiempos por palabra.

    Si el reconocedor de voz escuchó palabras en ese tramo, se usan sus tiempos para
    repartir mejor las palabras; si no, se reparten según el largo de cada palabra.
    """
    palabras_voz = [p for v in (versos_voz or []) for p in v.palabras]
    salida: list[Verso] = []
    for i, (t, texto) in enumerate(lrc):
        if not texto:
            continue
        ini = t + desfase
        sig = (lrc[i + 1][0] + desfase) if i + 1 < len(lrc) else dur_audio
        palabras = texto.split()
        fin = min(sig - 0.15, ini + 0.42 * len(palabras) + 1.0)
        if fin <= ini or ini < 0 or ini > dur_audio:
            continue
        oidas = [p for p in palabras_voz if ini - 0.3 <= p.inicio < fin + 0.3]
        if len(oidas) >= 2:  # usar el ritmo real del canto dentro del verso
            ini, fin = max(ini, oidas[0].inicio - 0.1), max(oidas[-1].fin, ini + 0.5)
        pesos = [len(w) + 2 for w in palabras]
        total, acum = sum(pesos), 0
        lista = []
        for k, w in enumerate(palabras):
            a = ini + (fin - ini) * acum / total
            acum += pesos[k]
            b = ini + (fin - ini) * acum / total
            lista.append(Palabra((" " if k else "") + w, a, b))
        salida.append(Verso(lista[0].inicio, lista[-1].fin, lista))
    return salida
