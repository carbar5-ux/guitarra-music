"""Genera el PDF del cancionero: acordes sobre la letra y diagramas de guitarra."""

from __future__ import annotations

from reportlab.lib.colors import HexColor, black
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

from .cancionero import Cancion, Linea
from .diagramas import FORMAS, cejilla_de_forma

COLOR_ACORDE = HexColor("#B3261E")
COLOR_SUAVE = HexColor("#666666")
MARGEN = 16 * mm
TAM = 11  # tamaño de letra de la canción
ANCHO_CHAR = 0.6 * TAM  # Courier es monoespaciada


def _partir(ln: Linea, max_cols: int) -> list[Linea]:
    """Parte una línea larga en varias, cortando letra y acordes en la misma columna."""
    acordes, letra, partes = ln.acordes.rstrip(), ln.letra, []
    while max(len(acordes), len(letra)) > max_cols:
        corte = letra.rfind(" ", 1, max_cols + 1) if len(letra) > max_cols else -1
        if corte <= 0:
            corte = max_cols
        # no cortar un nombre de acorde a la mitad
        while 0 < corte < len(acordes) and acordes[corte - 1] != " " and acordes[corte] != " ":
            corte -= 1
        if corte <= 0:
            corte = max_cols
        partes.append(Linea(acordes[:corte], letra[:corte].rstrip(),
                            "" if partes else ln.etiqueta))
        acordes, letra = acordes[corte:], letra[corte:]
        sangria = [len(t) - len(t.lstrip(" ")) for t in (acordes, letra) if t.strip()]
        quitar = min(sangria) if sangria else 0
        acordes, letra = acordes[quitar:], letra[quitar:]
    partes.append(Linea(acordes, letra, "" if partes else ln.etiqueta))
    return partes


def _ascii(texto: str) -> str:
    # Las fuentes base del PDF usan Latin-1; se reemplaza lo que no se puede mostrar.
    return texto.encode("latin-1", "replace").decode("latin-1")


def generar_pdf(cancion: Cancion, ruta: str) -> str:
    c = canvas.Canvas(ruta, pagesize=A4)
    c.setTitle(cancion.titulo)
    c.setAuthor("Guitarra Miusic")
    ancho, alto = A4
    max_cols = int((ancho - 2 * MARGEN) / ANCHO_CHAR)
    pagina = [1]

    def pie():
        c.setFont("Helvetica", 8)
        c.setFillColor(COLOR_SUAVE)
        c.drawCentredString(ancho / 2, 9 * mm,
                            f"{_ascii(cancion.titulo)}  ·  página {pagina[0]}  ·  "
                            "Acordes y letra generados automáticamente: revísalos de oído")
        c.setFillColor(black)

    def nueva_pagina():
        pie()
        c.showPage()
        pagina[0] += 1
        return alto - MARGEN

    # Encabezado
    y = alto - MARGEN
    c.setFont("Helvetica-Bold", 20)
    c.drawString(MARGEN, y - 16, _ascii(cancion.titulo)[:60])
    y -= 32
    c.setFont("Helvetica", 10)
    c.setFillColor(COLOR_SUAVE)
    info = f"Tono: {cancion.tonalidad}    Tempo: {round(cancion.tempo)} BPM"
    if cancion.fuente_letra:
        info += f"    Letra: {cancion.fuente_letra}"
    c.drawString(MARGEN, y, _ascii(info))
    y -= 14
    if cancion.cejilla:
        c.setFillColor(COLOR_ACORDE)
        c.setFont("Helvetica-Bold", 11)
        c.drawString(MARGEN, y, f"Cejilla (capo) en el traste {cancion.cejilla}")
        y -= 14
    c.setFillColor(black)
    c.setStrokeColor(HexColor("#DDDDDD"))
    c.line(MARGEN, y, ancho - MARGEN, y)
    y -= 18

    alto_linea = TAM * 1.25
    for original in cancion.lineas:
        for ln in _partir(original, max_cols):
            necesario = alto_linea * ((1 if ln.acordes.strip() else 0) + (1 if ln.letra else 0)
                                      + (1.2 if ln.etiqueta else 0)) + 4
            if y - necesario < 16 * mm:
                y = nueva_pagina()
            if ln.etiqueta:
                c.setFont("Helvetica-Oblique", 9)
                c.setFillColor(COLOR_SUAVE)
                c.drawString(MARGEN, y, f"[{_ascii(ln.etiqueta)}]")
                y -= alto_linea * 1.1
            if ln.acordes.strip():
                c.setFont("Courier-Bold", TAM)
                c.setFillColor(COLOR_ACORDE)
                c.drawString(MARGEN, y, _ascii(ln.acordes.rstrip()))
                y -= alto_linea
            if ln.letra:
                c.setFont("Courier", TAM)
                c.setFillColor(black)
                c.drawString(MARGEN, y, _ascii(ln.letra))
                y -= alto_linea
            y -= 4 if not ln.etiqueta else alto_linea * 0.6
        c.setFillColor(black)

    if cancion.acordes_usados:
        y = _dibujar_diagramas(c, cancion, y, nueva_pagina, ancho)
    pie()
    c.save()
    return ruta


# ------------------------------------------------------------ diagramas

def _dibujar_diagramas(c, cancion: Cancion, y: float, nueva_pagina, ancho: float) -> float:
    celda_w, celda_h = 30 * mm, 42 * mm
    por_fila = int((ancho - 2 * MARGEN) // celda_w)
    filas = -(-len(cancion.acordes_usados) // por_fila)
    if y - 20 - celda_h < 16 * mm:
        y = nueva_pagina()
    c.setFont("Helvetica-Bold", 13)
    c.setFillColor(black)
    titulo = "Acordes de la canción"
    if cancion.cejilla:
        titulo += f" (formas con cejilla en traste {cancion.cejilla})"
    c.drawString(MARGEN, y - 6, titulo)
    y -= 20
    for f in range(filas):
        if y - celda_h < 16 * mm:
            y = nueva_pagina()
        for k, clave in enumerate(cancion.acordes_usados[f * por_fila:(f + 1) * por_fila]):
            _diagrama(c, MARGEN + k * celda_w, y, cancion.nombres[clave], FORMAS[clave])
        y -= celda_h
    return y


def _diagrama(c, x: float, y_top: float, nombre: str, trastes: list[int]):
    sep = 4 * mm  # separación entre cuerdas
    alto_traste = 5.5 * mm
    n_trastes = 4
    x0 = x + 3 * mm
    y0 = y_top - 13 * mm  # borde superior del diapasón

    c.setFont("Helvetica-Bold", 12)
    c.setFillColor(COLOR_ACORDE)
    c.drawCentredString(x0 + 2.5 * sep, y_top - 5 * mm, _ascii(nombre))
    c.setFillColor(black)

    pisados = [t for t in trastes if t > 0]
    base = 1 if not pisados or max(pisados) <= n_trastes else min(pisados)

    c.setStrokeColor(black)
    c.setLineWidth(0.6)
    for i in range(6):  # cuerdas
        c.line(x0 + i * sep, y0, x0 + i * sep, y0 - n_trastes * alto_traste)
    for j in range(n_trastes + 1):  # trastes
        c.line(x0, y0 - j * alto_traste, x0 + 5 * sep, y0 - j * alto_traste)
    if base == 1:
        c.setLineWidth(2.2)
        c.line(x0, y0, x0 + 5 * sep, y0)  # cejuela
        c.setLineWidth(0.6)
    else:
        c.setFont("Helvetica", 7)
        c.drawRightString(x0 - 1.2 * mm, y0 - alto_traste * 0.7, f"{base}")

    barra = cejilla_de_forma(trastes)
    if barra is not None:
        cuerdas = [i for i, t in enumerate(trastes) if t >= 0]
        yb = y0 - (barra - base + 0.5) * alto_traste
        c.setLineWidth(5)
        c.setLineCap(1)
        c.line(x0 + cuerdas[0] * sep, yb, x0 + cuerdas[-1] * sep, yb)
        c.setLineWidth(0.6)

    for i, t in enumerate(trastes):
        cx = x0 + i * sep
        if t < 0:
            c.setFont("Helvetica", 7)
            c.drawCentredString(cx, y0 + 1.3 * mm, "x")
        elif t == 0:
            c.circle(cx, y0 + 2 * mm, 1.1 * mm, stroke=1, fill=0)
        else:
            cy = y0 - (t - base + 0.5) * alto_traste
            c.setFillColor(black)
            c.circle(cx, cy, 1.5 * mm, stroke=0, fill=1)
