import pytest

from ideagrill.money import SEARCH_PRICE, Meter, cost

MILLION = 1_000_000
REPORT_LIMIT, DAY_LIMIT, TOTAL_LIMIT = 0.50, 2.00, 5.00
SEARCH_LIMIT = 10
ONE_RESEARCH_CALL = 0.05
CLOSING_CALLS = 0.04


def meter(**changes):
    base = dict(max_searches=SEARCH_LIMIT, max_cost_report=REPORT_LIMIT, max_cost_day=DAY_LIMIT, max_cost_total=TOTAL_LIMIT)
    return Meter(**{**base, **changes})


def test_token_prices_follow_the_model():
    assert cost("claude-sonnet-5-6", MILLION, MILLION, 0) == pytest.approx(2.00 + 10.00)
    assert cost("claude-opus-5-6", MILLION, MILLION, 0) == pytest.approx(4.00 + 20.00)
    assert cost("claude-haiku-5-5", MILLION, MILLION, 0) == pytest.approx(0.10 + 0.50)


def test_each_search_costs_a_cent():
    assert cost("claude-sonnet-5-6", 0, 0, 7) == pytest.approx(7 * SEARCH_PRICE)


def test_an_unknown_model_is_priced_as_the_dearest_one():
    assert cost("some-new-model", MILLION, MILLION, 0) == cost("claude-opus-5-6", MILLION, MILLION, 0)


def test_searches_count_down_and_never_go_below_zero():
    m = meter()
    m.add(0.01, searches=4)
    assert m.searches_left() == 6
    m.add(0.01, searches=9)
    assert m.searches_left() == 0


def test_research_goes_on_while_there_is_room():
    assert meter().research_stop(next_call=ONE_RESEARCH_CALL, reserve=CLOSING_CALLS) is None


def test_research_stops_when_the_searches_run_out():
    m = meter()
    m.add(0.02, searches=SEARCH_LIMIT)
    assert "10 searches" in m.research_stop(next_call=ONE_RESEARCH_CALL, reserve=CLOSING_CALLS)


def test_research_stops_before_a_call_that_would_pass_the_report_limit():
    m = meter()
    m.add(REPORT_LIMIT - ONE_RESEARCH_CALL - CLOSING_CALLS + 0.01, searches=2)
    reason = m.research_stop(next_call=ONE_RESEARCH_CALL, reserve=CLOSING_CALLS)
    assert "US$0.50" in reason and "report" in reason


def test_research_stops_before_a_call_that_would_pass_the_daily_limit():
    m = meter(spent_today=DAY_LIMIT - 0.06)
    assert "daily" in m.research_stop(next_call=ONE_RESEARCH_CALL, reserve=CLOSING_CALLS)


def test_research_stops_before_a_call_that_would_pass_the_total_limit():
    m = meter(spent_total=TOTAL_LIMIT - 0.06)
    assert "total" in m.research_stop(next_call=ONE_RESEARCH_CALL, reserve=CLOSING_CALLS)


def test_a_new_live_run_needs_room_for_a_whole_report():
    assert meter().start_block() is None
    assert "daily" in meter(spent_today=DAY_LIMIT - REPORT_LIMIT + 0.01).start_block()
    assert "total" in meter(spent_total=TOTAL_LIMIT - REPORT_LIMIT + 0.01).start_block()
    assert meter(spent_today=DAY_LIMIT - REPORT_LIMIT, spent_total=TOTAL_LIMIT - REPORT_LIMIT).start_block() is None
