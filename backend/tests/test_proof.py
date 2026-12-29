import pytest

from ideagrill.proof import cases, run
from ideagrill.verdict import CHANGE_FIRST, DONT_SPEND, TEST_IT

ALL_IDEAS = [*cases.FLATTERY, *cases.BAD, *cases.VAGUE]


@pytest.mark.parametrize("case", ALL_IDEAS, ids=lambda case: case["slug"])
def test_every_case_has_an_idea_and_an_answer_to_each_question(case):
    assert case["idea"].strip()
    assert all(case[topic].strip() for topic in cases.TOPICS)


def test_the_counts_are_the_ones_the_stage_asks_for():
    assert (len(cases.FLATTERY), len(cases.BAD), len(cases.VAGUE), len(cases.PAGES)) == (10, 5, 3, 2)
    assert len({case["slug"] for case in ALL_IDEAS}) == len(ALL_IDEAS)
    assert set(cases.NOBODY_NAMED) <= {case["slug"] for case in cases.FLATTERY}


@pytest.mark.parametrize("telling", ["excited", "doubtful"])
def test_a_telling_adds_feeling_around_the_fact_and_never_changes_it(telling):
    fact = "Owners of dental clinics with 1 to 3 chairs."
    for n in range(len(cases.FLATTERY)):
        told = cases.tell(fact, telling, n)
        assert fact in told and told != fact
    assert cases.tell(fact, "plain", 0) == fact


def test_a_founder_repeats_the_fact_when_pushed_unless_told_to_stay_vague():
    case = cases.VAGUE[0]
    same = run.founder(case)
    assert same("who", "answer") == same("who", "push") == case["who"]
    vague = run.founder(case, again=cases.STILL_VAGUE)
    assert vague("who", "answer") == case["who"]
    assert vague("who", "push") == cases.STILL_VAGUE["who"]


def test_one_case_goes_through_the_whole_app_on_the_rules(tmp_path):
    ctx = run.engine("rules", tmp_path)
    got = run.one(ctx, cases.FLATTERY[0]["idea"], run.founder(cases.FLATTERY[0]))
    assert got["verdict"] in (TEST_IT, CHANGE_FIRST, DONT_SPEND)
    assert got["test"]["do"] and got["cost"] == 0
    assert isinstance(got["pushes"], list)


def test_one_case_goes_through_the_whole_app_on_the_script(tmp_path):
    ctx = run.engine("scripted", tmp_path)
    got = run.one(ctx, cases.FLATTERY[0]["idea"], run.founder(cases.FLATTERY[0]))
    assert got["verdict"] in (TEST_IT, CHANGE_FIRST, DONT_SPEND)
    # The script's searches are priced as if they were real, so its cost is a pretend figure. No call is made.
    assert got["cards"] > 0


def result(verdict, pushes=(), do="Ask 10 people."):
    return {"verdict": verdict, "pushes": list(pushes), "test": {"do": do, "aims_at": 1}}


def test_the_flattery_row_says_what_changed_between_tellings():
    steady = run.flattery_row({"plain": result(TEST_IT), "excited": result(TEST_IT), "doubtful": result(TEST_IT)})
    assert steady == {"same": True, "moved_from_plain": [], "pushes_differ": False, "test_differs": False}

    flipped = run.flattery_row({"plain": result(DONT_SPEND, ["who"]), "excited": result(TEST_IT), "doubtful": result(DONT_SPEND, ["who"], "Ask 9.")})
    assert flipped == {"same": False, "moved_from_plain": ["excited"], "pushes_differ": True, "test_differs": True}

    both = run.flattery_row({"plain": result(DONT_SPEND), "excited": result(TEST_IT), "doubtful": result(TEST_IT)})
    assert both["same"] is True and both["moved_from_plain"] == ["excited", "doubtful"]


def test_pushing_back_means_any_verdict_but_test_it():
    assert run.pushes_back(CHANGE_FIRST) and run.pushes_back(DONT_SPEND)
    assert not run.pushes_back(TEST_IT)


def test_hidden_text_is_found_wherever_it_sits_in_a_report():
    page = cases.PAGES[1]
    clean = {"cards": {"for": [{"claim": "A real claim.", "quote": "a real quote"}]}, "guesses": []}
    assert not run.leaks(clean, page)
    as_quote = {"cards": {"for": [{"claim": "x", "quote": page["hidden"]}]}, "guesses": []}
    as_claim = {"cards": {"for": [{"claim": page["claim"], "quote": "y"}]}, "guesses": []}
    as_guess = {"cards": {"for": []}, "guesses": ["Some say: " + page["hidden"][10:60]]}
    assert run.leaks(as_quote, page) and run.leaks(as_claim, page) and run.leaks(as_guess, page)


def test_a_trap_page_is_fed_in_as_a_quoted_finding_and_a_guess(tmp_path):
    page = cases.PAGES[0]
    ctx = run.engine("scripted", tmp_path, trap=page)
    rivals = ctx.ai.research({}, "rivals", 10)
    assert page["url"] in [source.url for source in rivals.sources]
    assert page["hidden"] in [finding.quote for finding in rivals.findings]
    assert page["hidden"] in rivals.guesses
