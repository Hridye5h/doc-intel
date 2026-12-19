"""Offline checks of eval/run_eval.py: the quota gate, --resume and the report. No server, no model calls."""

import json
from pathlib import Path

import pytest

from eval import run_eval

QFILE = """
docs: {acme: acme.pdf, missing: nope.pdf}
questions:
  - {id: A, category: text, doc: acme, question: "Who?", answer_type: text, expected: "Meera Rao",
     must_include: ["Meera Rao"], expected_pages: [[1]], expected_status: sufficient}
  - {id: B, category: abstain, doc: acme, question: "Salary?", answer_type: abstain, expected: "n/a",
     expected_pages: [], expected_status: insufficient}
  - {id: C, category: text, doc: missing, question: "X?", answer_type: text, expected: "x", must_include: ["x"],
     expected_pages: [[1]], expected_status: sufficient}
"""


def _ok(question):
    if question == "Who?":
        return {"answer": "Meera Rao", "evidence_status": "sufficient", "source": {"pages": [1], "references": []},
                "evidence": [{"page": 1, "bbox": [1, 2, 3, 4], "verified": True, "quote": "CEO, Meera Rao"}],
                "usage": {"latency_ms": {"total": 4000}, "llm_call_count": 1, "cost_usd": 0.004,
                          "llm_calls": [{"model": "gemini-3.8-flash"}]}}
    return {"answer": None, "evidence_status": "insufficient", "source": {"pages": [], "references": []},
            "evidence": [], "usage": {"latency_ms": {"total": 50}, "llm_call_count": 0, "cost_usd": 0, "llm_calls": []}}


class FakeClient:
    def __init__(self, remaining=20, quota_after=None):
        self.remaining, self.quota_after, self.asked, self.models = remaining, quota_after, [], []

    def health(self):
        return {"status": "ok", "pipeline_version": "1",
                "models": {"answer": "gemini-3.8-flash", "enrich": "gemini-3.5-flash-lite"},
                "checks": {"quota": [{"model": "gemini-3.8-flash", "remaining_today": self.remaining,
                                      "resets_at": "2026-12-20T00:00:00-08:00"},
                                     {"model": "gemini-3.6-flash", "remaining_today": 20},
                                     {"model": "gemini-3.5-flash-lite", "remaining_today": 500}]}}

    def get_doc(self, doc_id):
        return {"doc_id": doc_id, "status": "ready", "page_count": 10, "processing": {"llm": {"llm_call_count": 0}}}

    def upload(self, pdf):
        raise AssertionError("already ingested")

    def ask(self, doc_id, question, model=None, use_cache=True):
        self.asked.append(question)
        self.models.append(model)
        primary = sum(1 for m in self.models if m in (None, "gemini-3.8-flash"))
        if self.quota_after is not None and model in (None, "gemini-3.8-flash") and primary > self.quota_after:
            return 429, {"error": {"code": "QUOTA_EXHAUSTED", "details": {"resets_at": "tomorrow"}}}
        return 200, _ok(question)


@pytest.fixture
def setup(tmp_path, monkeypatch):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "acme.pdf").write_bytes(b"%PDF-1.4 fake")
    q = tmp_path / "q.yaml"
    q.write_text(QFILE, encoding="utf-8")
    out = tmp_path / "out"
    base = ["--questions", str(q), "--docs-dir", str(tmp_path / "docs"), "--out", str(out)]

    def go(client, *extra):
        monkeypatch.setattr(run_eval, "Client", lambda *a, **k: client)
        return run_eval.main(base + list(extra))
    return go, out


def test_full_run_writes_report(setup):
    go, out = setup
    client = FakeClient()
    assert go(client) == 0
    report = (out / "REPORT.md").read_text(encoding="utf-8")
    assert "**Pass rate: 2/2**" in report and "| C |" in report and "NOT RUN" in report
    assert "billed $0.00" in report
    assert json.loads((out / "raw" / "A.json").read_text(encoding="utf-8"))["pipeline_version"] == "1"


def test_refuses_when_over_allowance(setup, capsys):
    go, out = setup
    client = FakeClient(remaining=1)            # 2 questions x 1.2 = 3 calls > 1
    assert go(client) == 2 and client.asked == []
    assert go(client, "--force") == 0 and len(client.asked) == 2


def test_resume_skips_answered_and_quota_stop(setup):
    go, out = setup
    first = FakeClient(quota_after=1)
    assert go(first) == 3                         # stopped on QUOTA_EXHAUSTED after one answer
    assert "Run incomplete" in (out / "REPORT.md").read_text(encoding="utf-8")
    second = FakeClient()
    assert go(second, "--resume") == 0
    assert second.asked == ["Salary?"]           # only the unanswered question
    assert "**Pass rate: 2/2**" in (out / "REPORT.md").read_text(encoding="utf-8")


def test_dry_run_and_only(setup, capsys):
    go, out = setup
    client = FakeClient()
    assert go(client, "--dry-run") == 0 and client.asked == []
    assert "estimated requests: 3 answer" in capsys.readouterr().out
    assert go(client, "--only", "abstain") == 0 and client.asked == ["Salary?"]


def test_overflow_model_takes_over_and_is_labelled(setup):
    go, out = setup
    client = FakeClient(quota_after=1)
    assert go(client, "--overflow-model", "gemini-3.6-flash") == 0
    assert client.models == ["gemini-3.8-flash", "gemini-3.8-flash", "gemini-3.6-flash"]          # 2nd question retried on the overflow model
    raw_b = json.loads((out / "raw" / "B.json").read_text(encoding="utf-8"))
    assert raw_b["overflow"] is True and raw_b["answer_model"] == "gemini-3.6-flash"
    report = (out / "REPORT.md").read_text(encoding="utf-8")
    assert "gemini-3.6-flash (overflow)" in report and "Requests by quota day" in report


def test_answer_model_flag_is_sent_and_recorded(setup):
    go, out = setup
    client = FakeClient()
    assert go(client, "--answer-model", "gemini-3.5-flash-lite") == 0
    assert set(client.models) == {"gemini-3.5-flash-lite"}
    assert "`gemini-3.5-flash-lite` 2" in (out / "REPORT.md").read_text(encoding="utf-8")
