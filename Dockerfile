FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# System deps (build tools for some wheels)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

ARG REQUIREMENTS=requirements-lite.txt

COPY ${REQUIREMENTS} /app/requirements.txt
RUN pip install --upgrade pip \
    && pip install -r /app/requirements.txt

COPY . /app

# Persistent data (SQLite DB, uploads, avatars, cache). Mount a volume here in production.
VOLUME ["/app/data"]

ENV SMARTSTUDENT_DB=/app/data/smartstudent.db \
    SMARTSTUDENT_SECURE_COOKIES=1 \
    SMARTSTUDENT_ENABLE_SEMANTIC=false \
    SMARTSTUDENT_LOCAL_CHAT=off \
    SMARTSTUDENT_GENERATOR=extractive

EXPOSE 8000

CMD ["sh", "-c", "python -m uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000}"]