from datetime import date

from ideagrill.smalltest import outcome, problems

TODAY = date(2026, 12, 29)
BUDGET = 5000.0
LAST_ALLOWED_DAY = "2027-01-12"
ONE_DAY_TOO_LATE = "2027-01-13"


def plan(**changes):
    base = {
        "do": "Send the example report to 10 developers and ask if they want to run their own idea.",
        "max_cost": 0,
        "currency": "PHP",
        "by": LAST_ALLOWED_DAY,
        "measure": "ask to run their own idea",
        "stop_below": 3,
        "out_of": 10,
    }
    return {**base, **changes}


def check(candidate):
    return problems(candidate, budget=BUDGET, currency="PHP", today=TODAY, window_days=14)


def test_a_complete_plan_inside_budget_and_window_passes():
    assert check(plan()) == []


def test_each_missing_part_is_named():
    for part in ("do", "max_cost", "by", "measure", "stop_below"):
        candidate = plan()
        del candidate[part]
        assert any(part in problem for problem in check(candidate)), part


def test_blank_text_counts_as_missing():
    assert check(plan(do="   "))
    assert check(plan(measure=""))


def test_cost_over_budget_is_rejected():
    assert check(plan(max_cost=BUDGET + 1))


def test_cost_equal_to_budget_is_allowed():
    assert check(plan(max_cost=BUDGET)) == []


def test_negative_cost_is_rejected():
    assert check(plan(max_cost=-1))


def test_another_currency_is_rejected():
    assert check(plan(currency="USD"))


def test_a_date_past_the_window_is_rejected():
    assert check(plan(by=ONE_DAY_TOO_LATE))


def test_today_or_earlier_is_rejected():
    assert check(plan(by=TODAY.isoformat()))
    assert check(plan(by="2026-12-01"))


def test_a_date_that_is_not_a_date_is_rejected():
    assert check(plan(by="next week"))


def test_the_stop_number_must_be_a_whole_number_of_one_or_more():
    assert check(plan(stop_below=0))
    assert check(plan(stop_below=2.5))
    assert check(plan(stop_below="three"))


def test_the_stop_number_cannot_be_more_than_the_people_asked():
    assert check(plan(stop_below=11, out_of=10))


def test_the_group_size_is_optional():
    assert check(plan(out_of=None)) == []


def test_a_plan_that_is_not_a_dictionary_is_rejected():
    assert check(None)
    assert check("do something")


def test_the_rule_written_before_the_test_decides_the_outcome():
    assert outcome(stop_below=3, number=2) == "Stop"
    assert outcome(stop_below=3, number=3) == "Continue"
    assert outcome(stop_below=3, number=4) == "Continue"
