FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src

WORKDIR /app

COPY pyproject.toml ./
COPY src/adcs/ ./src/adcs/
COPY deployment/demo-files/ ./demo-files/

RUN pip install --no-cache-dir . \
    && mkdir -p /var/lib/adcs /srv/adcs/protected \
    && chown -R 10001:10001 /var/lib/adcs /srv/adcs

USER 10001:10001

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"]

CMD ["uvicorn", "adcs.api.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-proxy-headers"]
