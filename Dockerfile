# Guitarra Music en un servidor (Hugging Face Spaces, Render, VPS...).
FROM python:3.12-slim

# Hugging Face Spaces ejecuta el contenedor con el usuario 1000.
RUN useradd -m -u 1000 musico
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

ENV HF_HOME=/app/modelos \
    GUITARRA_CARPETA=/tmp/guitarra_music \
    GUITARRA_MEMORIA=/tmp/guitarra_music/memoria \
    PYTHONUNBUFFERED=1 \
    PORT=7860

# Modelos de voz incluidos en la imagen: el servidor arranca listo, sin descargas.
ARG PRECARGAR_MODELOS=1
RUN if [ "$PRECARGAR_MODELOS" = "1" ]; then \
      python -c "from faster_whisper import WhisperModel; [WhisperModel(m, device='cpu', compute_type='int8') for m in ('base', 'small')]"; \
    fi && mkdir -p /app/modelos && chown -R musico /app/modelos

COPY --chown=musico guitarra ./guitarra
USER musico
EXPOSE 7860
CMD ["sh", "-c", "python -m guitarra --no-abrir --puerto ${PORT}"]
