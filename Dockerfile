FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt \
    && adduser --disabled-password --gecos "" appuser
COPY --chown=appuser:appuser app ./app
COPY --chown=appuser:appuser migrations ./migrations
COPY --chown=appuser:appuser alembic.ini ./
COPY --chown=appuser:appuser scripts/start.sh ./scripts/start.sh
RUN sed -i 's/\r$//' scripts/start.sh && chmod +x scripts/start.sh
USER appuser
EXPOSE 8000
CMD ["sh", "scripts/start.sh"]
