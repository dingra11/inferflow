FROM python:3.11-slim-bookworm
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends nginx openssl curl && rm -rf /var/lib/apt/lists/*
COPY requirements*.txt ./
ARG REAL_MODEL=0
RUN if [ "$REAL_MODEL" = 1 ]; then pip install --no-cache-dir -r requirements-model.txt; else pip install --no-cache-dir -r requirements.txt; fi
COPY worker.py gateway.py ./
COPY backend ./backend
COPY frontend ./frontend
COPY render_start.sh render_nginx.conf.template ./
EXPOSE 10000
CMD ["bash", "/app/render_start.sh"]
