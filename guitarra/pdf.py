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
    c.setAuthor("Guitarra Music")
    ancho, alto = A4
    max_cols = int((ancho - 2 * MARGEN) / ANCHO_CHAR)
    pagina = [1]

    def pie():
        c.setStrokeColor(HexColor("#E5E0DB"))
        c.setLineWidth(0.5)
        c.line(MARGEN, 12 * mm, ancho - MARGEN, 12 * mm)
        c.setFont("Helvetica", 7.5)
        c.setFillColor(COLOR_SUAVE)
        c.drawString(MARGEN, 8 * mm, _ascii(f"Guitarra Music  ·  {cancion.titulo}")[:90])
        c.drawRightString(ancho - MARGEN, 8 * mm, _ascii(f"Página {pagina[0]}"))
        c.drawCentredString(ancho / 2, 4.5 * mm,
                            _ascii("Acordes y letra sacados de oído automáticamente: revísalos tocando"))
        c.setFillColor(black)

    def nueva_pagina():
        pie()
        c.showPage()
        pagina[0] += 1
        return alto - MARGEN

    # Encabezado: franja roja con el título y "fichas" con tono, tempo y cejilla
    franja = 30 * mm
    c.setFillColor(COLOR_ACORDE)
    c.rect(0, alto - franja, ancho, franja, stroke=0, fill=1)
    c.setFillColor(HexColor("#FFFFFF"))
    titulo = _ascii(cancion.titulo)
    tam_titulo = 22
    while tam_titulo > 13 and c.stringWidth(titulo, "Helvetica-Bold", tam_titulo) > ancho - 2 * MARGEN:
        tam_titulo -= 1
    c.setFont("Helvetica-Bold", tam_titulo)
    c.drawString(MARGEN, alto - 15 * mm, titulo[:80])
    c.setFont("Helvetica", 9)
    c.setFillColor(HexColor("#F6D6D3"))
    c.drawString(MARGEN, alto - 22 * mm, "Cancionero para guitarra  ·  Guitarra Music")

    y = alto - franja - 9 * mm
    fichas = [f"Tono: {cancion.tonalidad}", f"Tempo: {round(cancion.tempo)} BPM"]
    if cancion.cejilla:
        fichas.append(f"Cejilla en traste {cancion.cejilla}")
    if cancion.fuente_letra:
        fichas.append(f"Letra: {cancion.fuente_letra}")
    x = MARGEN
    for i, ficha in enumerate(fichas):
        texto = _ascii(ficha)
        destacada = cancion.cejilla and i == 2
        fuente = "Helvetica-Bold" if destacada else "Helvetica"
        w = c.stringWidth(texto, fuente, 9) + 5 * mm
        if x + w > ancho - MARGEN:
            x, y = MARGEN, y - 8 * mm
        c.setFillColor(HexColor("#FBE9E7") if destacada else HexColor("#F2EFEC"))
        c.roundRect(x, y - 2 * mm, w, 6.5 * mm, 3 * mm, stroke=0, fill=1)
        c.setFillColor(COLOR_ACORDE if destacada else HexColor("#333333"))
        c.setFont(fuente, 9)
        c.drawString(x + 2.5 * mm, y, texto)
        x += w + 2.5 * mm
    c.setFillColor(black)
    y -= 14 * mm

    alto_linea = TAM * 1.25
    for original in cancion.lineas:
        for ln in _partir(original, max_cols):
            necesario = alto_linea * ((1 if ln.acordes.strip() else 0) + (1 if ln.letra else 0)
                                      + (1.2 if ln.etiqueta else 0)) + 4
            if y - necesario < 18 * mm:
                y = nueva_pagina()
            if ln.etiqueta:
                etiqueta = _ascii(ln.etiqueta).upper()
                c.setFont("Helvetica-Bold", 8.5)
                w = c.stringWidth(etiqueta, "Helvetica-Bold", 8.5) + 4 * mm
                c.setFillColor(HexColor("#FBE9E7"))
                c.roundRect(MARGEN - 1.5 * mm, y - 1.6 * mm, w, 5.2 * mm, 1.5 * mm, stroke=0, fill=1)
                c.setFillColor(COLOR_ACORDE)
                c.drawString(MARGEN + 0.5 * mm, y, etiqueta)
                y -= alto_linea * 1.3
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
            y -= 6 if not ln.etiqueta else alto_linea * 0.6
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
