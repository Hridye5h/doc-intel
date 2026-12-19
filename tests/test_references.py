import pytest

from app.qa import references

CHART = {"element_id": "e_c", "element_type": "chart", "label": "Figure 3", "page": 7, "bbox": [50, 300, 550, 600],
         "text": "Figure 3 - Quarterly revenue (bar chart). Data: Q1 18; Q2 21; Q3 19.5; Q4 24"}
TABLE = {"element_id": "e_t", "element_type": "table", "label": "Table 2", "page": 7, "bbox": [50, 650, 550, 800],
         "text": "Department | Headcount / Sales | 120 / Operations | 420"}
PARA = {"element_id": "e_p", "page": 7, "bbox": [56, 84, 526, 99], "label": None}


@pytest.fixture(autouse=True)
def page_elements(monkeypatch):
    monkeypatch.setattr(references.repo, "get_elements", lambda doc_id, page=None: [CHART, TABLE] if page == 7 else [])


def refs(evidence, answer):
    return references.source_references("d_x", evidence, answer)


def test_label_named_in_answer():
    out, added = refs([{**PARA, "quote": "Revenue peaked in Q4"}], "Q4 had the highest revenue (Figure 3).")
    assert out == ["Figure 3"] and added[0]["why"] == "named_in_answer"


def test_sentence_restating_the_chart_data():
    out, added = refs([{**PARA, "quote": "Revenue peaked in Q4 at INR 24 lakhs"}], "Q4, at INR 24 lakhs.")
    assert out == ["Figure 3"] and added[0]["why"] == "data_supports_answer"


def test_quote_inside_region_and_caption():
    inside = {**PARA, "element_id": "e_in", "bbox": [100, 400, 200, 420], "quote": "Q4"}
    assert refs([inside], "Q4.")[0] == ["Figure 3"]
    caption = {**PARA, "element_id": "e_cap", "text": "Fig. 3: Quarterly revenue, FY25", "quote": "Quarterly revenue"}
    assert refs([caption], "Revenue by quarter.")[1][0]["why"] == "caption_cited"


def test_direct_citation_kept_once_and_unrelated_labels_not_added():
    out, added = refs([{**CHART, "quote": "Q4 24"}], "Q4 (Figure 3).")
    assert out == ["Figure 3"] and added == []
    out, _ = refs([{**PARA, "quote": "The company has 1,240 employees"}], "1,240 employees.")
    assert out == []  # 1,240 is in neither the chart nor the table
