FROM python:3.13-slim-bookworm@sha256:a5a7017efc5969e00ae2b91c8eb0631049a569652aa4ffc4501769049ae45c72
ENV CREATOR_MODE=cloud PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 CREATOR_STUDIO_STORAGE_DIR=/data CREATOR_PRIVATE_DIR=/private-data PYTHONPATH=/app/backend OMP_NUM_THREADS=2 MKL_NUM_THREADS=2
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg libcairo2 libharfbuzz0b libfreetype6 fonts-noto-core ca-certificates libgomp1 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir "torch==2.15.0+cpu" --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir -r backend/requirements.txt \
    && pip check
COPY backend /app/backend
COPY scripts /app/scripts
RUN useradd --uid 10001 --create-home creator && mkdir -p /data /private-data /home/creator/.cache/whisper && chown -R creator:creator /data /private-data /app /home/creator
USER creator
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/api/ready')"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--limit-concurrency", "2", "--timeout-graceful-shutdown", "30"]
