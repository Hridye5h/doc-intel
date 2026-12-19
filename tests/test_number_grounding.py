"""Regression tests for number grounding and quote matching (pipeline 5), using the exact strings from the
pipeline-4 graded answers X4, R5, R7, A2 and R2. The answer text must never be edited except for a clear
calculator correction."""

from app.models.llm import Ambiguity, Calculation, EvidenceItem, ModelAnswer, Operand
from app.qa import numbers
from app.qa.status import decide
from app.qa.verify import _norm, verify

NO_AMB = Ambiguity(is_ambiguous=False, interpretations=[], assumption=None, clarifying_question=None)

TABLE1_ACME = {"element_id": "e_t1", "element_type": "table", "page": 5, "source": "pdf_text",
               "text": "Total | 35.7 | 38.4 | 39.0 | 43.5"}
REV_TEXT = {"element_id": "e_rev", "element_type": "paragraph", "page": 7, "source": "pdf_text",
            "text": "Full-year revenue reached INR 82.5 lakhs."}
TARGET_TEXT = {"element_id": "e_tgt", "element_type": "paragraph", "page": 6, "source": "pdf_text",
               "text": "For FY2025-26 the company targets revenue growth of 12% and a headcount of 1,300."}
TABLE6_RESNET = {"element_id": "e_t6", "element_type": "table", "page": 7, "source": "pdf_text",
                 "text": "ResNet | 110 | 1.7M | 6.43 (6.61±0.16)\nResNet | 1202 | 19.4M | 7.93"}
# the parsed Table 1 cell of the ResNet paper: bracket glyphs (private-use and control characters), line breaks
TABLE1_RESNET = {"element_id": "e_r1", "element_type": "table", "page": 5, "source": "pdf_text",
                 "text": "layer name | 18-layer | 34-layer | 50-layer | 101-layer | 152-layer\n"
                         "conv3 x | 28×28 | \x14 \x15 3×3, 128 ×2 3×3, 128 | "
                         "  1×1, 128  3×3, 128 ×4\n1×1, 512"}
ELEMENTS = {e["element_id"]: e for e in (TABLE1_ACME, REV_TEXT, TARGET_TEXT, TABLE6_RESNET, TABLE1_RESNET)}


def _ev(eid, quote, page=5, kind="table_cell"):
    return EvidenceItem(element_id=eid, page=page, evidence_type=kind, quote=quote, table_cell=None,
                        visual_detail=None, supports="value")


def _halves():
    return [_ev("e_t1", "35.7"), _ev("e_t1", "38.4"), _ev("e_t1", "39.0"), _ev("e_t1", "43.5")]


def _growth_calc(rounding):
    ops = [Operand(name=n, value=v, unit="INR lakhs", evidence_index=i)
           for i, (n, v) in enumerate([("h1_24", 35.7), ("h2_24", 38.4), ("h1_25", 39.0), ("h2_25", 43.5)])]
    return Calculation(expression="((h1_25 + h2_25) - (h1_24 + h2_24)) / (h1_24 + h2_24) * 100", operands=ops,
                       result_unit="%", rounding=rounding)


def _run(answer, evidence, calc=None, amb=NO_AMB):
    ans = ModelAnswer(answer=answer, evidence_status="sufficient", confidence=0.9, reasoning_summary="r",
                      evidence=evidence, calculation=calc, ambiguity=amb, missing_information=None,
                      additional_pages_needed=[])
    outcome = verify(ans, ELEMENTS, "d_x")
    verification = {"passed": outcome.passed, "rounds": 1, "checks_failed": outcome.failed_checks()}
    return outcome, decide(ans, outcome, verification, None)


def test_names_and_labels_are_not_amounts():
    text = ("The 110-layer ResNet-110 on CIFAR-10 uses conv3_x in FY25 Q4 (Table 6, Figure 2, page 7, note 4); "
            "founded in 2009; FY2025-26 target of 12%; 1050 more layers.")
    assert [n.raw for n in numbers.extract_amounts(text)] == ["12%", "1050"]
    assert numbers.extract_amounts("CIFAR-10") == [] and numbers.extract_amounts("110-layer") == []
    assert [n.value for n in numbers.extract_amounts("INR 2,009 lakhs and ₹ 9,60,000")] == [2009.0, 960000.0]


def test_x4_totals_the_model_added_up_are_grounded_and_text_is_unchanged():
    answer = "Total sales grew by 11.3% from FY24 (INR 74.1 lakhs) to FY25 (INR 82.5 lakhs)."
    outcome, r = _run(answer, _halves(), _growth_calc(1))
    assert outcome.ungrounded_numbers == [] and outcome.passed
    assert r["answer"] == answer and r["evidence_status"] == "sufficient"
    assert not any(w.startswith(("calc_", "UNGROUNDED")) for w in r["warnings"])


def test_x4_first_round_unrounded_result_is_grounded():
    answer = ("Total sales grew by 11.34% from FY24 (INR 74.1 lakhs) to FY25 (INR 82.5 lakhs), based on Table 1.")
    outcome, r = _run(answer, _halves(), _growth_calc(1))
    assert outcome.ungrounded_numbers == [] and r["answer"] == answer


def test_a2_assumption_answer_is_unchanged():
    answer = ("Assuming FY25 revenue growth compared to FY24, total revenue grew by 11.34% from INR 74.1 lakhs to "
              "INR 82.5 lakhs (Table 1). Alternatively, the company targets revenue growth of 12% for FY2025-26 "
              "(Outlook and people).")
    ev = _halves() + [_ev("e_tgt", "For FY2025-26 the company targets revenue growth of 12%", page=6, kind="text")]
    outcome, r = _run(answer, ev, _growth_calc(2))
    assert outcome.ungrounded_numbers == [] and r["answer"] == answer and r["evidence_status"] == "sufficient"


def test_r5_cifar_10_is_not_checked_and_never_marked():
    answer = "The 110-layer ResNet achieves a CIFAR-10 test error of 6.43% (best of its five runs) as reported in Table 6."
    outcome, r = _run(answer, [_ev("e_t6", "110", page=7), _ev("e_t6", "6.43 (6.61±0.16)", page=7)])
    assert outcome.passed and r["answer"] == answer and "[unverified]" not in r["answer"]
    assert r["evidence_status"] == "sufficient"


def test_r7_difference_with_cifar_10_in_the_text():
    answer = ("The deepest network in the CIFAR-10 results (Table 6) has 1202 layers, which is 1050 more layers than "
              "the deepest ImageNet architecture (152 layers) in Table 1.")
    calc = Calculation(expression="a - b", operands=[Operand(name="a", value=1202.0, unit="layers", evidence_index=0),
                                                     Operand(name="b", value=152.0, unit="layers", evidence_index=1)],
                       result_unit="layers", rounding=0)
    outcome, r = _run(answer, [_ev("e_t6", "1202", page=7), _ev("e_r1", "152-layer")], calc)
    assert outcome.passed and r["answer"] == answer and r["evidence_status"] == "sufficient"


def test_r2_multiline_cell_quote_with_times_sign_matches():
    answer = "In Table 1, the 50-layer network uses 4 blocks in conv3_x."
    quote = "1×1, 128 3×3, 128 ×4 1×1, 512"
    outcome, r = _run(answer, [_ev("e_r1", "50-layer"), _ev("e_r1", quote)])
    assert all(i.ok for i in outcome.items) and outcome.passed and r["evidence_status"] == "sufficient"
    assert _norm("3×3 − 5 – 6\n  x") == _norm("3x3 - 5 - 6 x")


def test_ungrounded_number_is_left_in_text_and_reported():
    answer = "Revenue reached INR 82.5 lakhs, up from INR 61.2 lakhs."
    outcome, r = _run(answer, [_ev("e_rev", "Full-year revenue reached INR 82.5 lakhs.", page=7, kind="text")])
    assert outcome.ungrounded_numbers == ["INR 61.2 lakhs"]
    assert r["answer"] == answer and r["evidence_status"] == "partial"
    assert "UNGROUNDED_NUMBER: INR 61.2 lakhs" in r["warnings"]


def test_calc_override_replaces_only_the_single_stated_result():
    answer = "Total sales grew by 12.5% from FY24 to FY25."
    outcome, r = _run(answer, _halves(), _growth_calc(1))
    assert r["answer"] == "Total sales grew by 11.3% from FY24 to FY25." and "calc_override" in r["warnings"]
    assert r["evidence_status"] == "sufficient"   # the only failure was the arithmetic, now the calculator's


def test_calc_override_appends_when_the_result_is_not_clear():
    answer = "Sales grew by 12.5% or 13.1% depending on the base."
    outcome, r = _run(answer, _halves(), _growth_calc(1))
    assert r["answer"].startswith(answer) and r["answer"].endswith("= 11.3%)")
    assert "calc_appended" in r["warnings"] and r["evidence_status"] == "partial"
    assert any(w.startswith("UNGROUNDED_NUMBER: 12.5%") for w in r["warnings"])
