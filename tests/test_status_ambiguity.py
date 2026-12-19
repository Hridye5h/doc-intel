from types import SimpleNamespace

from app.models.llm import Ambiguity, EvidenceItem, ModelAnswer
from app.qa.status import decide


def _answer(answer, amb):
    ev = EvidenceItem(element_id="e_1", page=5, evidence_type="text", quote="Total 82.5", table_cell=None,
                      visual_detail=None, supports="value")
    return ModelAnswer(answer=answer, evidence_status="sufficient", confidence=0.9, reasoning_summary="r",
                       evidence=[ev], calculation=None, ambiguity=amb, missing_information=None,
                       additional_pages_needed=[])


def _decide(ans):
    outcome = SimpleNamespace(items=[SimpleNamespace(index=0, ok=True, notes=[])], calc_result=None,
                              ungrounded_numbers=[])
    return decide(ans, outcome, {"passed": True}, None)


def test_interpretations_without_assumption_are_partial():
    amb = Ambiguity(is_ambiguous=True, interpretations=["FY25 revenue", "FY26 target"], assumption=None,
                    clarifying_question=None)
    r = _decide(_answer("(1) Revenue was 82.5. (2) The target is 12%.", amb))
    assert r["evidence_status"] == "partial" and "ambiguous_no_assumption" in r["warnings"]


def test_stated_assumption_keeps_sufficient_and_is_written_into_the_answer():
    amb = Ambiguity(is_ambiguous=True, interpretations=["FY25 total", "FY24 total"], assumption="FY25 total sales",
                    clarifying_question=None)
    r = _decide(_answer("North region sales were 20.0 lakhs.", amb))
    assert r["evidence_status"] == "sufficient" and r["assumptions"] == ["FY25 total sales"]
    assert r["answer"].startswith("Assuming FY25 total sales: ")


def test_unambiguous_answer_unchanged():
    amb = Ambiguity(is_ambiguous=False, interpretations=[], assumption=None, clarifying_question=None)
    r = _decide(_answer("Total 82.5.", amb))
    assert r["evidence_status"] == "sufficient" and r["answer"] == "Total 82.5."
