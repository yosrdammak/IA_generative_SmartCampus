FROM python:3.11-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends fonts-liberation && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir --retries 10 --timeout 120 -r requirements.txt
COPY . .
EXPOSE 8000
# Le modèle vocal est téléchargé en arrière-plan s'il manque : le serveur démarre sans l'attendre.
CMD ["sh", "-c", "alembic upgrade head && { python -m app.speech & exec uvicorn app.main:app --host 0.0.0.0 --port 8000; }"]
