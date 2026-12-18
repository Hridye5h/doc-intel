"""POST /v1/documents/{doc_id}/query and GET /v1/queries/{query_id} (§F.3)."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, Query
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from app.config import get_settings
from app.errors import AppError
from app.qa.answer import answer_question, format_text
from app.storage import repo

router = APIRouter()


class QueryOptions(BaseModel):
    max_pages: int | None = Field(default=None, ge=1, le=8)
    use_cache: bool = True
    allow_escalation: bool = True
    include_debug: bool = False
    answer_model: str | None = Field(default=None, description="Override the answer model (must be an allowed model)")


class QueryRequest(BaseModel):
    question: str
    options: QueryOptions = QueryOptions()


@router.post("/documents/{doc_id}/query")
async def query_document(doc_id: str, req: QueryRequest, format: str = Query("json", pattern="^(json|text)$")):
    s = get_settings()
    opts = req.options.model_dump()
    try:
        resp = await asyncio.wait_for(asyncio.to_thread(answer_question, doc_id, req.question, opts),
                                      timeout=s.query_deadline_s + 15)
    except asyncio.TimeoutError as exc:
        raise AppError("MODEL_TIMEOUT", "The query deadline was exceeded.", 504) from exc
    if opts.get("include_debug"):
        q = repo.get_query(resp["query_id"])
        resp = {**resp, "debug": q["trace"] if q else None}
    if format == "text":
        return PlainTextResponse(format_text(resp))
    return resp


@router.get("/queries/{query_id}")
async def get_query(query_id: str):
    q = repo.get_query(query_id)
    if not q:
        raise AppError("QUERY_NOT_FOUND", f"No query with id {query_id}.", 404)
    return {"query_id": query_id, "doc_id": q["doc_id"], "question": q["question"], "response": q["response"],
            "trace": q["trace"], "total_ms": q["total_ms"], "cost_usd": q["cost_usd"]}
