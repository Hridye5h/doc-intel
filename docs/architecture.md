# Architecture

The engine is a **hybrid** of parsing and vision. Every page is parsed into typed elements with bounding boxes (text blocks, table cells, figure regions, OCR lines). Pages that a parser cannot read well (charts, diagrams, scans, tables) also get one vision-model call at ingestion that turns them into searchable text. At query time the answer model sees the **page images** and a **numbered list of the extracted elements**, and must cite elements by ID. The server, not the model, maps those IDs to page numbers and bounding boxes, and deterministic code checks every cited quote and number before the answer is called `sufficient`.

```mermaid
flowchart TB
    client["Client / eval runner"]

    subgraph api["FastAPI service"]
        up["POST /v1/documents"]
        st["GET /v1/documents/:id (+ pages, elements, page image with highlights)"]
        qy["POST /v1/documents/:id/query"]
        qg["GET /v1/queries/:id (stored answer + trace)"]
        sys["GET /health, /metrics"]
    end

    subgraph ingest["Ingestion job (one document at a time; enrichment calls in a pool of 4)"]
        val["Validate: magic bytes, size, open, encryption, page count, SHA-256 dedup"]
        render["Render page PNG (PyMuPDF)"]
        textl["Text layer: words, blocks, fonts"]
        cls{"Scanned or bad text layer?"}
        ocr["RapidOCR line boxes (ONNX, CPU)"]
        layout["Layout: columns, reading order, headers/footers, headings, sidebars"]
        inj["Injection check: text addressed to an AI is flagged (hidden if tiny font)"]
        tables["Tables: find_tables grid, merged cells, header paths, units"]
        figs["Figure regions: embedded images + vector-drawing clusters, captions"]
        enrich["Page enrichment, only pages that need it: chart data, diagram nodes/edges, scanned transcription, page summary"]
        docpass["Document passes: cross-page table stitching, label + mention index, outline"]
        chunk["Chunks: text, table, table row, figure, page summary"]
        embed["Dense: bge-small (fastembed, ONNX)"]
        bm25["BM25 (bm25s)"]
    end

    subgraph store["Storage"]
        fs[("data/docs/doc_id: original PDF, page PNGs, figure crops, enrichment JSON")]
        db[("SQLite: documents, jobs, pages, elements, chunks, queries, llm_calls, stage_timings, quota")]
        vs[("FAISS IndexFlatIP per document")]
    end

    subgraph qa["Query pipeline"]
        analyze["Query analysis (regex): types, page/label refs, periods, sub-queries, underspecified?"]
        retrieve["Hybrid retrieval per (sub-)query: BM25 + dense, RRF, label/page direct hits"]
        gate{"Any relevant evidence?"}
        select["Page selection (4, or 6 for cross-page) + expansion: table groups, mentioned figures, neighbours"]
        ctx["Context: page images + numbered element list + document outline"]
        llm["Answer model, structured JSON: answer, evidence IDs + quotes, calculation, ambiguity"]
        calc["Safe calculator (Python AST) recomputes every number"]
        verify{"Grounding verified? (IDs exist, quotes found, numbers present)"}
        repair["One repair round with the failures listed"]
        status["Status policy: sufficient / partial / insufficient, clarification"]
        bbox["Evidence to boxes: quote search, table cells, OCR lines, figure regions"]
        resp["Answer contract JSON (+ ?format=text)"]
    end

    obs["Observability: structlog JSON, per-stage timings, llm_calls with tokens + cost, Prometheus /metrics"]

    client --> up --> val --> render
    val --> fs
    render --> textl --> cls
    cls -- yes --> ocr --> layout
    cls -- no --> layout
    layout --> inj --> tables --> figs --> enrich --> docpass --> chunk
    chunk --> embed --> vs
    chunk --> bm25 --> fs
    chunk --> db
    render --> fs
    enrich --> fs

    client --> st --> db
    client --> qg --> db
    client --> qy --> analyze --> retrieve --> gate
    gate -- no --> status
    gate -- yes --> select --> ctx --> llm --> calc --> verify
    retrieve -. reads .-> vs
    retrieve -. reads .-> db
    ctx -. reads .-> fs
    verify -- no --> repair --> llm
    verify -- yes --> status
    status --> bbox --> resp --> client

    ingest -. timings, tokens, cost .-> obs
    qa -. timings, tokens, cost .-> obs
    obs -.-> db
    sys -.-> obs
```

## Modules

| Area | Module | What it does |
|---|---|---|
| API | `app/api/documents.py`, `query.py`, `system.py` | Upload (sync with `?wait=true` or background job), status, pages, elements, highlighted page images, query, stored queries, health, metrics |
| Ingestion | `validate.py` | Magic bytes, size and page limits, encryption and passwords, corrupt and empty files |
| | `text_layer.py`, `ocr.py`, `layout.py` | Words and blocks with fonts; RapidOCR for scanned pages; columns, reading order, repeated headers and footers, headings, sidebars |
| | `tables.py` | `find_tables` grids, header-row detection, row and column spans, column header paths ("FY24 / H1"), cell boxes |
| | `figures.py` | Embedded images and clusters of vector drawings as figure regions; caption matching |
| | `enrich.py`, `enrich_plan.py` | One vision call per page that needs it; cached by page-image hash; quota-aware |
| | `assemble_extras.py` | Table, chart, diagram and figure elements; cross-page table stitching; table-row and figure chunks |
| | `injection.py` | Flags text that reads like instructions to an AI assistant |
| Retrieval | `app/retrieval/` | Chunk embeddings (bge-small), BM25, reciprocal-rank fusion, page selection and expansion |
| Answering | `app/qa/analyze.py` | Regex query analysis and sub-queries (an LLM analysis exists but is off to save quota) |
| | `context.py` | Page images plus the numbered element list sent to the model |
| | `answer.py` | The answer loop: model call, calculator, verification, repair, status, caching, traces |
| | `calculator.py`, `verify.py`, `status.py`, `evidence.py` | Arithmetic, grounding checks, the status and ambiguity policy, evidence-to-box mapping |
| Models | `app/llm/` | One structured-output interface; Gemini (default) and Claude providers; rate limiting and daily quota; cost from `config/pricing.yaml` |
| Storage | `app/storage/` | SQLite and per-document files |
| Observability | `app/observability/` | JSON logs, stage timings, Prometheus metrics |

## How grounding works

1. Every element the model can cite has an ID (`e_…`) and is listed with its page, type and text. Tables are listed cell by cell with their header paths, so a cell can be cited on its own page even when the table continues across pages.
2. The model returns evidence as `{element_id, quote}` pairs and, for arithmetic, the operands it used. It never returns coordinates.
3. The server checks that each ID was in the context, that each quote appears in that element (fuzzy match for OCR text), and that every number in the answer appears in the evidence or comes out of the calculator.
4. A failed check triggers one repair round that tells the model exactly what failed. If it still fails, the answer is returned as `partial` or `insufficient`, never as `sufficient`.
5. Boxes come from the element: the quote's own position inside a text block (`search_for`), the table cell, the OCR line, or the figure region. A figure or table that only the vision model found (no parser region) gets the box the model estimated, marked `bbox_source: vlm_estimate`; chart values read off an image are approximate and say so.

## Free-tier design

On the Gemini free tier the answer model allows 20 requests a day, so the pipeline spends at most about 1.2 calls per question: query analysis is regex-only, there is a single repair round, and the extra-pages round and model escalation are off by default. Answers are cached per (document, question, model, pipeline version), and page enrichments per page-image hash, so repeated questions and re-uploads cost nothing. A local counter mirrors Google's daily quota and fails fast with HTTP 429 `QUOTA_EXHAUSTED` and the reset time.
