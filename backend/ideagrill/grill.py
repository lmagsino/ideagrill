"""The question round: up to five questions, one at a time, one push for a vague answer."""

import re

from .ai.base import TOPICS
from .ctx import Ctx, profile_of, timed

MAX_IDEA = 2000
MAX_ANSWER = 1000

_DONT_KNOW = re.compile(r"^\W*(i\s+(really\s+)?(do\s*n.?t|do not)\s+know|not\s+sure|no\s+idea|idk)\b", re.IGNORECASE)


class NothingToAnswer(Exception):
    pass


def says_dont_know(text: str) -> bool:
    return bool(_DONT_KNOW.match(text or ""))


def start(ctx: Ctx, idea: str, profile) -> dict:
    run_id = ctx.store.new_run(
        idea=idea.strip()[:MAX_IDEA], budget=profile.budget, currency=profile.currency, hours=profile.hours,
        skills=profile.skills.strip(), mode=ctx.mode, model=ctx.settings.model, at=ctx.now().isoformat(timespec="seconds"),
    )
    return {"run": run_id, **_next(ctx, run_id)}


def answer(ctx: Ctx, run_id: str, text: str) -> dict:
    run = ctx.store.run(run_id)
    turns = ctx.store.turns(run_id) if run else []
    waiting = turns[-1] if turns else None
    if not run or run["status"] != "grill" or not waiting:
        raise NothingToAnswer("No question is waiting for an answer.")
    text = text.strip()[:MAX_ANSWER]
    shown = {"n": waiting["n"], "of": ctx.settings.max_questions, "topic": waiting["topic"]}

    if waiting["answer"] is None:
        ctx.store.set_turn(run_id, waiting["n"], answer=text)
        if not says_dont_know(text):
            review, ms = timed(ctx.ai.review, waiting["topic"], waiting["question"], text)
            ctx.record(run_id, "review", "Read the answer", review.usage, ms, data=shown)
            if review.vague and review.push.strip():
                push = review.push.strip()
                ctx.store.set_turn(run_id, waiting["n"], push=push)
                return {"run": run_id, "kind": "push", **shown, "text": push}
    elif waiting["push"] is not None and waiting["push_answer"] is None:
        # Whatever the second answer says, the round moves on: one push per question.
        ctx.store.set_turn(run_id, waiting["n"], push_answer=text)
    else:
        raise NothingToAnswer("No question is waiting for an answer.")
    return {"run": run_id, **_next(ctx, run_id)}


def _next(ctx: Ctx, run_id: str) -> dict:
    run = ctx.store.run(run_id)
    turns = ctx.store.turns(run_id)
    notes = run["notes"] or {}
    skipped = list(notes.get("skipped", []))
    asked = {turn["topic"] for turn in turns}

    if len(turns) < ctx.settings.max_questions:
        for topic in TOPICS:
            if topic in asked or topic in skipped:
                continue
            reply, ms = timed(ctx.ai.ask, run["idea"], profile_of(run), turns, topic)
            question = reply.question.strip()
            if reply.skip or not question:
                skipped.append(topic)
                ctx.record(run_id, "skip", f"Already answered: {topic}", reply.usage, ms)
                continue
            n = ctx.store.add_turn(run_id, topic=topic, question=question)
            ctx.record(run_id, "ask", question, reply.usage, ms, data={"n": n, "topic": topic})
            ctx.store.set_run(run_id, notes={**notes, "skipped": skipped})
            return {"kind": "ask", "n": n, "of": ctx.settings.max_questions, "topic": topic, "text": question}

    ctx.store.set_run(run_id, notes={**notes, "skipped": skipped}, status="ready")
    return {"kind": "research"}
