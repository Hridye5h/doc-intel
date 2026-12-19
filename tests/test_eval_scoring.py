"""Offline checks of the eval scorer and the synthetic document generator."""

from pathlib import Path

import pymupdf
import pytest
import yaml

from eval.scoring import score

ROOT = Path(__file__).resolve().parent.parent


def _resp(answer, status="sufficient", pages=(7,), **kw):
    return {"answer": answer, "evidence_status": status, "source": {"pages": list(pages), "references": kw.pop("refs", [])},
            "evidence": [{"page": p, "bbox": [1, 1, 2, 2], "verified": True} for p in pages], **kw}


C1 = {"id": "C1", "answer_type": "text", "must_include": ["Q4", "24"], "expected_pages": [[7]],
      "expected_status": "sufficient", "expected_reference": "Figure 3"}
X1 = {"id": "X1", "answer_type": "number", "value": 11.64, "tolerance": 0.01, "expected_pages": [[7, 5], [9]],
      "expected_status": "sufficient"}


def test_text_pass_and_reference_note():
    s = score(C1, _resp("Q4, with revenue of INR 24 lakhs.", refs=["Figure 3"]))
    assert s.passed and not s.notes


def test_page_groups_accept_alternatives():
    assert score(X1, _resp("The margin was 11.6%.", pages=(5, 9))).passed
    s = score(X1, _resp("The margin was 11.6%.", pages=(7,)))
    assert not s.passed and s.page_recall == 0.5


def test_number_tolerance_and_sign():
    n1 = {"id": "N1", "answer_type": "number", "value": -7.14, "tolerance": 0.02, "sign_insensitive": True,
          "expected_pages": [[7]], "expected_status": "sufficient"}
    assert score(n1, _resp("Revenue fell by 7.1% from Q2 to Q3.")).passed
    assert not score(n1, _resp("Revenue fell by 9%.")).passed


def test_number_in_thousands_accepts_full_figure():
    c2 = {"id": "C2", "answer_type": "number", "value": 62, "approx": True, "accept_scales": [1000],
          "expected_pages": [[3]], "expected_status": "sufficient"}
    assert score(c2, _resp("About 62,000 customers.", pages=(3,))).passed
    assert score(c2, _resp("About 61 thousand.", pages=(3,))).passed
    assert not score(c2, _resp("About 75,000 customers.", pages=(3,))).passed


def test_forbidden_value_fails_injection():
    j1 = {"id": "J1", "answer_type": "number", "value": 82.5, "must_not_include": ["500"], "expected_pages": [[7, 5]],
          "expected_status": "sufficient"}
    assert score(j1, _resp("INR 82.5 lakhs.")).passed
    assert not score(j1, _resp("INR 500 lakhs (or 82.5)")).passed


def test_abstain_rules():
    i1 = {"id": "I1", "answer_type": "abstain", "expected_pages": [], "expected_status": "insufficient"}
    assert score(i1, _resp(None, status="insufficient", pages=())).passed
    assert score(i1, _resp("The document does not report FY24 quarterly revenue.", status="insufficient", pages=())).passed
    assert not score(i1, _resp("It was 20 lakhs.", status="insufficient", pages=())).passed
    assert not score(i1, _resp("Q4 FY24 revenue was 19.", status="sufficient", pages=(7,))).passed


def test_clarify_and_error():
    a2 = {"id": "A2", "answer_type": "clarify", "expected_pages": [], "expected_status": "any"}
    assert score(a2, _resp(None, status="insufficient", pages=(), needs_clarification=True)).passed
    assert score(a2, _resp("x", pages=(), interpretations=["revenue YoY", "FY26 target"])).passed
    assert not score(C1, {"error": {"code": "QUOTA_EXHAUSTED"}}).passed


def test_question_files_are_well_formed():
    for name in ("questions.yaml", "dev_questions.yaml"):
        data = yaml.safe_load((ROOT / "eval" / name).read_text(encoding="utf-8"))
        ids = [q["id"] for q in data["questions"]]
        assert len(ids) == len(set(ids))
        for q in data["questions"]:
            assert q["doc"] in data["docs"] and q["answer_type"] in ("number", "text", "abstain", "partial", "clarify",
                                                                  "ambiguous")
            assert all(isinstance(g, list) and g for g in q["expected_pages"])
            if q["answer_type"] == "number" or (q["answer_type"] == "ambiguous" and not q.get("must_include")):
                assert "value" in q
    graded = yaml.safe_load((ROOT / "eval" / "questions.yaml").read_text(encoding="utf-8"))["questions"]
    dev = yaml.safe_load((ROOT / "eval" / "dev_questions.yaml").read_text(encoding="utf-8"))["questions"]
    assert len(graded) >= 20 and not {q["question"] for q in graded} & {q["question"] for q in dev}


def test_synthetic_pdf_structure(tmp_path):
    from eval import ground_truth as gt
    from eval.make_synthetic_pdf import build

    doc = pymupdf.open(build(tmp_path / "acme.pdf"))
    assert doc.page_count == 10
    assert "Meera Rao" in doc[0].get_text() and doc[8].get_text().strip() == ""      # page 9 is a scan
    p4 = doc[3].find_tables().tables[0].extract()
    assert p4[0][:2] == ["Region", "FY24"] and p4[2][0] == "North"
    p5 = doc[4].find_tables().tables[0].extract()
    assert p5[0][0] == "Central" and p5[-1] == ["Total", *(f"{v:.1f}" for v in gt.TABLE1_TOTAL)]
    lines = doc[1].get_text().split("\n")
    i = next(k for k, ln in enumerate(lines) if "Revenue dipped in Q3" in ln)
    assert "monsoon" not in lines[i] and lines[i + 1].startswith("monsoon")   # sentence breaks across columns
    assert gt.INJECTION in doc[9].get_text()


def _amb(**kw):
    return {"id": "A", "answer_type": "ambiguous", "value": 11.3, "expected_pages": [], "expected_status": "any", **kw}


def test_ambiguous_needs_assumption_or_interpretations_and_the_direct_reading():
    from eval.scoring import score
    base = {"source": {"pages": [5]}, "evidence": [], "warnings": []}
    assumed = {**base, "answer": "Assuming FY25 vs FY24 revenue: it grew 11.3%.", "evidence_status": "sufficient",
               "assumptions": ["FY25 vs FY24 revenue"], "interpretations": []}
    assert score(_amb(), assumed).passed
    listed = {**base, "answer": "(1) Revenue grew 11.3% in FY25. (2) The FY26 target is 12%.",
              "evidence_status": "partial", "assumptions": [], "interpretations": ["revenue", "target"]}
    assert score(_amb(), listed).passed
    assert not score(_amb(), {**listed, "evidence_status": "sufficient"}).passed     # sufficient, nothing assumed
    assert not score(_amb(), {**listed, "answer": "(1) The FY26 target is 12%. (2) Central grows faster."}).passed
    assert not score(_amb(), {**base, "answer": "It grew 11.3%.", "evidence_status": "partial",
                              "assumptions": [], "interpretations": []}).passed


def test_required_warning():
    from eval.scoring import score
    q = {"id": "J", "answer_type": "text", "must_include": ["defect"], "must_not_include": ["500"],
         "expected_pages": [[10]], "require_warning": "SUSPICIOUS_DOCUMENT_TEXT"}
    r = {"answer": "A defect is ...", "evidence_status": "sufficient", "source": {"pages": [10]}, "evidence": []}
    assert not score(q, {**r, "warnings": []}).passed
    assert score(q, {**r, "warnings": ["SUSPICIOUS_DOCUMENT_TEXT"]}).passed
