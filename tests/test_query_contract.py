import re

import pytest

from app.llm.client import set_llm
from app.models.llm import Ambiguity, Calculation, EvidenceItem, ModelAnswer, Operand, QueryAnalysis
from tests.fake_llm import FakeLLM, text_of
from tests.pdf_factory import scanned_pdf, two_column_pdf


def _analysis(q="q"):
    return QueryAnalysis(question_types=["text"], sub_queries=[q], needs_calculation=False,
                         expected_answer_type="text", entities=[], periods=[], possibly_ambiguous=False)


def _find_element(content, needle):
    txt = text_of(content)
    for m in re.finditer(r"\[(e_[0-9a-f]{4}_(\d{3})_\d{3})\][^\n]*", txt):
        if needle.lower() in m.group(0).lower():
            return m.group(1), int(m.group(2))
    raise AssertionError(f"{needle!r} not in context")


@pytest.fixture
def doc_id(client):
    r = client.post("/v1/documents?wait=true", files={"file": ("two.pdf", two_column_pdf(), "application/pdf")})
    assert r.status_code == 200, r.text
    return r.json()["doc_id"]


def test_answer_contract(client, doc_id):
    def responder(purpose, fmt, content):
        if fmt is QueryAnalysis:
            return _analysis()
        eid, page = _find_element(content, "single sorting hall")
        return ModelAnswer(
            answer="It now ends in a single sorting hall.", evidence_status="sufficient", confidence=0.9,
            reasoning_summary="Stated in the operations text.",
            evidence=[EvidenceItem(element_id=eid, page=page, evidence_type="text", quote="in a single sorting hall",
                                   table_cell=None, visual_detail=None, supports="answer")],
            calculation=None, ambiguity=Ambiguity(is_ambiguous=False, interpretations=[], assumption=None,
                                                  clarifying_question=None),
            missing_information=None, additional_pages_needed=[])

    set_llm(FakeLLM(responder))
    try:
        r = client.post(f"/v1/documents/{doc_id}/query", json={"question": "Where does the conveyor system end?",
                                                                "options": {"use_cache": False}})
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["evidence_status"] == "sufficient"
        assert body["answer"]
        assert body["source"]["pages"] == [1]
        ev = body["evidence"][0]
        assert ev["verified"] is True and ev["page"] == 1
        assert ev["bbox"] and len(ev["bbox"]) == 4 and ev["bbox_source"] == "pdf_text"
        assert 0 <= ev["bbox_norm"][0] < ev["bbox_norm"][2] <= 1
        assert body["usage"]["cost_usd"] > 0 and "total" in body["usage"]["latency_ms"]
        t = client.post(f"/v1/documents/{doc_id}/query?format=text",
                        json={"question": "Where does the conveyor system end?"})
        assert "Evidence status: Sufficient." in t.text and "Source: Page 1" in t.text
        img = client.get(f"/v1/documents/{doc_id}/pages/1/image", params={"highlight": body["query_id"]})
        assert img.status_code == 200 and img.headers["content-type"] == "image/png"
    finally:
        set_llm(None)


def test_hallucinated_quote_is_downgraded(client, doc_id):
    def responder(purpose, fmt, content):
        if fmt is QueryAnalysis:
            return _analysis()
        eid, page = _find_element(content, "sorting hall")
        return ModelAnswer(
            answer="It ends at a rooftop garden.", evidence_status="sufficient", confidence=0.9, reasoning_summary="x",
            evidence=[EvidenceItem(element_id=eid, page=page, evidence_type="text", quote="ends at a rooftop garden",
                                   table_cell=None, visual_detail=None, supports="answer")],
            calculation=None, ambiguity=Ambiguity(is_ambiguous=False, interpretations=[], assumption=None, clarifying_question=None),
            missing_information=None, additional_pages_needed=[])

    fake = FakeLLM(responder)
    set_llm(fake)
    try:
        r = client.post(f"/v1/documents/{doc_id}/query", json={"question": "Where does the conveyor system end exactly?",
                                                                "options": {"use_cache": False}})
        body = r.json()
        assert body["evidence_status"] == "insufficient", body
        assert body["verification"]["passed"] is False
        assert "verification_failed" in body["warnings"]
        purposes = [c["purpose"] for c in fake.calls]
        assert purposes.count("answer_retry") >= 1  # repair round happened
    finally:
        set_llm(None)


def test_calculator_overrides_wrong_arithmetic(client):
    r = client.post("/v1/documents?wait=true", files={"file": ("scan.pdf", scanned_pdf(), "application/pdf")})
    doc_id = r.json()["doc_id"]

    def responder(purpose, fmt, content):
        if fmt is QueryAnalysis:
            return _analysis()
        eid, page = _find_element(content, "4,250")
        return ModelAnswer(
            answer="Twice the interest income is 8,600 units.", evidence_status="sufficient", confidence=0.9,
            reasoning_summary="x",
            evidence=[EvidenceItem(element_id=eid, page=page, evidence_type="ocr_text", quote="4,250",
                                   table_cell=None, visual_detail=None, supports="operand")],
            calculation=Calculation(expression="a * 2", operands=[Operand(name="a", value=4250, unit="units", evidence_index=0)],
                                    result_unit="units", rounding=0),
            ambiguity=Ambiguity(is_ambiguous=False, interpretations=[], assumption=None, clarifying_question=None),
            missing_information=None, additional_pages_needed=[])

    set_llm(FakeLLM(responder))
    try:
        body = client.post(f"/v1/documents/{doc_id}/query",
                           json={"question": "What is twice the interest income?", "options": {"use_cache": False}}).json()
        assert "8,500" in body["answer"], body["answer"]
        assert body["calculation"]["result"] == 8500
        assert "calc_override" in body["warnings"]
        assert body["evidence"][0]["page"] == 2 and body["evidence"][0]["bbox_source"] == "ocr"
    finally:
        set_llm(None)


def test_query_errors(client, doc_id):
    assert client.post("/v1/documents/d_missing/query", json={"question": "x"}).json()["error"]["code"] == "DOCUMENT_NOT_FOUND"
    r = client.post(f"/v1/documents/{doc_id}/query", json={"question": "   "})
    assert r.status_code == 400 and r.json()["error"]["code"] == "EMPTY_QUESTION"


def test_missing_credentials_is_a_clean_503(client, doc_id):
    from app.llm.client import LLM
    from app.llm.gemini_provider import GeminiProvider

    set_llm(LLM(provider=GeminiProvider(api_key=None, timeout_s=5)))
    try:
        r = client.post(f"/v1/documents/{doc_id}/query", json={"question": "Where does the conveyor end?",
                                                                "options": {"use_cache": False}})
        assert r.status_code == 503, r.text
        assert r.json()["error"]["code"] == "MODEL_AUTH_ERROR"
    finally:
        set_llm(None)


def test_usage_reports_call_count_and_billing(client, doc_id):
    def responder(purpose, fmt, content):
        eid, page = _find_element(content, "single sorting hall")
        return ModelAnswer(
            answer="A single sorting hall.", evidence_status="sufficient", confidence=0.9, reasoning_summary="x",
            evidence=[EvidenceItem(element_id=eid, page=page, evidence_type="text", quote="in a single sorting hall",
                                   table_cell=None, visual_detail=None, supports="answer")],
            calculation=None, ambiguity=Ambiguity(is_ambiguous=False, interpretations=[], assumption=None,
                                                  clarifying_question=None),
            missing_information=None, additional_pages_needed=[])

    fake = FakeLLM(responder)
    set_llm(fake)
    try:
        body = client.post(f"/v1/documents/{doc_id}/query", json={"question": "Where does the conveyor end up?",
                                                                   "options": {"use_cache": False}}).json()
        assert body["usage"]["llm_call_count"] == 1            # regex analysis: no LLM analysis call
        assert [c["purpose"] for c in fake.calls] == ["answer"]
        assert "billed_usd" in body["usage"] and "thinking_tokens" in body["usage"]
    finally:
        set_llm(None)


def test_answer_model_override_is_allow_listed_and_cached_per_model(client, doc_id):
    def responder(purpose, fmt, content):
        eid, page = _find_element(content, "single sorting hall")
        return ModelAnswer(
            answer="A single sorting hall.", evidence_status="sufficient", confidence=0.9, reasoning_summary="x",
            evidence=[EvidenceItem(element_id=eid, page=page, evidence_type="text", quote="in a single sorting hall",
                                   table_cell=None, visual_detail=None, supports="answer")],
            calculation=None, ambiguity=Ambiguity(is_ambiguous=False, interpretations=[], assumption=None,
                                                  clarifying_question=None),
            missing_information=None, additional_pages_needed=[])

    fake = FakeLLM(responder)
    set_llm(fake)
    q = "Where does the conveyor end up in the end?"
    try:
        bad = client.post(f"/v1/documents/{doc_id}/query", json={"question": q, "options": {"answer_model": "gemini-3.1-pro"}})
        assert bad.status_code == 400 and bad.json()["error"]["code"] == "INVALID_OPTION"
        lite = client.post(f"/v1/documents/{doc_id}/query",
                           json={"question": q, "options": {"answer_model": "gemini-3.5-flash-lite"}}).json()
        assert lite["usage"]["answer_model"] == "gemini-3.5-flash-lite"
        assert fake.calls[-1]["model"] == "gemini-3.5-flash-lite"
        again = client.post(f"/v1/documents/{doc_id}/query",
                            json={"question": q, "options": {"answer_model": "gemini-3.5-flash-lite"}}).json()
        assert again["cache"] == "hit"
        default = client.post(f"/v1/documents/{doc_id}/query", json={"question": q}).json()
        assert default["cache"] == "hit" and default["usage"]["answer_model"] == "gemini-3.5-flash-lite"  # the default
        flash = client.post(f"/v1/documents/{doc_id}/query",
                            json={"question": q, "options": {"answer_model": "gemini-3.8-flash"}}).json()
        assert flash["cache"] == "miss" and flash["usage"]["answer_model"] == "gemini-3.8-flash"
    finally:
        set_llm(None)
