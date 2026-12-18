"""Local dense embeddings with fastembed (ONNX, CPU). Models are cached under models_cache/."""

from __future__ import annotations

import os
import threading

os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

import numpy as np

from app.config import PROJECT_ROOT, get_settings

_lock = threading.Lock()
_model = None
_reranker = None
CACHE_DIR = PROJECT_ROOT / "models_cache"


def get_embedder():
    global _model
    with _lock:
        if _model is None:
            from fastembed import TextEmbedding

            _model = TextEmbedding(model_name=get_settings().embedding_model, cache_dir=str(CACHE_DIR))
    return _model


def embed(texts: list[str], batch_size: int = 64) -> np.ndarray:
    if not texts:
        return np.zeros((0, 384), dtype=np.float32)
    vecs = np.array(list(get_embedder().embed(texts, batch_size=batch_size)), dtype=np.float32)
    norms = np.linalg.norm(vecs, axis=1, keepdims=True)
    return vecs / np.maximum(norms, 1e-9)


def embed_query(text: str) -> np.ndarray:
    model = get_embedder()
    # bge models recommend an instruction prefix for queries
    vec = np.array(list(model.query_embed([text])), dtype=np.float32)[0]
    return vec / max(float(np.linalg.norm(vec)), 1e-9)


def get_reranker():
    global _reranker
    with _lock:
        if _reranker is None:
            from fastembed.rerank.cross_encoder import TextCrossEncoder

            _reranker = TextCrossEncoder(model_name=get_settings().reranker_model, cache_dir=str(CACHE_DIR))
    return _reranker
