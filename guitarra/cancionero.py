"""Une letra y acordes: cada acorde se coloca sobre la palabra en que suena."""

from __future__ import annotations

from dataclasses import dataclass, field

from .acordes import (Acorde, Tonalidad, estimar_tonalidad, nombre_acorde, nombre_tonalidad,
                      sugerir_cejilla, usa_bemoles)
from .letra import Verso


@dataclass
class Linea:
    acordes: str  # línea de acordes (alineada con espacios)
    letra: str    # línea de letra ("" si es instrumental)
    etiqueta: str = ""  # p. ej. "Intro", "Instrumental"


@dataclass
class Cancion:
    titulo: str
    tonalidad: str
    tempo: float
    cejilla: int
    lineas: list[Linea] = field(default_factory=list)
    acordes_usados: list[tuple[int, str]] = field(default_factory=list)
    nombres: dict[tuple[int, str], str] = field(default_factory=dict)
    bemoles: bool = False
    fuente_letra: str = ""

    def como_texto(self) -> str:
        out = [self.titulo, f"Tono: {self.tonalidad}   Tempo: {round(self.tempo)} BPM"]
        if self.fuente_letra:
            out.append(f"Letra: {self.fuente_letra}")
        if self.cejilla:
            out.append(f"Cejilla (capo) en traste {self.cejilla}")
        out.append("")
        for ln in self.lineas:
            if ln.etiqueta:
                out.append(f"[{ln.etiqueta}]")
            if ln.acordes.strip():
                out.append(ln.acordes.rstrip())
            if ln.letra:
                out.append(ln.letra)
            if ln.etiqueta:
                out.append("")
        return "\n".join(out).rstrip() + "\n"


def _clave(a: Acorde) -> tuple[int, str]:
    return (a.raiz, a.calidad)


def _linea_de_acordes(posiciones: list[tuple[int, str]]) -> str:
    linea = ""
    for col, nombre in posiciones:
        col = max(col, len(linea) + (1 if linea else 0))
        linea = linea.ljust(col) + nombre
    return linea


def _instrumental(acordes: list[Acorde], nombre) -> str:
    return comprimir([nombre(a) for a in acordes if a.raiz is not None])


def comprimir(nombres: list[str]) -> str:
    """Resume patrones repetidos: Am G Am G Am G -> | Am G | x3"""
    partes, i = [], 0
    while i < len(nombres):
        mejor_p, mejor_n = 1, 1
        for p in range(1, 9):
            patron = nombres[i:i + p]
            if len(patron) < p:
                break
            n = 1
            while nombres[i + n * p:i + (n + 1) * p] == patron:
                n += 1
            if n >= 2 and p * n > mejor_p * mejor_n:
                mejor_p, mejor_n = p, n
        if mejor_n >= 2:
            partes.append("| " + "  ".join(nombres[i:i + mejor_p]) + f" | x{mejor_n}")
            i += mejor_p * mejor_n
        else:
            partes.append(nombres[i])
            i += 1
    return "  ".join(partes)


def armar_cancion(titulo: str, versos: list[Verso], acordes: list[Acorde], tempo: float,
                  transponer: int = 0, usar_cejilla: bool = True,
                  latino: bool = False) -> Cancion:
    tono_real = estimar_tonalidad(acordes)
    acordes = [a.transponer(transponer) for a in acordes]
    tono = tono_real.transponer(transponer)

    cejilla = sugerir_cejilla(acordes) if usar_cejilla else 0
    if cejilla:  # se escriben las formas que se tocan con la cejilla puesta
        acordes = [a.transponer(-cejilla) for a in acordes]
    tono_formas = tono.transponer(-cejilla)
    bemoles = usa_bemoles(tono_formas)

    def nombre(a: Acorde) -> str:
        return nombre_acorde(a, bemoles, latino)

    cancion = Cancion(titulo=titulo, tonalidad=nombre_tonalidad(tono, latino), tempo=tempo,
                      cejilla=cejilla, bemoles=bemoles)
    if cejilla:
        cancion.tonalidad += f" (formas de {nombre_tonalidad(tono_formas, latino)})"

    usados: list[tuple[int, str]] = []
    for a in acordes:
        if a.raiz is not None and _clave(a) not in usados:
            usados.append(_clave(a))
            cancion.nombres[_clave(a)] = nombre(a)
    cancion.acordes_usados = usados

    idx = 0  # índice del próximo acorde sin usar

    def acordes_entre(t0: float, t1: float) -> list[Acorde]:
        nonlocal idx
        sel = []
        while idx < len(acordes) and acordes[idx].inicio < t1:
            if acordes[idx].fin > t0:
                sel.append(acordes[idx])
            idx += 1
        return sel

    anticipo = 0.4  # un acorde que entra justo antes de un verso pertenece a ese verso

    def sonando(t: float) -> Acorde | None:
        for a in acordes:
            if a.inicio <= t < a.fin:
                return a
        return None

    for n, verso in enumerate(versos):
        # Lo que suena antes del verso (intro / puentes instrumentales).
        previos = [a for a in acordes_entre(-1, verso.inicio - anticipo) if a.raiz is not None]
        if previos and (n == 0 or previos[-1].fin - previos[0].inicio > 6):
            cancion.lineas.append(Linea(_instrumental(previos, nombre), "",
                                        "Intro" if n == 0 else "Instrumental"))
        fin_verso = versos[n + 1].inicio - anticipo if n + 1 < len(versos) else verso.fin
        dentro = acordes_entre(verso.inicio - anticipo, max(fin_verso, verso.fin))
        activo = sonando(verso.inicio + 0.05)  # acorde que ya sonaba al empezar el verso
        if activo is not None and (not dentro or dentro[0] is not activo):
            dentro.insert(0, activo)
        ultimo = None  # cada verso muestra el acorde con que empieza

        # columna de inicio de cada palabra
        cols, letra = [], ""
        for p in verso.palabras:
            texto = p.texto if letra else p.texto.lstrip()
            espacios = len(texto) - len(texto.lstrip())
            cols.append(len(letra) + espacios)
            letra += texto

        posiciones = []
        for a in dentro:
            if a.raiz is None or _clave(a) == ultimo:
                continue
            t = max(a.inicio, verso.inicio)
            # palabra que se está cantando cuando cambia el acorde (con un poco de margen,
            # porque la voz suele entrar justo después del cambio)
            k = 0
            for i, p in enumerate(verso.palabras):
                if p.inicio <= t + 0.12:
                    k = i
            col = cols[k]
            if posiciones and posiciones[-1][0] == col:
                posiciones[-1] = (col, nombre(a))  # dos acordes en la misma palabra: el último
            else:
                posiciones.append((col, nombre(a)))
            ultimo = _clave(a)
        cancion.lineas.append(Linea(_linea_de_acordes(posiciones), letra.strip()))

    resto = [a for a in acordes[idx:] if a.raiz is not None]
    if resto and not versos:
        cancion.lineas.append(Linea(_instrumental(resto, nombre), "", "Acordes"))
    elif resto and resto[-1].fin - resto[0].inicio > 4:
        cancion.lineas.append(Linea(_instrumental(resto, nombre), "", "Final"))
    return cancion
