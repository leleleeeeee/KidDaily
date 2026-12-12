FROM python:3.14-slim

WORKDIR /app/backend

COPY backend /app/backend
COPY frontend /app/frontend

ENV PYTHONUNBUFFERED=1 \
    DATA_DIR=/data \
    FRONTEND_DIR=/app/frontend \
    PORT=8080

EXPOSE 8080
VOLUME ["/data"]

CMD ["python", "-m", "app.main"]
