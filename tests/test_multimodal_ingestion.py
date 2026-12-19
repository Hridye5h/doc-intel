"""M4: tables, figure regions, page enrichment, stitching and chunks, with a fake enrichment model (no network)."""

import re

import pytest

from app.llm.client import set_llm
from app.models.llm import DataTable, DiagramEdge, DiagramGraph, PageEnrichment, VisualElement
from app.storage import repo
from tests.fake_llm import FakeLLM


def _visual(region_id, kind, label=None, data=None, diagram=None, cont_next=False, box=None):
    return VisualElement(region_id=region_id, box=box, kind=kind, label=label, title=None, description=f"a {kind}",
                         axes={"x": "Quarter", "y": "Revenue (INR lakhs)"} if kind == "bar_chart" else None,
                         legend=[], data=data, diagram=diagram, continues_previous_page=False,
                         continues_next_page=cont_next)


def enrich_responder(purpose, fmt, content):
    assert purpose == "enrich" and fmt is PageEnrichment
    text = "\n".join(b["text"] for b in content if b.get("type") == "text")
    regions = re.findall(r"- (R\d+): box", text)
    kind = re.search(r'kind="(\w+)"', text).group(1)
    visuals = []
    for r in regions:
        if "Figure 3" in text:
            visuals.append(_visual(r, "bar_chart", "Figure 3",
                                   DataTable(columns=["Quarter", "Revenue"], rows=[["Q1", "18"], ["Q4", "24"]],
                                             values_are="labelled")))
        elif "Figure 4" in text:
            visuals.append(_visual(r, "diagram", "Figure 4", diagram=DiagramGraph(
                nodes=["QC Lab", "Plant A"], edges=[DiagramEdge(source="QC Lab", target="Plant A", label="feedback")])))
        else:
            visuals.append(_visual(r, "line_chart"))
    return PageEnrichment(page_summary=f"summary of a {kind} page", page_type="mixed",
                          reading_order_text="Net profit for FY25 was INR 9.6 lakhs (₹ 9,60,000)." if kind == "scanned" else None,
                          visual_elements=visuals)


@pytest.fixture
def acme(client, tmp_path):
    from eval.make_synthetic_pdf import build

    pdf = build(tmp_path / "acme.pdf").read_bytes()
    fake = FakeLLM(enrich_responder)
    set_llm(fake)
    try:
        r = client.post("/v1/documents?wait=true", files={"file": ("acme.pdf", pdf, "application/pdf")})
        assert r.status_code in (200, 201), r.text
        yield r.json()["doc_id"], fake, pdf
    finally:
        set_llm(None)


def test_only_visual_table_and_scanned_pages_are_enriched(acme):
    doc_id, fake, _ = acme
    sent = sorted(int(re.search(r'<page n="(\d+)"', c["content"][0]["text"]).group(1)) for c in fake.calls)
    assert sent == [3, 4, 5, 6, 7, 8, 9, 10]          # pages 1 and 2 are plain text: no call
    pages = {p["page"]: p for p in repo.get_pages(doc_id)}
    assert pages[1]["enrichment_status"] == "skipped" and pages[7]["enrichment_status"] == "ok"


def test_cross_page_table_is_stitched_with_merged_header(acme):
    doc_id, _, _ = acme
    tables = repo.get_elements(doc_id, element_type="table")
    t1 = next(t for t in tables if t["label"] == "Table 1")
    assert [r["page"] for r in t1["regions"]] == [4, 5] and t1["table_group_id"]
    assert t1["units"] == "INR lakhs"
    c = t1["content"]
    assert c["column_paths"] == ["Region", "FY24 / H1", "FY24 / H2", "FY25 / H1", "FY25 / H2"]
    assert c["grid"][-1] == ["Total", "35.7", "38.4", "39.0", "43.5"] and c["row_pages"][-1] == 5
    total_cell = next(x for x in c["cells"] if x["r"] == len(c["grid"]) - 1 and x["c"] == 3)
    assert total_cell["page"] == 5 and total_cell["bbox"]
    assert not [t for t in tables if t["page"] == 5]   # the page-5 part was merged into Table 1
    t2 = next(t for t in tables if t["label"] == "Table 2")
    ops = next(x for x in t2["content"]["cells"] if x["text"] == "Operations")
    assert ops["rowspan"] == 2


def test_figures_charts_diagrams_and_chunks(acme):
    doc_id, _, _ = acme
    chart = next(e for e in repo.get_elements(doc_id, page=7) if e["element_type"] == "chart")
    assert chart["label"] == "Figure 3" and chart["bbox_source"] == "pdf_image"
    assert "Q4 24" in chart["text"] and chart["units"] == "INR lakhs"
    diagram = next(e for e in repo.get_elements(doc_id, page=8) if e["element_type"] == "diagram")
    assert "QC Lab→Plant A (feedback)" in diagram["text"]
    chunks = repo.get_chunks(doc_id)
    types = {c["chunk_type"] for c in chunks}
    assert {"text", "table", "table_row", "figure", "page_summary"} <= types
    south = [c for c in chunks if c["chunk_type"] == "table_row" and "South" in c["embed_text"]]
    assert south and "FY25 / H2: 10.1" in south[0]["embed_text"] and "(page 4)" in south[0]["embed_text"]
    scanned = [e for e in repo.get_elements(doc_id, page=9) if e["source"] == "vlm" and e["element_type"] == "paragraph"]
    assert all("9.6" in e["text"] for e in scanned)


def test_reingest_uses_enrichment_cache(acme, client):
    doc_id, fake, pdf = acme
    n = len(fake.calls)
    assert client.delete(f"/v1/documents/{doc_id}").status_code in (200, 204)
    r = client.post("/v1/documents?wait=true", files={"file": ("acme.pdf", pdf, "application/pdf")})
    assert r.status_code in (200, 201), r.text
    assert len(fake.calls) == n                        # every enriched page came from the cache
    enr = client.get(f"/v1/documents/{r.json()['doc_id']}").json()["processing"]["llm"]["enrichment"]
    assert enr["pages_enriched"] == 8 and enr["served_from_cache"] == 8
    unc = enr["uncached_equivalent"]                   # what the first, uncached ingestion cost
    assert unc["calls"] == 8 and unc["cost_usd"] == pytest.approx(8 * 0.004) and unc["pages_without_origin"] == 0


def test_backfill_matches_cache_entries_to_logged_calls():
    import time as _t

    from app.storage.db import connect

    now = _t.time()
    with connect() as c:
        c.execute("INSERT INTO llm_calls(owner_type, owner_id, model, purpose, input_tokens, output_tokens, cost_usd, "
                  "created_at) VALUES ('job','j_old','m','enrich',900,100,0.0021,?)", (now - 2,))
        c.execute("INSERT INTO enrichment_cache(cache_key, data_json, created_at) VALUES ('k_old', '{\"page_summary\": \"x\"}', ?)",
                  (now,))
    assert repo.backfill_enrichment_origins() >= 1
    origin = repo.get_enrichment_cache("k_old")["_origin"]
    assert origin["cost_usd"] == 0.0021 and origin["source"].startswith("llm_calls history")
    assert repo.backfill_enrichment_origins() == 0     # idempotent
