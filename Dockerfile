# Multimodal Document Intelligence Engine: CPU-only image.
#   docker build -t doc-intel .
#   docker run --rm -p 8000:8000 --env-file .env -v doc-intel-data:/app/data doc-intel
# The same image runs on Hugging Face Spaces (Docker SDK, app_port 8000): see README "Deploying".
FROM python:3.11-slim

# RapidOCR uses OpenCV, which needs these shared libraries
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:0.14 /uv /usr/local/bin/uv

# Run as a non-root user with UID 1000 (required by Hugging Face Spaces, good practice elsewhere)
RUN useradd --create-home --uid 1000 user
WORKDIR /app
ENV UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 PYTHONUNBUFFERED=1 HOME=/home/user PATH="/app/.venv/bin:$PATH"
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project

COPY app ./app
COPY config ./config
# Download the local models at build time so the first upload does not wait for them (3 retries)
RUN python -m app.prefetch_models

# The app writes its database, uploads and indexes under /app/data
RUN mkdir -p /app/data && chown -R user:user /app
USER user

EXPOSE 8000
VOLUME ["/app/data"]
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
