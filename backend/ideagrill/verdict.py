"""The verdict is picked by this table, never by the AI."""

from dataclasses import dataclass

TEST_IT = "Test it"
CHANGE_FIRST = "Change it first"
DONT_SPEND = "Don't spend yet"
VERDICTS = (TEST_IT, CHANGE_FIRST, DONT_SPEND)

PROBLEM_STATES = ("supported", "nothing", "contradicted")


@dataclass(frozen=True)
class Checklist:
    person_named: bool
    problem: str
    differs: bool
    paid: bool
    fits: bool

    def __post_init__(self):
        if self.problem not in PROBLEM_STATES:
            raise ValueError(f"problem must be one of {PROBLEM_STATES}, got {self.problem!r}")


def pick_verdict(checklist: Checklist) -> str:
    if not checklist.person_named or checklist.problem == "contradicted":
        return DONT_SPEND
    if not checklist.differs or not checklist.fits:
        return CHANGE_FIRST
    # "paid" is on the checklist to steer the test, not the verdict.
    return TEST_IT
