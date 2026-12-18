import pytest

from app.llm.cost import call_cost
from app.qa import numbers
from app.qa.calculator import CalcError, safe_eval


def test_cost_formula_matches_plan_example():
    # PLAN §F.3 / §H.2: Sonnet 5.5 call with 13,820 uncached input, 1,950 cache-read, 1,240 output tokens
    sonnet = call_cost("claude-sonnet-5-5", input_tokens=13820, output_tokens=1240, cached_tokens=1950)
    assert sonnet == pytest.approx(0.040235, abs=1e-6)
    haiku = call_cost("claude-haiku-5-5", input_tokens=412, output_tokens=138)
    assert haiku == pytest.approx(0.0001102, abs=1e-6)
    assert round(sonnet + haiku, 4) == 0.0403


def test_cost_counts_cache_writes_separately():
    # input_tokens excludes cached tokens, so nothing is subtracted
    c = call_cost("claude-sonnet-5-5", input_tokens=1000, output_tokens=0, cache_write_tokens=2000, cached_tokens=3000)
    assert c == pytest.approx((1000 * 2 + 2000 * 2.5 + 3000 * 0.1) / 1e6)


def test_gemini_cost_counts_thinking_as_output_and_uses_dated_prices():
    import datetime as dt

    c = call_cost("gemini-3.8-flash", input_tokens=10_000, output_tokens=500, cached_tokens=4_000, thinking_tokens=1_500,
                  on=dt.date(2026, 12, 19))
    assert c == pytest.approx((10_000 * 0.75 + 4_000 * 0.075 + 2_000 * 3.75) / 1e6)
    later = call_cost("gemini-3.8-flash", input_tokens=10_000, output_tokens=0, on=dt.date(2027, 1, 2))
    assert later == pytest.approx(10_000 * 1.50 / 1e6)


def test_haiku_long_context_tier():
    c = call_cost("claude-haiku-5-5", input_tokens=150_000, output_tokens=1000)
    assert c == pytest.approx((150_000 * 0.5 + 1000 * 2.5) / 1e6)


@pytest.mark.parametrize("text,value", [
    ("₹ 9,60,000", 960000.0), ("1,234,567.5", 1234567.5), ("(1.2)", -1.2), ("Rs. 450", 450.0), ("12.5%", 12.5),
])
def test_extract_numbers(text, value):
    assert numbers.extract_numbers(text)[0].value == value


def test_scale_words_and_refs():
    nums = numbers.extract_numbers("Revenue of INR 24 lakhs in Q4 (Figure 3, page 7)")
    assert [n.value for n in nums] == [24.0]
    assert nums[0].canonical == 2_400_000
    assert numbers.number_in_text(numbers.extract_numbers("2,400,000")[0], "INR 24 lakhs")


def test_rounding_aware_grounding():
    n = numbers.extract_numbers("about 7.1%")[0]
    assert numbers.number_in_text(n, "", calc={"result": 7.14})
    assert not numbers.number_in_text(numbers.extract_numbers("23.5")[0], "values 24 and 19")


def test_safe_eval():
    assert safe_eval("(a - b) / b * 100", {"a": 24, "b": 19.5}) == pytest.approx(23.0769, rel=1e-4)
    assert safe_eval("avg(a, b)", {"a": 2, "b": 4}) == 3
    for bad in ("__import__('os')", "a.b", "open('x')", "c + 1", "2 ** 100"):
        with pytest.raises(CalcError):
            safe_eval(bad, {"a": 1})
