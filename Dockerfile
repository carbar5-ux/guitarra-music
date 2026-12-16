# Para usarlo en un servidor o en la nube y abrirlo desde cualquier celular.
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY guitarra ./guitarra
ENV PORT=8765 GUITARRA_CARPETA=/datos HF_HOME=/datos/modelos
VOLUME /datos
EXPOSE 8765
CMD ["sh", "-c", "python -m guitarra --no-abrir --puerto ${PORT}"]
