FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 CREATOR_STUDIO_STORAGE_DIR=/data PYTHONPATH=/app/backend
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg libcairo2 libharfbuzz0b libfreetype6 fonts-noto-core ca-certificates libgomp1 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend /app/backend
RUN useradd --uid 10001 --create-home creator && mkdir -p /data /private-data && chown -R creator:creator /data /private-data /app
USER creator
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/api/health')"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
