CREATE TABLE IF NOT EXISTS documents (
    doc_id TEXT PRIMARY KEY,
    filename TEXT,
    sha256 TEXT UNIQUE,
    status TEXT NOT NULL,              -- queued | running | ready | ready_with_warnings | failed
    page_count INTEGER,
    created_at REAL NOT NULL,
    ready_at REAL,
    error_code TEXT,
    error_message TEXT,
    warnings_json TEXT DEFAULT '[]',
    stats_json TEXT DEFAULT '{}',
    outline_json TEXT DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS jobs (
    job_id TEXT PRIMARY KEY,
    doc_id TEXT NOT NULL,
    status TEXT NOT NULL,
    stage TEXT,
    pages_done INTEGER DEFAULT 0,
    pages_total INTEGER DEFAULT 0,
    created_at REAL NOT NULL,
    started_at REAL,
    finished_at REAL,
    error_code TEXT,
    error_message TEXT
);

CREATE TABLE IF NOT EXISTS pages (
    doc_id TEXT NOT NULL,
    page INTEGER NOT NULL,
    page_label TEXT,
    width_pt REAL,
    height_pt REAL,
    rotation INTEGER,
    kind TEXT,                          -- digital | scanned | empty | failed
    ocr_quality TEXT,
    enrichment_status TEXT,             -- none | ok | failed | skipped
    summary TEXT,
    page_type TEXT,
    png_w INTEGER,
    png_h INTEGER,
    error TEXT,
    PRIMARY KEY (doc_id, page)
);

CREATE TABLE IF NOT EXISTS elements (
    element_id TEXT PRIMARY KEY,
    doc_id TEXT NOT NULL,
    page INTEGER NOT NULL,
    element_type TEXT NOT NULL,
    label TEXT,
    table_group_id TEXT,
    data_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_elements_doc_page ON elements(doc_id, page);

CREATE TABLE IF NOT EXISTS chunks (
    chunk_id TEXT PRIMARY KEY,
    doc_id TEXT NOT NULL,
    idx INTEGER NOT NULL,
    chunk_type TEXT NOT NULL,
    pages_json TEXT NOT NULL,
    element_ids_json TEXT NOT NULL,
    label TEXT,
    embed_text TEXT NOT NULL,
    token_count INTEGER
);
CREATE INDEX IF NOT EXISTS idx_chunks_doc ON chunks(doc_id, idx);

CREATE TABLE IF NOT EXISTS mentions (
    doc_id TEXT NOT NULL,
    element_id TEXT NOT NULL,
    label TEXT NOT NULL,
    page INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_mentions_doc ON mentions(doc_id);

CREATE TABLE IF NOT EXISTS queries (
    query_id TEXT PRIMARY KEY,
    doc_id TEXT NOT NULL,
    question TEXT NOT NULL,
    cache_key TEXT,
    evidence_status TEXT,
    response_json TEXT,
    trace_json TEXT,
    total_ms REAL,
    cost_usd REAL,
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_queries_cache ON queries(cache_key);

CREATE TABLE IF NOT EXISTS llm_calls (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_type TEXT,
    owner_id TEXT,
    model TEXT,
    purpose TEXT,
    input_tokens INTEGER DEFAULT 0,
    cache_read_tokens INTEGER DEFAULT 0,
    cache_write_tokens INTEGER DEFAULT 0,
    output_tokens INTEGER DEFAULT 0,
    thinking_tokens INTEGER DEFAULT 0,
    cost_usd REAL DEFAULT 0,
    billed_usd REAL DEFAULT 0,
    provider TEXT,
    latency_ms REAL,
    stop_reason TEXT,
    error TEXT,
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_llm_owner ON llm_calls(owner_type, owner_id);

CREATE TABLE IF NOT EXISTS stage_timings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_type TEXT,
    owner_id TEXT,
    stage TEXT,
    page INTEGER,
    started_at REAL,
    duration_ms REAL,
    status TEXT,
    error_code TEXT
);
CREATE INDEX IF NOT EXISTS idx_stage_owner ON stage_timings(owner_type, owner_id);

CREATE TABLE IF NOT EXISTS enrichment_cache (
    cache_key TEXT PRIMARY KEY,
    data_json TEXT NOT NULL,
    created_at REAL NOT NULL
);

-- Daily request counts per model, keyed on the provider's quota day (midnight Pacific for Gemini).
CREATE TABLE IF NOT EXISTS llm_quota (
    model TEXT NOT NULL,
    quota_day TEXT NOT NULL,
    requests INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (model, quota_day)
);
