"""The question round: up to five questions, one at a time, one push for a vague answer."""

import re

from .ai.base import TOPICS
from .ctx import Ctx, profile_of

MAX_IDEA = 2000
MAX_ANSWER = 1000

_DONT_KNOW = re.compile(r"^\W*(i\s+(really\s+)?(do\s*n.?t|do not)\s+know|not\s+sure|no\s+idea|idk)\b", re.IGNORECASE)


class NothingToAnswer(Exception):
    pass


def says_dont_know(text: str) -> bool:
    return bool(_DONT_KNOW.match(text or ""))


def create(ctx: Ctx, idea: str, profile) -> str:
    return ctx.store.new_run(
        idea=idea.strip()[:MAX_IDEA], budget=profile.budget, currency=profile.currency, hours=profile.hours,
        skills=profile.skills.strip(), mode=ctx.mode, model=ctx.settings.model, at=ctx.now().isoformat(timespec="seconds"),
    )


def start(ctx: Ctx, idea: str, profile) -> dict:
    return resume(ctx, create(ctx, idea, profile))


def resume(ctx: Ctx, run_id: str) -> dict:
    """Ask the next question. Also the way back in after an AI call failed part-way."""
    run = ctx.store.run(run_id)
    turns = ctx.store.turns(run_id) if run else []
    if not run or run["status"] != "grill" or (turns and _open(turns[-1])):
        raise NothingToAnswer("There is nothing to continue.")
    return {"run": run_id, **_next(ctx, run_id)}


def _open(turn: dict) -> bool:
    return turn["answer"] is None or (turn["push"] is not None and turn["push_answer"] is None)


def answer(ctx: Ctx, run_id: str, text: str) -> dict:
    run = ctx.store.run(run_id)
    turns = ctx.store.turns(run_id) if run else []
    waiting = turns[-1] if turns else None
    if not run or run["status"] != "grill" or not waiting or not _open(waiting):
        raise NothingToAnswer("No question is waiting for an answer.")
    text = text.strip()[:MAX_ANSWER]
    shown = {"n": waiting["n"], "of": ctx.settings.max_questions, "topic": waiting["topic"]}

    if waiting["answer"] is None:
        push = ""
        if not says_dont_know(text):
            # The answer is stored only after it was read, so a failed call leaves the question open to answer again.
            review, ms = ctx.call(run_id, ctx.ai.review, waiting["topic"], waiting["question"], text)
            ctx.record(run_id, "review", "Read the answer", review.usage, ms, data=shown)
            push = review.push.strip() if review.vague else ""
        if push:
            ctx.store.set_turn(run_id, waiting["n"], answer=text, push=push)
            return {"run": run_id, "kind": "push", **shown, "text": push}
        ctx.store.set_turn(run_id, waiting["n"], answer=text)
    else:
        # Whatever the second answer says, the round moves on: one push per question.
        ctx.store.set_turn(run_id, waiting["n"], push_answer=text)
    move = {"run": run_id, **_next(ctx, run_id)}
    # Looked up on the class: a stand-in AI may answer every attribute on the instance.
    if callable(getattr(type(ctx.ai), "comment", None)):
        move["comment"] = ctx.ai.comment(waiting["topic"], text)
    return move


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
            reply, ms = ctx.call(run_id, ctx.ai.ask, run["idea"], profile_of(run), turns, topic)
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
