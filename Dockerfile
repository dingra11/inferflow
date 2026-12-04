FROM python:3.11-slim
WORKDIR /app
COPY requirements*.txt ./
ARG REAL_MODEL=0
RUN if [ "$REAL_MODEL" = 1 ]; then pip install --no-cache-dir -r requirements-model.txt; else pip install --no-cache-dir -r requirements.txt; fi
COPY worker.py gateway.py ./

COPY backend ./backend
COPY frontend ./frontend
