"""Data access functions. All JSON columns are (de)serialized here."""

from __future__ import annotations

import json
import time
from typing import Any, Iterable

from app.storage.db import connect


def _j(v: Any) -> str:
    return json.dumps(v, ensure_ascii=False)


# ---------------------------------------------------------------- documents
def create_document(doc_id: str, filename: str, sha256: str, page_count: int) -> None:
    with connect() as c:
        c.execute("INSERT INTO documents(doc_id, filename, sha256, status, page_count, created_at) VALUES (?,?,?,?,?,?)",
                  (doc_id, filename, sha256, "queued", page_count, time.time()))


def get_document(doc_id: str) -> dict | None:
    with connect() as c:
        row = c.execute("SELECT * FROM documents WHERE doc_id=?", (doc_id,)).fetchone()
    return _doc_row(row) if row else None


def get_document_by_hash(sha256: str) -> dict | None:
    with connect() as c:
        row = c.execute("SELECT * FROM documents WHERE sha256=?", (sha256,)).fetchone()
    return _doc_row(row) if row else None


def list_documents() -> list[dict]:
    with connect() as c:
        rows = c.execute("SELECT * FROM documents ORDER BY created_at DESC").fetchall()
    return [_doc_row(r) for r in rows]


def _doc_row(row) -> dict:
    d = dict(row)
    d["warnings"] = json.loads(d.pop("warnings_json") or "[]")
    d["stats"] = json.loads(d.pop("stats_json") or "{}")
    d["outline"] = json.loads(d.pop("outline_json") or "[]")
    return d


def update_document(doc_id: str, **fields) -> None:
    mapping = {"warnings": "warnings_json", "stats": "stats_json", "outline": "outline_json"}
    cols, vals = [], []
    for k, v in fields.items():
        col = mapping.get(k, k)
        cols.append(f"{col}=?")
        vals.append(_j(v) if k in mapping else v)
    with connect() as c:
        c.execute(f"UPDATE documents SET {', '.join(cols)} WHERE doc_id=?", (*vals, doc_id))


def delete_document(doc_id: str) -> None:
    with connect() as c:
        for table in ("elements", "chunks", "mentions", "pages", "queries", "jobs"):
            c.execute(f"DELETE FROM {table} WHERE doc_id=?", (doc_id,))
        c.execute("DELETE FROM documents WHERE doc_id=?", (doc_id,))


def reset_document_content(doc_id: str) -> None:
    """Remove derived rows before (re)ingesting."""
    with connect() as c:
        for table in ("elements", "chunks", "mentions", "pages"):
            c.execute(f"DELETE FROM {table} WHERE doc_id=?", (doc_id,))


# ---------------------------------------------------------------- jobs
def create_job(job_id: str, doc_id: str, pages_total: int) -> None:
    with connect() as c:
        c.execute("INSERT INTO jobs(job_id, doc_id, status, stage, pages_total, created_at) VALUES (?,?,?,?,?,?)",
                  (job_id, doc_id, "queued", "queued", pages_total, time.time()))


def update_job(job_id: str, **fields) -> None:
    cols = ", ".join(f"{k}=?" for k in fields)
    with connect() as c:
        c.execute(f"UPDATE jobs SET {cols} WHERE job_id=?", (*fields.values(), job_id))


def latest_job(doc_id: str) -> dict | None:
    with connect() as c:
        row = c.execute("SELECT * FROM jobs WHERE doc_id=? ORDER BY created_at DESC LIMIT 1", (doc_id,)).fetchone()
    return dict(row) if row else None


def jobs_with_status(*statuses: str) -> list[dict]:
    q = ",".join("?" * len(statuses))
    with connect() as c:
        rows = c.execute(f"SELECT * FROM jobs WHERE status IN ({q})", statuses).fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------- pages
def upsert_page(doc_id: str, page: int, **fields) -> None:
    fields = {"doc_id": doc_id, "page": page, **fields}
    cols = ", ".join(fields)
    qs = ", ".join("?" * len(fields))
    upd = ", ".join(f"{k}=excluded.{k}" for k in fields if k not in ("doc_id", "page"))
    with connect() as c:
        c.execute(f"INSERT INTO pages({cols}) VALUES ({qs}) ON CONFLICT(doc_id, page) DO UPDATE SET {upd}",
                  tuple(fields.values()))


def get_pages(doc_id: str) -> list[dict]:
    with connect() as c:
        rows = c.execute("SELECT * FROM pages WHERE doc_id=? ORDER BY page", (doc_id,)).fetchall()
    return [dict(r) for r in rows]


def get_page(doc_id: str, page: int) -> dict | None:
    with connect() as c:
        row = c.execute("SELECT * FROM pages WHERE doc_id=? AND page=?", (doc_id, page)).fetchone()
    return dict(row) if row else None


# ---------------------------------------------------------------- elements
def insert_elements(elements: Iterable[dict]) -> None:
    rows = [(e["element_id"], e["doc_id"], e["page"], e["element_type"], e.get("label"),
             e.get("table_group_id"), _j(e)) for e in elements]
    with connect() as c:
        c.executemany("INSERT OR REPLACE INTO elements(element_id, doc_id, page, element_type, label, table_group_id, data_json)"
                      " VALUES (?,?,?,?,?,?,?)", rows)


def get_elements(doc_id: str, page: int | None = None, element_type: str | None = None) -> list[dict]:
    q = "SELECT data_json FROM elements WHERE doc_id=?"
    args: list = [doc_id]
    if page is not None:
        q += " AND page=?"
        args.append(page)
    if element_type:
        q += " AND element_type=?"
        args.append(element_type)
    q += " ORDER BY page, element_id"
    with connect() as c:
        rows = c.execute(q, args).fetchall()
    return [json.loads(r[0]) for r in rows]


def get_elements_by_ids(ids: Iterable[str]) -> dict[str, dict]:
    ids = list(dict.fromkeys(ids))
    if not ids:
        return {}
    out: dict[str, dict] = {}
    with connect() as c:
        for i in range(0, len(ids), 500):
            part = ids[i:i + 500]
            rows = c.execute(f"SELECT data_json FROM elements WHERE element_id IN ({','.join('?' * len(part))})", part).fetchall()
            for r in rows:
                e = json.loads(r[0])
                out[e["element_id"]] = e
    return out


# ---------------------------------------------------------------- chunks
def insert_chunks(chunks: list[dict]) -> None:
    rows = [(ch["chunk_id"], ch["doc_id"], i, ch["chunk_type"], _j(ch["pages"]), _j(ch["element_ids"]),
             ch.get("label"), ch["embed_text"], ch.get("token_count")) for i, ch in enumerate(chunks)]
    with connect() as c:
        c.executemany("INSERT OR REPLACE INTO chunks(chunk_id, doc_id, idx, chunk_type, pages_json, element_ids_json, label,"
                      " embed_text, token_count) VALUES (?,?,?,?,?,?,?,?,?)", rows)


def get_chunks(doc_id: str) -> list[dict]:
    with connect() as c:
        rows = c.execute("SELECT * FROM chunks WHERE doc_id=? ORDER BY idx", (doc_id,)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["pages"] = json.loads(d.pop("pages_json"))
        d["element_ids"] = json.loads(d.pop("element_ids_json"))
        out.append(d)
    return out


# ---------------------------------------------------------------- mentions
def insert_mentions(rows: list[tuple[str, str, str, int]]) -> None:
    with connect() as c:
        c.executemany("INSERT INTO mentions(doc_id, element_id, label, page) VALUES (?,?,?,?)", rows)


def get_mentions(doc_id: str) -> list[dict]:
    with connect() as c:
        rows = c.execute("SELECT * FROM mentions WHERE doc_id=?", (doc_id,)).fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------- queries
def insert_query(query_id: str, doc_id: str, question: str, cache_key: str, evidence_status: str,
                 response: dict, trace: dict, total_ms: float, cost_usd: float) -> None:
    with connect() as c:
        c.execute("INSERT INTO queries(query_id, doc_id, question, cache_key, evidence_status, response_json, trace_json,"
                  " total_ms, cost_usd, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                  (query_id, doc_id, question, cache_key, evidence_status, _j(response), _j(trace), total_ms, cost_usd,
                   time.time()))


def get_query(query_id: str) -> dict | None:
    with connect() as c:
        row = c.execute("SELECT * FROM queries WHERE query_id=?", (query_id,)).fetchone()
    if not row:
        return None
    d = dict(row)
    d["response"] = json.loads(d.pop("response_json") or "{}")
    d["trace"] = json.loads(d.pop("trace_json") or "{}")
    return d


def find_cached_query(cache_key: str) -> dict | None:
    with connect() as c:
        row = c.execute("SELECT query_id FROM queries WHERE cache_key=? ORDER BY created_at DESC LIMIT 1",
                        (cache_key,)).fetchone()
    return get_query(row[0]) if row else None


# ---------------------------------------------------------------- llm calls / timings
def insert_llm_call(owner_type: str, owner_id: str, call: dict) -> None:
    with connect() as c:
        c.execute("INSERT INTO llm_calls(owner_type, owner_id, model, purpose, input_tokens, cache_read_tokens,"
                  " cache_write_tokens, output_tokens, thinking_tokens, cost_usd, billed_usd, provider, latency_ms,"
                  " stop_reason, error, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                  (owner_type, owner_id, call.get("model"), call.get("purpose"), call.get("input_tokens", 0),
                   call.get("cached_tokens", 0), call.get("cache_write_tokens", 0), call.get("output_tokens", 0),
                   call.get("thinking_tokens", 0), call.get("cost_usd", 0.0), call.get("billed_usd", 0.0),
                   call.get("provider"), call.get("latency_ms"), call.get("finish_reason"), call.get("error"), time.time()))


def llm_totals(owner_type: str, owner_id: str) -> dict:
    with connect() as c:
        rows = c.execute("SELECT model, COUNT(*) n, SUM(input_tokens) i, SUM(cache_read_tokens) cr, SUM(cache_write_tokens) cw,"
                         " SUM(output_tokens) o, SUM(thinking_tokens) t, SUM(cost_usd) cost, SUM(billed_usd) billed,"
                         " SUM(CASE WHEN error IS NOT NULL THEN 1 ELSE 0 END) errs"
                         " FROM llm_calls WHERE owner_type=? AND owner_id=? GROUP BY model", (owner_type, owner_id)).fetchall()
    by_model = {r["model"]: {"calls": r["n"], "input_tokens": r["i"] or 0, "cached_tokens": r["cr"] or 0,
                             "cache_write_tokens": r["cw"] or 0, "output_tokens": r["o"] or 0,
                             "thinking_tokens": r["t"] or 0, "errors": r["errs"] or 0,
                             "cost_usd": round(r["cost"] or 0.0, 6), "billed_usd": round(r["billed"] or 0.0, 6)}
                for r in rows}
    keys = ("calls", "input_tokens", "cached_tokens", "output_tokens", "thinking_tokens", "errors")
    out = {k: sum(m[k] for m in by_model.values()) for k in keys}
    out["cost_usd"] = round(sum(m["cost_usd"] for m in by_model.values()), 6)
    out["billed_usd"] = round(sum(m["billed_usd"] for m in by_model.values()), 6)
    out["by_model"] = by_model
    return out


def quota_used(model: str, day: str) -> int:
    with connect() as c:
        r = c.execute("SELECT requests FROM llm_quota WHERE model=? AND quota_day=?", (model, day)).fetchone()
    return r["requests"] if r else 0


def quota_increment(model: str, day: str) -> int:
    with connect() as c:
        c.execute("INSERT INTO llm_quota(model, quota_day, requests) VALUES (?,?,1)"
                  " ON CONFLICT(model, quota_day) DO UPDATE SET requests = requests + 1", (model, day))
        return c.execute("SELECT requests FROM llm_quota WHERE model=? AND quota_day=?", (model, day)).fetchone()["requests"]


def quota_set(model: str, day: str, requests: int) -> None:
    with connect() as c:
        c.execute("INSERT INTO llm_quota(model, quota_day, requests) VALUES (?,?,?)"
                  " ON CONFLICT(model, quota_day) DO UPDATE SET requests = MAX(requests, excluded.requests)",
                  (model, day, requests))


def quota_totals() -> list[dict]:
    with connect() as c:
        return [dict(r) for r in c.execute("SELECT model, quota_day, requests FROM llm_quota ORDER BY quota_day, model")]


def insert_stage_timings(owner_type: str, owner_id: str, timings: list[dict]) -> None:
    if not timings:
        return
    with connect() as c:
        c.executemany("INSERT INTO stage_timings(owner_type, owner_id, stage, page, started_at, duration_ms, status, error_code)"
                      " VALUES (?,?,?,?,?,?,?,?)",
                      [(owner_type, owner_id, t["stage"], t.get("page"), t.get("started_at"), t["duration_ms"], t["status"],
                        t.get("error_code")) for t in timings])


def stage_totals(owner_type: str, owner_id: str) -> dict[str, float]:
    with connect() as c:
        rows = c.execute("SELECT stage, SUM(duration_ms) d FROM stage_timings WHERE owner_type=? AND owner_id=? GROUP BY stage",
                         (owner_type, owner_id)).fetchall()
    return {r["stage"]: round(r["d"], 1) for r in rows}


def stage_failures(owner_type: str, owner_id: str) -> list[dict]:
    with connect() as c:
        rows = c.execute("SELECT stage, page, error_code FROM stage_timings WHERE owner_type=? AND owner_id=? AND status='error'",
                         (owner_type, owner_id)).fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------- enrichment cache
def get_enrichment_cache(key: str) -> dict | None:
    with connect() as c:
        row = c.execute("SELECT data_json FROM enrichment_cache WHERE cache_key=?", (key,)).fetchone()
    return json.loads(row[0]) if row else None


def backfill_enrichment_origins(window_s: float = 300.0) -> int:
    """Give cache entries written before origins were recorded the enrichment call logged just before them.

    Each entry is written right after its call is logged, so the latest unused `enrich` call in the preceding window
    is the one that produced it. Returns how many entries were filled.
    """
    with connect() as c:
        rows = c.execute("SELECT cache_key, data_json, created_at FROM enrichment_cache ORDER BY created_at").fetchall()
        todo = [(k, json.loads(d), t) for k, d, t in rows if "_origin" not in json.loads(d)]
        if not todo:
            return 0
        calls = c.execute("SELECT id, model, input_tokens, output_tokens, thinking_tokens, cost_usd, created_at "
                          "FROM llm_calls WHERE purpose='enrich' AND (error IS NULL OR error='') ORDER BY created_at"
                          ).fetchall()
        used: set[int] = set()
        filled = 0
        for key, data, t in todo:
            best = None
            for row in calls:
                if row[0] in used or row[6] > t + 1.0 or row[6] < t - window_s:
                    continue
                if best is None or row[6] > best[6]:
                    best = row
            if best is None:
                continue
            used.add(best[0])
            data["_origin"] = {"model": best[1], "input_tokens": best[2], "output_tokens": best[3],
                               "thinking_tokens": best[4], "cost_usd": best[5], "calls": 1,
                               "source": "llm_calls history (matched by time)"}
            c.execute("UPDATE enrichment_cache SET data_json=? WHERE cache_key=?", (_j(data), key))
            filled += 1
    return filled


def put_enrichment_cache(key: str, data: dict) -> None:
    with connect() as c:
        c.execute("INSERT OR REPLACE INTO enrichment_cache(cache_key, data_json, created_at) VALUES (?,?,?)",
                  (key, _j(data), time.time()))
