FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

COPY alembic.ini .
COPY alembic ./alembic
COPY app ./app
COPY scripts ./scripts

RUN useradd --create-home --shell /bin/bash appuser \
    && mkdir -p /app/generated_tickets \
    && chown appuser:appuser /app/generated_tickets
USER appuser

EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && if [ \"${SEED_DEMO_EVENTS:-false}\" = \"true\" ]; then python -m scripts.seed_events; fi && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
