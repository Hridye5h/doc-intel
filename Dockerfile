# Multimodal Document Intelligence Engine: CPU-only image.
#   docker build -t doc-intel .
#   docker run --rm -p 8000:8000 --env-file .env -v doc-intel-data:/app/data doc-intel
FROM python:3.11-slim

# RapidOCR uses OpenCV, which needs these shared libraries
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:0.14 /uv /usr/local/bin/uv

WORKDIR /app
ENV UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 PYTHONUNBUFFERED=1
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project

COPY app ./app
COPY config ./config
# Download the local embedding model at build time so the first upload does not wait for it
RUN uv run --no-dev python -c "from app.retrieval.embed import get_embedder; get_embedder()" || true

EXPOSE 8000
VOLUME ["/app/data"]
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"
CMD ["uv", "run", "--no-dev", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
