from app.qa.analyze import regex_analysis


def test_periods_and_calc_cues():
    a = regex_analysis("By how much did revenue change from Q2 to Q3 FY25, in percent?")
    assert a["needs_calculation"] and "numeric" in a["question_types"]
    assert {"Q2", "Q3 FY25"} <= set(a["periods"]) and not a["possibly_ambiguous"]


def test_underspecified_question_is_flagged():
    assert regex_analysis("What was the growth?")["possibly_ambiguous"]
    assert regex_analysis("How much did it increase?")["possibly_ambiguous"]
    assert not regex_analysis("What was revenue growth in FY25?")["possibly_ambiguous"]
    assert not regex_analysis("What were North region sales?")["possibly_ambiguous"]
    assert not regex_analysis("Who is the CEO?")["possibly_ambiguous"]


def test_sub_queries_for_multi_source_calculations():
    a = regex_analysis("What was the FY25 net profit margin?")
    assert any("total revenue" in q for q in a["sub_queries"]) and any("net profit" in q for q in a["sub_queries"])
    b = regex_analysis("By what percentage did total sales grow from FY24 to FY25?")
    assert any(q.endswith("FY24") for q in b["sub_queries"]) and any(q.endswith("FY25") for q in b["sub_queries"])
    assert regex_analysis("Who is the CEO?")["sub_queries"] == ["Who is the CEO?"]
    assert len(regex_analysis("What share of revenue came from Automotive in FY25 and FY24?")["sub_queries"]) <= 4


def test_months_and_fiscal_periods():
    assert regex_analysis("What was the net profit margin?")["periods"] == []
    assert regex_analysis("How many customers in December FY25?")["periods"] == ["December", "FY25"]
