# Django API, served by gunicorn exactly as on Render (see render.yaml).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN useradd --create-home --uid 10001 app
USER app

EXPOSE 8000

# One worker on purpose: the cache is in memory (LocMemCache) and must be shared by every request.
# Threads still let it serve several requests while it waits on TomTom and Open-Meteo.
CMD ["sh", "-c", "exec gunicorn config.wsgi --workers 1 --threads 4 --timeout 60 --bind 0.0.0.0:${PORT}"]
