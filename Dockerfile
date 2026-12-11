FROM python:3.12-slim

WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg nodejs fonts-dejavu-core curl && \
    rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY clipforge ./clipforge
COPY prompts ./prompts
COPY alembic ./alembic
COPY alembic.ini config.example.yaml pyproject.toml ./

ENV PYTHONUNBUFFERED=1
EXPOSE 8800
CMD ["sh", "-c", "alembic upgrade head && uvicorn clipforge.server:app --host 0.0.0.0 --port 8800"]
