"""Model layer without network: Gemini request building, response handling, retries, quota limiter, boxes."""

import types as pytypes

import pytest

from app.llm import ratelimit
from app.llm.base import Generation, LLMQuotaExhausted, LLMRateLimited, LLMTruncated, LLMRefused, image_part, text_part
from app.llm.client import LLM, CallLog
from app.llm.gemini_provider import GeminiProvider, _parse_retry, gemini_schema
from app.models.llm import ModelAnswer, PageEnrichment, QueryAnalysis

ALLOWED_KEYS = {"type", "properties", "required", "items", "anyOf", "enum", "description", "additionalProperties",
                "format", "minimum", "maximum", "minItems", "maxItems", "nullable", "prefixItems"}


def _keys(node, acc):
    if isinstance(node, dict):
        for k, v in node.items():
            if k != "properties":
                acc.add(k)
            if k == "properties":
                for sub in v.values():
                    _keys(sub, acc)
            else:
                _keys(v, acc)
    elif isinstance(node, list):
        for x in node:
            _keys(x, acc)
    return acc


@pytest.mark.parametrize("schema", [ModelAnswer, PageEnrichment, QueryAnalysis])
def test_schema_builds_in_sdk_request_format(schema):
    from google import genai
    from google.genai import models, types

    sch = gemini_schema(schema)
    assert "$ref" not in str(sch) and "$defs" not in sch
    assert _keys(sch, set()) <= ALLOWED_KEYS, _keys(sch, set()) - ALLOWED_KEYS
    contents, config = GeminiProvider.build_request(
        "gemini-3.8-flash", ["sys"], [text_part("q"), image_part(b"\x89PNG....", "high")], schema, 1000, "medium")
    client = genai.Client(api_key="offline-test")  # no request is sent
    body = models._GenerateContentParameters_to_mldev(
        client._api_client, types._GenerateContentParameters(model="gemini-3.8-flash", contents=contents, config=config))
    import json

    flat = json.loads(json.dumps(body, default=lambda o: o.model_dump(mode="json", exclude_none=True)))
    gc = flat["generationConfig"]
    assert gc["responseMimeType"] == "application/json"
    assert gc["responseJsonSchema"]["type"] == "object"
    assert str(json.dumps(gc["thinkingConfig"])).lower().count("medium") == 1
    image = flat["contents"][0]["parts"][1]
    assert "image/png" in json.dumps(image) and "MEDIA_RESOLUTION_ULTRA_HIGH" in json.dumps(image)
    assert "sys" in json.dumps(flat["systemInstruction"])


class _FakeResp:
    def __init__(self, text, finish="STOP", block=None, prompt=100, cached=0, out=20, thoughts=30):
        self.text = text
        self.model_version = "gemini-3.8-flash"
        self.prompt_feedback = pytypes.SimpleNamespace(block_reason=block) if block else None
        self.candidates = [pytypes.SimpleNamespace(finish_reason=pytypes.SimpleNamespace(name=finish))]
        self.usage_metadata = pytypes.SimpleNamespace(prompt_token_count=prompt, cached_content_token_count=cached,
                                                      candidates_token_count=out, thoughts_token_count=thoughts)


class _FakeGenai:
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.models = self
        self.calls = 0

    def generate_content(self, **kw):
        self.calls += 1
        o = self.outcomes.pop(0)
        if isinstance(o, Exception):
            raise o
        return o


def _qa_json():
    return QueryAnalysis(question_types=["text"], sub_queries=["x"], needs_calculation=False,
                         expected_answer_type="text", entities=[], periods=[], possibly_ambiguous=False).model_dump_json()


def test_gemini_usage_normalisation_and_parse():
    p = GeminiProvider("k", 5, client=_FakeGenai([_FakeResp(_qa_json(), prompt=5000, cached=4096, out=40, thoughts=60)]))
    g = p.generate_structured(model="gemini-3.8-flash", system=["s"], parts=[text_part("q")], schema=QueryAnalysis,
                              max_output_tokens=100, thinking="low")
    assert isinstance(g, Generation) and g.finish_reason == "stop" and g.parsed.sub_queries == ["x"]
    assert g.usage == {"input_tokens": 904, "cached_tokens": 4096, "cache_write_tokens": 0, "output_tokens": 40,
                       "thinking_tokens": 60, "image_input_tokens": 0}


@pytest.mark.parametrize("resp,expected", [
    (_FakeResp("", finish="MAX_TOKENS"), "max_tokens"),
    (_FakeResp("", finish="SAFETY"), "refusal"),
    (_FakeResp("", block="SAFETY"), "refusal"),
    (_FakeResp("{not json"), "invalid"),
])
def test_gemini_finish_reasons(resp, expected):
    p = GeminiProvider("k", 5, client=_FakeGenai([resp]))
    g = p.generate_structured(model="m", system=[], parts=[text_part("q")], schema=QueryAnalysis,
                              max_output_tokens=100, thinking="low")
    assert g.finish_reason == expected and g.parsed is None


def test_parse_retry_info():
    body = {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "details": [
        {"@type": "type.googleapis.com/google.rpc.QuotaFailure",
         "violations": [{"quotaId": "GenerateRequestsPerMinutePerProjectPerModel-FreeTier"}]},
        {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "17s"}]}}
    assert _parse_retry(body) == (17.0, False, "GenerateRequestsPerMinutePerProjectPerModel-FreeTier")
    daily = {"error": {"details": [{"@type": "x.QuotaFailure",
                                    "violations": [{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}]}]}}
    assert _parse_retry(daily)[1] is True


def test_box_conversion_gemini_is_ymin_xmin_on_1000_scale():
    p = GeminiProvider("k", 5)
    # box_2d = [ymin, xmin, ymax, xmax] on 0-1000 -> [x0, y0, x1, y1] in points
    assert p.box_to_pt([100, 250, 500, 750], 999, 999, 600, 800) == [150.0, 80.0, 450.0, 400.0]


class _ScriptedProvider:
    name, self_retrying, billing_tier, box_instruction = "gemini", False, "free", ""
    image_tokens = {"standard": 1092, "high": 2184}

    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.calls = 0

    def generate_structured(self, **kw):
        self.calls += 1
        o = self.outcomes.pop(0)
        if isinstance(o, Exception):
            raise o
        return o


def _ok():
    from app.models.llm import QueryAnalysis as QA

    return Generation(QA.model_validate_json(_qa_json()), "stop", "STOP",
                      {"input_tokens": 1000, "cached_tokens": 0, "output_tokens": 100, "thinking_tokens": 200})


@pytest.fixture
def fresh_limits(monkeypatch):
    from app.storage.db import connect, init_db

    init_db()  # this file may run on its own, before any test has created the database
    ratelimit.reset_limiters()
    monkeypatch.setattr("app.llm.client.time.sleep", lambda s: None)
    yield
    ratelimit.reset_limiters()
    with connect() as c:
        c.execute("DELETE FROM llm_quota")


def test_wrapper_retries_rate_limit_then_succeeds(fresh_limits):
    prov = _ScriptedProvider([LLMRateLimited("x", retry_after=1.0), _ok()])
    log = CallLog("test", "t1")
    out = LLM(provider=prov).structured(model="gemini-3.5-flash-lite", purpose="t", system="s",
                                        content=[text_part("q")], output_format=QueryAnalysis, max_tokens=100,
                                        effort="low", calls=log)
    assert out.sub_queries == ["x"] and prov.calls == 2
    rec = log.calls[0]
    assert rec.attempts == 2 and rec.billed_usd == 0.0
    assert rec.cost_usd == pytest.approx((1000 * 0.30 + 300 * 2.50) / 1e6)


def test_wrapper_gives_up_after_four_attempts(fresh_limits):
    prov = _ScriptedProvider([LLMRateLimited("x", retry_after=0.1)] * 4)
    with pytest.raises(LLMRateLimited):
        LLM(provider=prov).structured(model="gemini-3.5-flash-lite", purpose="t", system="s", content=[text_part("q")],
                                      output_format=QueryAnalysis, max_tokens=100, effort="low")
    assert prov.calls == 4


def test_small_daily_quota_caps_retries_at_two(fresh_limits):
    from app.llm.base import LLMUnavailable

    prov = _ScriptedProvider([LLMUnavailable("overloaded")] * 4)
    with pytest.raises(LLMUnavailable):
        LLM(provider=prov).structured(model="gemini-3.8-flash", purpose="t", system="s", content=[text_part("q")],
                                      output_format=QueryAnalysis, max_tokens=100, effort="low")
    assert prov.calls == 2


def test_truncation_and_refusal_raise_after_recording(fresh_limits):
    for gen, exc in ((Generation(None, "max_tokens", "MAX_TOKENS", {}), LLMTruncated),
                     (Generation(None, "refusal", "SAFETY", {}), LLMRefused)):
        log = CallLog("test", "t2")
        with pytest.raises(exc):
            LLM(provider=_ScriptedProvider([gen])).structured(
                model="gemini-3.5-flash-lite", purpose="t", system="s", content=[text_part("q")],
                output_format=QueryAnalysis, max_tokens=100, effort="low", calls=log)
        assert len(log.calls) == 1 and log.calls[0].finish_reason in ("MAX_TOKENS", "SAFETY")


def test_daily_quota_fails_fast(fresh_limits):
    from app.storage import repo

    model = "gemini-3.8-flash"
    repo.quota_set(model, ratelimit.quota_day(), 20)  # the free-tier RPD for this model
    prov = _ScriptedProvider([_ok()])
    with pytest.raises(LLMQuotaExhausted) as ei:
        LLM(provider=prov).structured(model=model, purpose="t", system="s", content=[text_part("q")],
                                      output_format=QueryAnalysis, max_tokens=100, effort="low")
    assert prov.calls == 0 and ei.value.details["resets_at"]
    assert LLM(provider=prov).quota()[0]["remaining_today"] == 0


def test_server_daily_quota_marks_counter(fresh_limits):
    from app.storage import repo

    model = "gemini-3.5-flash-lite"
    prov = _ScriptedProvider([LLMQuotaExhausted("daily")])
    with pytest.raises(LLMQuotaExhausted):
        LLM(provider=prov).structured(model=model, purpose="t", system="s", content=[text_part("q")],
                                      output_format=QueryAnalysis, max_tokens=100, effort="low")
    assert repo.quota_used(model, ratelimit.quota_day()) == 500


def test_quota_error_is_http_429_with_reset(client, monkeypatch):
    from app.llm.client import set_llm
    from tests.pdf_factory import two_column_pdf

    doc_id = client.post("/v1/documents?wait=true",
                         files={"file": ("q.pdf", two_column_pdf(), "application/pdf")}).json()["doc_id"]

    class _Q:
        def structured(self, **kw):
            raise LLMQuotaExhausted("used up", details={"model": "m", "resets_at": ratelimit.next_reset().isoformat()})

    set_llm(_Q())
    try:
        r = client.post(f"/v1/documents/{doc_id}/query", json={"question": "Where does the conveyor end?",
                                                                "options": {"use_cache": False}})
        assert r.status_code == 429 and r.json()["error"]["code"] == "QUOTA_EXHAUSTED"
        assert r.json()["error"]["details"]["resets_at"] and int(r.headers["Retry-After"]) > 0
    finally:
        set_llm(None)


@pytest.mark.parametrize("model_name", ["ModelAnswer", "PageEnrichment", "QueryAnalysis"])
def test_gemini_schema_keeps_every_required_property(model_name):
    """Regression: a field literally named `title` was dropped together with the `title` annotations."""
    import app.models.llm as m
    from app.llm.gemini_provider import gemini_schema

    def check(node):
        if isinstance(node, dict):
            if "required" in node:
                assert set(node["required"]) <= set(node.get("properties", {})), node["required"]
            for v in node.values():
                check(v)
        elif isinstance(node, list):
            for v in node:
                check(v)

    schema = gemini_schema(getattr(m, model_name))
    check(schema)
    assert "$ref" not in str(schema)
