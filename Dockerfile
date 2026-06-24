FROM python:3.12-slim

WORKDIR /app

# Install dependencies first for better layer caching.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .
COPY templates ./templates

# SQLite database lives here; mount a volume to persist it.
VOLUME ["/data"]
ENV CHORETRACKER_DB=/data/choretracker.db

EXPOSE 5000

# Run with gunicorn in production. One worker keeps the SQLite access simple.
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "1", "app:app"]
