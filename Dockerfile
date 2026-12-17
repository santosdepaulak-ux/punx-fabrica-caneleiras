# Painel PUNX FIGHT — site com login e dados compartilhados no SQLite.
FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FABRICA_DATA=/data \
    PORT=8501

COPY web/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY web/ /app/

RUN mkdir -p /data

EXPOSE 8501

CMD ["sh", "-c", "python -m uvicorn app:app --host 0.0.0.0 --port ${PORT}"]
