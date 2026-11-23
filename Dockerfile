# imagen de producción de criptovoto, solo flask y gunicorn, sin herramientas de documentación
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src \
    EVOTE_DATA_DIR=/app/data

WORKDIR /app

RUN pip install --no-cache-dir "flask>=3.0" "gunicorn>=22.0"

COPY src ./src
COPY scripts/seed_demo.py ./scripts/seed_demo.py
COPY Resources ./Resources
COPY deploy/entrypoint.sh /entrypoint.sh

# usuario sin privilegios, dueño de la carpeta de datos que se monta como volumen
RUN useradd --create-home --uid 1000 evote \
    && mkdir -p /app/data \
    && chown -R evote:evote /app \
    && chmod +x /entrypoint.sh

USER evote
VOLUME /app/data
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=120s --retries=3 \
    CMD python -c "import urllib.request, sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/salud', timeout=4).status == 200 else 1)"

ENTRYPOINT ["/entrypoint.sh"]
CMD ["gunicorn", "-w", "2", "-b", "0.0.0.0:8000", "evote.web.app:create_app()"]
