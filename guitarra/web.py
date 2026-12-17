"""Aplicación web: se abre en el navegador del PC o del celular (misma red Wi-Fi)."""

from __future__ import annotations

import os
import re
import socket
import tempfile
import threading
import time
import traceback
import uuid

from flask import Flask, abort, jsonify, render_template, request, send_file
from werkzeug.utils import secure_filename

from . import __version__
from . import letra
from .proceso import MODELO_RAPIDO, Opciones, analizar, armar, escribir_pdf

CARPETA = os.environ.get("GUITARRA_CARPETA") or os.path.join(tempfile.gettempdir(),
                                                             "guitarra_music")
os.makedirs(CARPETA, exist_ok=True)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 200 * 1024 * 1024  # archivos de hasta 200 MB

_trabajos: dict[str, dict] = {}
_cola = threading.Semaphore(1)  # una canción a la vez para no saturar el equipo
EN_INTERNET = bool(os.environ.get("SPACE_ID") or os.environ.get("GUITARRA_EN_INTERNET"))
DURACION_TRABAJO = 3 * 3600  # en un servidor compartido, los resultados se borran a las 3 h


def _limpiar_trabajos():
    """Borra trabajos viejos (memoria y archivos) para que el servidor no se llene."""
    import shutil

    limite = time.time() - DURACION_TRABAJO
    for tid in [k for k, t in _trabajos.items() if t.get("creado", 0) < limite]:
        _trabajos.pop(tid, None)
        shutil.rmtree(os.path.join(CARPETA, tid), ignore_errors=True)


def _ejecutar(tid: str, origen: str, opciones: Opciones, titulo: str | None):
    t = _trabajos[tid]
    t.update(paso="En cola: otra canción se está analizando, espera un momento…", progreso=0.0)
    with _cola:
        t["paso"], t["progreso"] = "Empezando…", 0.01
        carpeta = os.path.join(CARPETA, tid)
        try:
            analisis = analizar(origen, carpeta, opciones,
                                lambda p, f: t.update(paso=p, progreso=f), titulo)
            t.update(paso="Armando el cancionero…", progreso=0.98)
            t["analisis"], t["opciones"], t["carpeta"] = analisis, opciones, carpeta
            _publicar(t, armar(analisis, opciones))
        except Exception as e:  # noqa: BLE001 - se muestra el error al usuario
            traceback.print_exc()
            t.update(estado="error", error=_error_amigable(e))


def _error_amigable(e: Exception) -> str:
    msg = re.sub(r"\x1b\[[0-9;]*m", "", str(e)).replace("ERROR: ", "").strip()
    bajo = msg.lower()
    if ("403" in msg or "sign in to confirm" in bajo or "bot" in bajo) and EN_INTERNET:
        return ("YouTube no deja descargar desde servidores de internet. Sube el archivo de "
                "audio de la canción con el botón de arriba (mp3, m4a…) y funcionará igual.")
    if "403" in msg or "sign in to confirm" in bajo or "bot" in bajo:
        return ("YouTube bloqueó la descarga. Cierra el programa y vuelve a abrirlo (se "
                "actualiza solo). Si sigue igual, descarga el audio con otra app y súbelo con "
                "'Elegir archivo de audio'.")
    if "unsupported url" in bajo or "is not a valid url" in bajo:
        return "El link no es válido. Copia el link completo del video de YouTube."
    if "video unavailable" in bajo or "private video" in bajo:
        return "Ese video no está disponible (es privado, fue borrado o tiene restricción)."
    if "huggingface" in bajo or "connection" in bajo or "getaddrinfo" in bajo:
        return "No se pudo conectar a internet para descargar el audio o el modelo de voz."
    return msg or e.__class__.__name__


def _publicar(t: dict, cancion, sufijo: str = ""):
    t["pdf"] = escribir_pdf(cancion, t["carpeta"], sufijo)
    t["version"] = t.get("version", 0) + 1
    op = t["opciones"]
    t.update(estado="listo", titulo=cancion.titulo, texto=cancion.como_texto(),
             tono=cancion.tonalidad, cejilla=cancion.cejilla, transponer=op.transponer,
             con_cejilla=op.cejilla, latino=op.latino)


@app.post("/api/rehacer/<tid>")
def api_rehacer(tid: str):
    """Cambia tono, cejilla o cifrado sin volver a escuchar la canción (instantáneo)."""
    t = _trabajos.get(tid)
    if not t or "analisis" not in t:
        abort(404)
    op = t["opciones"]
    datos = request.get_json(silent=True) or {}
    if "transponer" in datos:
        op.transponer = max(-11, min(11, int(datos["transponer"])))
    if "cejilla" in datos:
        op.cejilla = bool(datos["cejilla"])
    if "latino" in datos:
        op.latino = bool(datos["latino"])
    sufijo = f"_{op.transponer:+d}" if op.transponer else ""
    _publicar(t, armar(t["analisis"], op), sufijo)
    return api_estado(tid)


@app.get("/")
def inicio():
    return render_template("index.html", version=__version__, en_internet=EN_INTERNET)


@app.get("/sw.js")
def service_worker():
    # Debe servirse desde la raíz para que la app instalada cubra todo el sitio.
    return send_file(os.path.join(app.static_folder, "sw.js"), mimetype="text/javascript",
                     max_age=0)


@app.post("/api/procesar")
def api_procesar():
    url = (request.form.get("url") or "").strip()
    archivo = request.files.get("archivo")
    titulo = None
    tid = uuid.uuid4().hex[:12]
    if archivo and archivo.filename:
        carpeta = os.path.join(CARPETA, tid)
        os.makedirs(carpeta, exist_ok=True)
        nombre = secure_filename(archivo.filename) or "audio"
        origen = os.path.join(carpeta, nombre)
        archivo.save(origen)
        titulo = os.path.splitext(archivo.filename)[0]
    elif url:
        origen = url
    else:
        return jsonify(error="Pega un link de YouTube o elige un archivo de audio."), 400

    try:
        transponer = int(request.form.get("transponer") or 0)
    except ValueError:
        transponer = 0
    opciones = Opciones(
        modelo=request.form.get("modelo") or "small",
        idioma=request.form.get("idioma") or None,
        transponer=max(-11, min(11, transponer)),
        cejilla=request.form.get("cejilla") == "1",
        latino=request.form.get("latino") == "1",
        sin_letra=request.form.get("sin_letra") == "1",
        septimas=request.form.get("septimas") == "1",
        letra_internet=request.form.get("letra_internet") == "1",
    )
    _limpiar_trabajos()
    _trabajos[tid] = {"estado": "trabajando", "paso": "Iniciando…", "progreso": 0.0,
                      "creado": time.time()}
    threading.Thread(target=_ejecutar, args=(tid, origen, opciones, titulo), daemon=True).start()
    return jsonify(id=tid)


@app.get("/api/estado/<tid>")
def api_estado(tid: str):
    t = _trabajos.get(tid) or abort(404)
    ocultos = {"pdf", "analisis", "opciones", "carpeta"}
    return jsonify({k: v for k, v in t.items() if k not in ocultos})


@app.get("/descargar/<tid>")
def descargar(tid: str):
    t = _trabajos.get(tid)
    if not t or t.get("estado") != "listo":
        abort(404)
    return send_file(t["pdf"], as_attachment=True, download_name=os.path.basename(t["pdf"]),
                     mimetype="application/pdf")


@app.get("/manifest.webmanifest")
def manifest():
    return jsonify({
        "name": "Guitarra Music", "short_name": "Guitarra",
        "start_url": "/", "display": "standalone",
        "background_color": "#1d1b20", "theme_color": "#B3261E",
        "icons": [{"src": "/static/icono-192.png", "sizes": "192x192", "type": "image/png"},
                  {"src": "/static/icono-512.png", "sizes": "512x512", "type": "image/png"},
                  {"src": "/static/icono.svg", "sizes": "any", "type": "image/svg+xml"}],
    })


def ip_local() -> str | None:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except OSError:
        return None


def iniciar(puerto: int = 8765, abrir: bool = True):
    from waitress import serve

    # Cargar el reconocedor de voz mientras la persona pega el link.
    threading.Thread(target=letra.precargar, args=(MODELO_RAPIDO, "small"), daemon=True).start()
    ip = None if EN_INTERNET else ip_local()
    print("\n" + "=" * 60)
    print("  GUITARRA MUSIC está funcionando")
    print(f"  En este computador:  http://localhost:{puerto}")
    if ip:
        print(f"  En tu celular (misma red Wi-Fi):  http://{ip}:{puerto}")
    print("  Para cerrar el programa cierra esta ventana o presiona Ctrl+C")
    print("=" * 60 + "\n")
    if abrir and not EN_INTERNET:
        import webbrowser

        threading.Timer(1.5, lambda: webbrowser.open(f"http://localhost:{puerto}")).start()
    serve(app, host="0.0.0.0", port=puerto, threads=8)
