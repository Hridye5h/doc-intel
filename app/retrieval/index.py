"""Per-document indices: FAISS IndexFlatIP (dense) + bm25s (lexical) (§D.7)."""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass

import bm25s
import faiss
import numpy as np

from app.retrieval.embed import embed
from app.retrieval.tokenize import tokenize
from app.storage import files

_cache: dict[str, "DocIndex"] = {}
_lock = threading.Lock()


@dataclass
class DocIndex:
    chunk_ids: list[str]
    dense: faiss.Index
    bm25: bm25s.BM25 | None
    n: int


def build_index(doc_id: str, chunks: list[dict]) -> None:
    d = files.index_dir(doc_id)
    d.mkdir(parents=True, exist_ok=True)
    texts = [c["embed_text"] for c in chunks]
    vecs = embed(texts)
    dim = vecs.shape[1] if len(vecs) else 384
    index = faiss.IndexFlatIP(dim)
    if len(vecs):
        index.add(vecs)
    faiss.write_index(index, str(d / "dense.faiss"))
    (d / "chunk_ids.json").write_text(json.dumps([c["chunk_id"] for c in chunks]), encoding="utf-8")
    tokens = [tokenize(t) or ["_empty_"] for t in texts]
    if tokens:
        bm = bm25s.BM25()
        bm.index(tokens, show_progress=False)
        bm.save(str(d / "bm25"))
    with _lock:
        _cache.pop(doc_id, None)


def load_index(doc_id: str) -> DocIndex:
    with _lock:
        if doc_id in _cache:
            return _cache[doc_id]
    d = files.index_dir(doc_id)
    chunk_ids = json.loads((d / "chunk_ids.json").read_text(encoding="utf-8"))
    dense = faiss.read_index(str(d / "dense.faiss"))
    bm = bm25s.BM25.load(str(d / "bm25")) if (d / "bm25").exists() else None
    idx = DocIndex(chunk_ids=chunk_ids, dense=dense, bm25=bm, n=len(chunk_ids))
    with _lock:
        _cache[doc_id] = idx
    return idx


def dense_search(idx: DocIndex, qvec: np.ndarray, k: int) -> list[tuple[str, float]]:
    if idx.n == 0:
        return []
    k = min(k, idx.n)
    scores, ids = idx.dense.search(qvec.reshape(1, -1).astype(np.float32), k)
    return [(idx.chunk_ids[i], float(s)) for i, s in zip(ids[0], scores[0]) if i >= 0]


def bm25_search(idx: DocIndex, query: str, k: int) -> list[tuple[str, float]]:
    if idx.bm25 is None or idx.n == 0:
        return []
    q = tokenize(query)
    if not q:
        return []
    k = min(k, idx.n)
    res, scores = idx.bm25.retrieve([q], k=k, show_progress=False)
    return [(idx.chunk_ids[int(i)], float(s)) for i, s in zip(res[0], scores[0]) if float(s) > 0]


def drop_cache(doc_id: str) -> None:
    with _lock:
        _cache.pop(doc_id, None)
