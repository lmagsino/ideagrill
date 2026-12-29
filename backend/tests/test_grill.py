import pytest
from shared import IDEA, PROFILE

from ideagrill import grill
from ideagrill.ai.base import TOPICS
from ideagrill.ai.fake import PUSH, QUESTIONS, FakeAI

CLEAR = "Developers with a day job and an idea they have not started"
VAGUE = "everyone"
MAX_QUESTIONS = 5


def answer_all(ctx, move, text):
    """Answer every question and push with the same text. Returns each move seen."""
    seen = [move]
    while move["kind"] != "research":
        move = grill.answer(ctx, seen[0]["run"], text)
        seen.append(move)
    return seen


def test_the_first_move_is_the_first_question(make_ctx):
    move = grill.start(make_ctx(FakeAI()), IDEA, PROFILE)
    assert (move["kind"], move["n"], move["of"], move["topic"]) == ("ask", 1, MAX_QUESTIONS, "who")
    assert move["text"] == QUESTIONS["who"]


def test_clear_answers_get_five_questions_in_order_and_no_push(make_ctx, store):
    ctx = make_ctx(FakeAI())
    moves = answer_all(ctx, grill.start(ctx, IDEA, PROFILE), CLEAR)
    assert [m["topic"] for m in moves if m["kind"] == "ask"] == list(TOPICS)
    assert not [m for m in moves if m["kind"] == "push"]
    assert store.run(moves[0]["run"])["status"] == "ready"


def test_a_vague_answer_gets_exactly_one_push(make_ctx, store):
    ctx = make_ctx(FakeAI())
    first = grill.start(ctx, IDEA, PROFILE)
    pushed = grill.answer(ctx, first["run"], VAGUE)
    assert (pushed["kind"], pushed["n"], pushed["text"]) == ("push", 1, PUSH)
    after_push = grill.answer(ctx, first["run"], VAGUE)
    assert (after_push["kind"], after_push["topic"]) == ("ask", "now")
    turn = store.turns(first["run"])[0]
    assert (turn["answer"], turn["push"], turn["push_answer"]) == (VAGUE, PUSH, VAGUE)


def test_vague_answers_all_the_way_never_pass_five_questions_or_one_push_each(make_ctx, store):
    ctx = make_ctx(FakeAI())
    moves = answer_all(ctx, grill.start(ctx, IDEA, PROFILE), VAGUE)
    asks = [m for m in moves if m["kind"] == "ask"]
    pushes = [m for m in moves if m["kind"] == "push"]
    assert len(asks) == MAX_QUESTIONS
    assert sorted(p["n"] for p in pushes) == [1, 2, 3, 4, 5]


@pytest.mark.parametrize("text", ["I don't know", "i dont know yet", "Not sure.", "No idea", "idk"])
def test_i_do_not_know_is_recorded_and_not_pushed(make_ctx, store, text):
    ai = FakeAI()
    ctx = make_ctx(ai)
    first = grill.start(ctx, IDEA, PROFILE)
    move = grill.answer(ctx, first["run"], text)
    assert move["kind"] == "ask" and move["n"] == 2
    assert store.turns(first["run"])[0]["answer"] == text
    assert not [name for name, _ in ai.calls if name == "review"]


def test_a_question_the_idea_already_answers_is_skipped(make_ctx):
    ctx = make_ctx(FakeAI(skip={"who", "pays"}))
    moves = answer_all(ctx, grill.start(ctx, IDEA, PROFILE), CLEAR)
    assert [m["topic"] for m in moves if m["kind"] == "ask"] == ["now", "smallest", "why_you"]


def test_the_question_limit_can_be_lowered(make_ctx):
    ctx = make_ctx(FakeAI(), max_questions=3)
    moves = answer_all(ctx, grill.start(ctx, IDEA, PROFILE), CLEAR)
    assert len([m for m in moves if m["kind"] == "ask"]) == 3


def test_a_long_answer_is_cut_to_the_limit(make_ctx, store):
    ctx = make_ctx(FakeAI())
    first = grill.start(ctx, IDEA, PROFILE)
    grill.answer(ctx, first["run"], "word " * 400)
    assert len(store.turns(first["run"])[0]["answer"]) <= grill.MAX_ANSWER


def test_answering_when_no_question_waits_is_refused(make_ctx):
    ctx = make_ctx(FakeAI())
    moves = answer_all(ctx, grill.start(ctx, IDEA, PROFILE), CLEAR)
    with pytest.raises(grill.NothingToAnswer):
        grill.answer(ctx, moves[0]["run"], CLEAR)
    with pytest.raises(grill.NothingToAnswer):
        grill.answer(ctx, "no-such-run", CLEAR)


def test_every_ai_call_in_the_round_leaves_a_step_with_tokens_and_cost(make_ctx, store):
    ai = FakeAI()
    ctx = make_ctx(ai)
    moves = answer_all(ctx, grill.start(ctx, IDEA, PROFILE), VAGUE)
    run_id = moves[0]["run"]
    with_tokens = [s for s in store.steps(run_id) if s["input_tokens"]]
    assert len(with_tokens) == len(ai.calls)
    assert all(s["cost"] > 0 for s in with_tokens)
    assert store.run(run_id)["cost"] == pytest.approx(sum(s["cost"] for s in with_tokens))


class Flaky(FakeAI):
    """Fails the first call to one job, the way a network error would."""

    def __init__(self, job, usage=None):
        super().__init__()
        self._job, self._failed, self._cost = job, False, usage

    def _maybe_fail(self, job):
        if job == self._job and not self._failed:
            self._failed = True
            error = RuntimeError("network down")
            if self._cost is not None:
                error.usage = self._cost
            raise error

    def ask(self, *args):
        self._maybe_fail("ask")
        return super().ask(*args)

    def review(self, *args):
        self._maybe_fail("review")
        return super().review(*args)


def test_when_reading_an_answer_fails_the_question_stays_open(make_ctx, store):
    ctx = make_ctx(Flaky("review"))
    first = grill.start(ctx, IDEA, PROFILE)
    with pytest.raises(RuntimeError):
        grill.answer(ctx, first["run"], CLEAR)
    assert store.turns(first["run"])[0]["answer"] is None
    assert grill.answer(ctx, first["run"], CLEAR)["n"] == 2


def test_when_the_next_question_fails_the_run_can_carry_on(make_ctx, store):
    ai = Flaky("ask")
    ctx = make_ctx(ai)
    run_id = grill.create(ctx, IDEA, PROFILE)
    with pytest.raises(RuntimeError):
        grill.resume(ctx, run_id)
    move = grill.resume(ctx, run_id)
    assert (move["kind"], move["n"]) == ("ask", 1)
    with pytest.raises(grill.NothingToAnswer):
        grill.resume(ctx, run_id)


def test_a_failed_call_that_was_billed_still_counts(make_ctx, store):
    from ideagrill.ai.base import Usage

    billed = Usage(input_tokens=5000, output_tokens=100)
    ctx = make_ctx(Flaky("review", usage=billed))
    first = grill.start(ctx, IDEA, PROFILE)
    with pytest.raises(RuntimeError):
        grill.answer(ctx, first["run"], CLEAR)
    spent = [step for step in store.steps(first["run"]) if step["kind"] == "spent"]
    assert len(spent) == 1 and spent[0]["input_tokens"] == 5000 and spent[0]["cost"] > 0
