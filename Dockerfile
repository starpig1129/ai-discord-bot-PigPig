FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIGPIG_DOCKER=1 \
    CHROME_BIN=/usr/bin/chromium \
    CHROMEDRIVER_PATH=/usr/bin/chromedriver \
    CONFIG_ROOT=/app/configs

# ffmpeg/opus: music; chromium: Selenium scrapers; libgl1/libglib: opencv
RUN apt-get update && apt-get install -y --no-install-recommends \
        ffmpeg libopus0 chromium chromium-driver libgl1 libglib2.0-0 \
        build-essential git curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# torch/torchvision/torchaudio and mkdocs are not used at runtime; drop them.
# Build with --build-arg INSTALL_TORCH=1 if you use embedding_provider: huggingface.
ARG INSTALL_TORCH=0
COPY requirements.txt .
RUN if [ "$INSTALL_TORCH" = "1" ]; then grep -viE '^(mkdocs)' requirements.txt > r.txt; \
    else grep -viE '^(torch|torchaudio|torchvision|mkdocs)' requirements.txt > r.txt; fi \
    && pip install -r r.txt && rm r.txt \
    && apt-get purge -y build-essential && apt-get autoremove -y

COPY . .
# Default configs; the real ones live in the mounted /app/configs volume.
RUN mkdir -p /app/data /app/configs /app/logs /app/temp

VOLUME ["/app/data", "/app/configs", "/app/logs"]
EXPOSE 8000

# Any HTTP answer from the dashboard counts as healthy (curl only fails on connect errors).
HEALTHCHECK --interval=60s --timeout=10s --start-period=120s --retries=3 \
    CMD curl -s -o /dev/null http://127.0.0.1:8000/

ENTRYPOINT ["/app/docker/entrypoint.sh"]
CMD ["python", "main.py"]
