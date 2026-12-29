from itertools import product

import pytest

from ideagrill.verdict import CHANGE_FIRST, DONT_SPEND, TEST_IT, VERDICTS, Checklist, pick_verdict

PROBLEM_STATES = ("supported", "nothing", "contradicted")
EVERY_CHECKLIST = [
    Checklist(person_named=p, problem=s, differs=d, paid=m, fits=f)
    for p, s, d, m, f in product((True, False), PROBLEM_STATES, (True, False), (True, False), (True, False))
]


def good(**changes):
    base = dict(person_named=True, problem="supported", differs=True, paid=True, fits=True)
    return Checklist(**{**base, **changes})


def test_nobody_named_means_do_not_spend():
    assert pick_verdict(good(person_named=False)) == DONT_SPEND


def test_a_contradicted_problem_means_do_not_spend():
    assert pick_verdict(good(problem="contradicted")) == DONT_SPEND


def test_nothing_found_on_the_problem_is_not_enough_to_stop():
    assert pick_verdict(good(problem="nothing")) == TEST_IT


def test_same_thing_exists_with_no_difference_means_change_first():
    assert pick_verdict(good(differs=False)) == CHANGE_FIRST


def test_smallest_version_over_budget_means_change_first():
    assert pick_verdict(good(fits=False)) == CHANGE_FIRST


def test_anything_else_is_worth_one_test():
    assert pick_verdict(good()) == TEST_IT


def test_do_not_spend_wins_over_change_first():
    assert pick_verdict(good(person_named=False, differs=False, fits=False)) == DONT_SPEND


@pytest.mark.parametrize("checklist", EVERY_CHECKLIST)
def test_every_checklist_gives_one_of_three_verdicts_and_always_the_same_one(checklist):
    first = pick_verdict(checklist)
    assert first in VERDICTS
    assert pick_verdict(checklist) == first


@pytest.mark.parametrize("checklist", EVERY_CHECKLIST)
def test_payment_alone_never_moves_the_verdict(checklist):
    flipped = Checklist(**{**checklist.__dict__, "paid": not checklist.paid})
    assert pick_verdict(flipped) == pick_verdict(checklist)


def test_an_unknown_problem_state_is_refused():
    with pytest.raises(ValueError):
        Checklist(person_named=True, problem="maybe", differs=True, paid=True, fits=True)
