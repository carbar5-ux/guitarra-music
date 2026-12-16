# 🎸 Guitarra Music

Pegas el link de una canción de YouTube y el programa **la escucha**, saca la **letra** y los
**acordes de guitarra** (cifrado americano: C, Dm, G…) y te entrega un **PDF** con los acordes
encima de cada palabra, más los diagramas de cómo se toca cada acorde.

Funciona en **PC (Windows, Mac, Linux)** y se usa también desde el **celular** (Android o iPhone)
a través del navegador.

## ¿Qué hace?

1. Descarga solo el audio del video de YouTube (o usa un archivo mp3/m4a/wav que subas).
2. Escucha la armonía y detecta los acordes mayores, menores y de **séptima** (7, maj7, m7)
   y la tonalidad.
3. Escucha la letra con reconocimiento de voz (Whisper), palabra por palabra y con tiempos.
4. Busca la **letra exacta y sincronizada** en [LRCLIB](https://lrclib.net) (base de datos libre
   de letras) y la calza con el audio, aunque el video tenga segundos extra al inicio. Si no la
   encuentra, usa la letra que escuchó.
5. Pone cada acorde sobre la sílaba en que cambia, prefiriendo los acordes propios de la
   tonalidad, y resume las partes instrumentales repetidas (`| Am G Dm Am | x4`).
6. Si la canción tiene muchos acordes con cejilla, sugiere dónde poner el **capo** para usar
   formas fáciles (G, C, D, Em, Am…).
7. Genera el PDF: letra, acordes, tono, tempo y diagramas de los acordes.

También puedes **transponer** la canción, elegir el idioma, usar cifrado latino (Do, Re, Mi)
o pedir solo los acordes.

## Instalación en Windows (la más fácil) 🖱️

1. Descarga **`Instalar_Guitarra_Music.exe`** desde la sección
   **[Releases](../../releases/tag/instalador)** del proyecto.
2. Ábrelo con doble clic. Si aparece *"Windows protegió su PC"*, toca **Más información →
   Ejecutar de todas formas** (pasa con todos los programas nuevos que no son de una gran
   empresa).
3. Toca **Siguiente** hasta terminar. Se crea el ícono **Guitarra Music** 🎸 en el escritorio.

No necesitas instalar Python ni nada más: todo va incluido. Para desinstalar: *Configuración →
Aplicaciones → Guitarra Music → Desinstalar*.

El instalador se fabrica solo en GitHub cada vez que el programa se actualiza; para tener la
última versión, descárgalo de nuevo e instálalo encima.

## Instalación en Mac o Linux (o Windows sin instalador)

1. Descarga este proyecto: botón verde **Code → Download ZIP** y descomprímelo.
2. Abre el programa:

| Sistema | Qué hacer |
|---|---|
| **Windows** | Doble clic en `Abrir_Guitarra_Windows.bat` |
| **Mac** | Doble clic en `Abrir_Guitarra_Mac.command` (si Mac lo bloquea: clic derecho → Abrir) |
| **Linux** | Ejecuta `./abrir_guitarra.sh` |

La **primera vez** instala todo solo (unos minutos; necesita internet y Python 3.10 a 3.13;
en Mac instálalo desde [python.org](https://www.python.org/downloads/)).

## Al usarlo

La primera canción tarda más porque se descarga el reconocedor de voz. Se abre el navegador
con la aplicación; **no cierres la ventana negra** mientras la uses (ahí también aparece la
dirección para el celular).

## Velocidad ⚡

- **Letra de internet = atajo:** cuando encuentra la letra en LRCLIB, el programa solo escucha
  un trozo de la canción con el modelo rápido para calzarla, en vez de la canción entera.
- **Acordes y letra se analizan al mismo tiempo.**
- **Memoria:** cada canción analizada se guarda (en la carpeta `.guitarra_music` de tu usuario).
  Si la vuelves a pedir, sale al instante.
- **Cambios instantáneos:** en el resultado puedes subir o bajar el tono, activar la cejilla o
  cambiar a cifrado latino, y el PDF se rehace en un segundo sin volver a escuchar la canción.
- **Tarjeta gráfica NVIDIA (opcional):** si tu PC tiene una, ejecuta una vez
  *Activar tarjeta NVIDIA* (menú Inicio, si usaste el instalador) o `Activar_GPU_NVIDIA.bat` (descarga ~1,5 GB). La letra sale varias veces más rápido. Si algo
  falla, el programa vuelve solo al procesador.
- Para canciones sin letra en internet, la opción **Precisión de la letra → Rápida** acelera mucho.

## Usarlo desde el celular 📱

1. Abre el programa en tu PC como se explica arriba.
2. En la ventana negra aparecerá una dirección como:
   ```
   En tu celular (misma red Wi-Fi):  http://192.168.1.25:8765
   ```
3. Con el celular conectado **al mismo Wi-Fi**, abre esa dirección en Chrome o Safari.
4. Opcional: menú del navegador → **"Agregar a la pantalla de inicio"** para tenerlo como app.

Desde el celular puedes pegar el link de YouTube (botón *Compartir → Copiar link* en la app de
YouTube) o subir un audio del teléfono, y descargar el PDF directo al celular.

> Si Windows pregunta si permitir el acceso a la red, elige **Permitir** (redes privadas);
> si no, el celular no podrá conectarse.

¿Lo quieres en el celular sin depender del PC? Ver *Usarlo en la nube* más abajo.

## Uso desde la línea de comandos (opcional)

```bash
python -m guitarra "https://youtu.be/XXXXXXXX" -o mis_canciones
```

Opciones: `-i es` (idioma), `-m base|small|medium` (precisión de la letra), `-t -2`
(transponer), `--sin-cejilla`, `--latino`, `--sin-letra`, `--sin-septimas`, `--sin-internet`.

## Versión en internet (pendiente) 🌐

Está todo preparado para publicar el programa gratis en **Hugging Face Spaces**, y así usarlo
desde cualquier celular con un link y sin PC. **Todavía no está activado.** Para activarlo:

1. Crea una cuenta gratis en [huggingface.co](https://huggingface.co/join).
2. En Hugging Face: **Settings → Access Tokens → Create new token**, tipo **Write**. Cópialo.
3. En GitHub, en este proyecto: **Settings → Secrets and variables → Actions → New repository
   secret**. Nombre: `HF_TOKEN`, valor: el token copiado.
4. En GitHub: **Actions → "Subir a internet (Hugging Face Spaces)" → Run workflow**.
5. Unos 10 minutos después la app queda en `https://TU-USUARIO-guitarra-music.hf.space`.
   Desde el celular: abrir el link y **"Agregar a la pantalla de inicio"** / **"Instalar app"**.

Ojo: YouTube suele bloquear las descargas desde servidores en internet. Si pasa, se sube el
archivo de audio en vez del link. El servidor gratuito se duerme si nadie lo usa en 2 días y
tarda un minuto en despertar.

También se puede usar el `Dockerfile` en cualquier otro servidor (puerto 7860).

## Consejos y límites

- Es un programa que saca las cosas **"de oído", automáticamente**: acierta bien en canciones
  con guitarra o piano claros, y se equivoca más con mucha distorsión, percusión o
  arreglos complejos. Úsalo como base y corrige de oído lo que no suene igual.
- Detecta acordes **mayores, menores y de séptima** (C7, Cmaj7, Cm7). No detecta sus4, dim,
  aumentados ni novenas. Si ves séptimas que no suenan, desmarca *"Detectar acordes de
  séptima"* en Opciones (o usa `--sin-septimas`).
- Para la letra, la precisión **"Alta"** es mejor pero bastante más lenta en PCs sin tarjeta
  gráfica.
- Si YouTube deja de descargar, actualiza el descargador:
  `.venv\Scripts\python -m pip install -U yt-dlp` (Windows) o
  `.venv/bin/python -m pip install -U yt-dlp` (Mac/Linux).
- Para buscar la letra, el programa envía a lrclib.net **solo el nombre de la canción y su
  duración**. Si no quieres eso, desmarca *"Buscar la letra exacta en internet"*.
- Úsalo para tu práctica personal y respeta los derechos de autor de las canciones.

## Cómo está hecho

| Archivo | Función |
|---|---|
| `guitarra/descarga.py` | Descarga el audio (yt-dlp) y lo decodifica (PyAV, no requiere ffmpeg) |
| `guitarra/acordes.py` | Cromagrama + plantillas de acordes + Viterbi, séptimas, tonalidad y capo sugerido |
| `guitarra/letra.py` | Transcripción con faster-whisper y tiempos por palabra |
| `guitarra/letras_web.py` | Letra sincronizada de LRCLIB y cálculo del desfase con el audio |
| `guitarra/cancionero.py` | Alinea acordes con las palabras, transpone |
| `guitarra/pdf.py` | Genera el PDF con reportlab, incluidos los diagramas de acordes |
| `guitarra/web.py` | Aplicación web (Flask + waitress) para PC y celular |
