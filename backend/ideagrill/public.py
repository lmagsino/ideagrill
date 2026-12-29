"""The public copy: no AI, and nothing kept on the server.

The browser holds the idea and the answers and sends all of them each time. The talk is worked out again from the
start, in a store that lives in memory for that one request. The rules give the same reply to the same answers, so
the person loses nothing, and no visitor can ever be shown another visitor's idea.
"""

from datetime import datetime

from . import grill, report, research
from .ai.base import Profile
from .ai.rules import RulesAI
from .config import Settings
from .ctx import Ctx
from .store import Store

# One answer for each question and one more for each push.
MAX_ANSWERS = 2 * 5


class TooManyAnswers(Exception):
    pass


def play(idea: str, answers: list[str], *, settings: Settings, now=datetime.now) -> dict:
    """The reply to the last answer, the run as it stands, and every step so far."""
    store = Store()
    try:
        ctx = Ctx(store=store, ai=RulesAI(), settings=settings, mode="rules", now=now)
        run_id = grill.create(ctx, idea, Profile())
        move = grill.resume(ctx, run_id)
        for text in answers:
            if move["kind"] == "research":
                raise TooManyAnswers("The questions are over. There is nothing left to answer.")
            move = grill.answer(ctx, run_id, text)
        if move["kind"] == "research":
            research.run(ctx, run_id)
        return {"move": move, "report": report.build(store, run_id), "steps": _as_sent(store.steps(run_id))}
    finally:
        store.close()


def _as_sent(steps: list[dict]) -> list[dict]:
    """The steps in the shape the page gets them from a run that is followed live."""
    sent, searches, cost = [], 0, 0.0
    for step in steps:
        searches += step["searches"]
        cost += step["cost"]
        sent.append({"n": step["n"], "kind": step["kind"], "label": step["label"], "data": step["data"],
                     "totals": {"searches": searches, "cost": cost}})
    return sent
