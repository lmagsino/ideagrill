"""The web API."""

import json
import threading
import time
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from typing import Annotated

from fastapi import APIRouter, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field, field_validator

from . import bridge, demo, grill, pages, public, report, research, smalltest
from .ai.base import Profile
from .ai.pasted import PastedAI
from .config import ROOT, Settings, load
from .ctx import Ctx
from .money import Meter
from .store import Store
from .web import WEB, Guard, add_page

CURRENCIES = ("PHP", "USD", "EUR", "GBP", "AUD", "CAD", "SGD", "INR")
NO_KEY = "This copy shows the saved examples only."
AI_DOWN = "The AI service did not answer. Nothing was lost. Try again in a moment."
_FIELD_HELP = {
    "idea": "Check the idea: it needs 3 to 2,000 characters.",
    "budget": "Check the budget: it must be zero or more.",
    "hours": "Check the hours: they must be from 0 to 168 a week.",
    "currency": "Check the currency: pick one from the list.",
    "skills": "Check the skills: keep them under 300 characters.",
    "text": "Check the answer: it needs 1 to 1,000 characters.",
    "answers": "Check the answer: it needs 1 to 1,000 characters.",
    "number": "Check the number: it must be a whole number, zero or more.",
    "reply": "Paste the AI chat's whole reply first.",
}
_STREAM_POLL = 0.25
# Seconds to wait before showing each kind of step when a saved example is replayed.
_REPLAY_PAUSE = {"now": 0.9, "search": 0.5, "read": 0.25, "card": 0.7, "guess": 0.4}
_REPLAY_DEFAULT_PAUSE = 0.45
# A live research call with web search can take minutes; past this with no new step the run is treated as stalled.
_STREAM_IDLE_LIMIT = 300


class Idea(BaseModel):
    idea: str = Field(max_length=grill.MAX_IDEA)

    @field_validator("idea")
    @classmethod
    def idea_says_something(cls, value: str) -> str:
        if len(value.strip()) < 3:
            raise ValueError("too short")
        return value


class NewRun(Idea):
    # Only the idea is asked for. Budget and hours stay at 0 unless a caller sends them.
    budget: float = Field(default=0, ge=0, le=1_000_000_000)
    currency: str = "PHP"
    hours: float = Field(default=0, ge=0, le=168)
    skills: str = Field(default="", max_length=300)

    @field_validator("currency")
    @classmethod
    def currency_is_listed(cls, value: str) -> str:
        if value not in CURRENCIES:
            raise ValueError("not listed")
        return value


class Answer(BaseModel):
    text: str = Field(min_length=1, max_length=grill.MAX_ANSWER)


class Play(Idea):
    """Everything the public copy needs to work a talk out again: it keeps none of it."""
    answers: list[Annotated[str, Field(min_length=1, max_length=grill.MAX_ANSWER)]] = Field(default=[], max_length=public.MAX_ANSWERS)


class Pasted(BaseModel):
    reply: str = Field(min_length=1)


class Result(BaseModel):
    number: int = Field(ge=0, le=1_000_000)


def _sse(event: str, data: dict, n: int | None = None) -> str:
    head = f"id: {n}\n" if n is not None else ""
    return f"{head}event: {event}\ndata: {json.dumps(data)}\n\n"


def _in_thread(job) -> None:
    threading.Thread(target=job, daemon=True).start()


def _choose_ai(settings: Settings):
    if settings.ai == "fake":
        sources = demo.read_sources()
        if sources:
            return demo.scripted_ai(sources[0], react_to_answers=True), "fake"
        from .ai.fake import FakeAI
        return FakeAI(), "fake"
    if settings.ai == "demo":
        return None, "demo"
    if settings.live and settings.ai != "rules":
        from .ai.claude import ClaudeAI
        return ClaudeAI(api_key=settings.api_key, model=settings.model), "live"
    from .ai.rules import RulesAI
    return RulesAI(), "rules"


def create_app(settings: Settings | None = None, ai=None, mode: str | None = None, now=datetime.now,
               spawn=_in_thread, examples_dir: Path | None = None, web_dir: Path | None = None,
               read_page=pages.read) -> FastAPI:
    settings = settings or load()
    if settings.public:
        # No key is read and no AI is made, whatever else is set.
        from .ai.rules import RulesAI
        ai, mode = RulesAI(), "rules"
    elif mode is None:
        ai, mode = _choose_ai(settings)
    # The public copy's store is in memory and stays empty: no route that keeps a run is offered there.
    store = Store() if settings.public else Store(settings.db_path)
    ctx = Ctx(store=store, ai=ai, settings=settings, mode=mode, now=now)
    examples = demo.load(examples_dir or demo.EXAMPLES)

    app = FastAPI(title="Idea Grill", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(Guard, public=settings.public)
    app.state.store = store
    # Every route that keeps a run on this computer. The public copy does not offer them.
    kept = APIRouter()

    @app.exception_handler(RequestValidationError)
    async def plain_validation_message(request: Request, error: RequestValidationError):
        fields = [str(part) for item in error.errors() for part in item.get("loc", ())]
        help_text = next((_FIELD_HELP[name] for name in fields if name in _FIELD_HELP), "Check what you typed and try again.")
        return JSONResponse(status_code=422, content={"message": help_text})

    @app.exception_handler(HTTPException)
    async def plain_message(request: Request, error: HTTPException):
        return JSONResponse(status_code=error.status_code, content={"message": error.detail})

    def block() -> str | None:
        """Why a new run may not start right now."""
        if mode == "demo":
            return NO_KEY
        if mode != "live":
            return None
        today = now().date().isoformat()
        return Meter(
            max_searches=settings.max_searches, max_cost_report=settings.max_cost_report,
            max_cost_day=settings.max_cost_day, max_cost_total=settings.max_cost_total,
            spent_today=store.spent(since=today), spent_total=store.spent(),
        ).start_block()

    def run_or_404(run_id: str) -> dict:
        run = store.run(run_id)
        if not run:
            raise HTTPException(404, "That report does not exist.")
        return run

    def with_ai(run_id: str, job):
        try:
            return job()
        except (grill.NothingToAnswer, HTTPException):
            raise
        except Exception:
            # The reply carries the run, so the page can offer "Try again" without losing the answers so far.
            return JSONResponse(status_code=502, content={"message": AI_DOWN, "run": run_id})

    def then_research(run_id: str, move):
        """Start the research in the background once the questions are over. A failed call (not a dict) starts nothing."""
        if isinstance(move, dict) and move.get("kind") == "research":
            def job():
                try:
                    research.run(ctx, run_id)
                except Exception:
                    # research.run has already stored a plain error step and marked the run failed.
                    pass
            spawn(job)
        return move

    @app.get("/api/status")
    def status():
        return {
            "mode": mode,
            "model": settings.model if mode == "live" else None,
            "limits": {"questions": settings.max_questions, "searches": settings.max_searches,
                       "cost_report": settings.max_cost_report, "cost_day": settings.max_cost_day,
                       "cost_total": settings.max_cost_total},
            "spent": {"today": store.spent(since=now().date().isoformat()), "total": store.spent()},
            "block": block(),
            "currencies": list(CURRENCIES),
            "public": settings.public,
        }

    if settings.public:
        @app.post("/api/play")
        def play(body: Play):
            try:
                return public.play(body.idea, body.answers, settings=settings, now=now)
            except public.TooManyAnswers as error:
                raise HTTPException(409, str(error)) from None

    @kept.post("/api/runs")
    def start(body: NewRun):
        stopped = block()
        if stopped:
            raise HTTPException(409, stopped)
        profile = Profile(budget=body.budget, currency=body.currency, hours=body.hours, skills=body.skills)
        run_id = grill.create(ctx, body.idea, profile)
        return then_research(run_id, with_ai(run_id, lambda: grill.resume(ctx, run_id)))

    @kept.post("/api/runs/{run_id}/next")
    def carry_on(run_id: str):
        run_or_404(run_id)
        try:
            return then_research(run_id, with_ai(run_id, lambda: grill.resume(ctx, run_id)))
        except grill.NothingToAnswer as error:
            raise HTTPException(409, str(error))

    @kept.post("/api/runs/{run_id}/answer")
    def answer(run_id: str, body: Answer):
        run_or_404(run_id)
        try:
            return then_research(run_id, with_ai(run_id, lambda: grill.answer(ctx, run_id, body.text)))
        except grill.NothingToAnswer as error:
            raise HTTPException(409, str(error))

    def pasteable(run_id: str) -> dict:
        """The run, when a reply from an AI chat may be pasted into it."""
        run = run_or_404(run_id)
        if mode != "rules" or run["mode"] not in ("rules", "pasted"):
            raise HTTPException(409, "Pasting a reply from an AI chat is for when no AI is set up in this app.")
        if run["status"] not in ("done", "failed") or not run["brief"]:
            raise HTTPException(409, "Finish the questions first. The prompt is written from your answers.")
        return run

    @kept.get("/api/runs/{run_id}/prompt")
    def prompt(run_id: str):
        run = pasteable(run_id)
        return {"prompt": bridge.prompt(run["idea"], store.turns(run_id), run["brief"]["must_be_true"])}

    @kept.post("/api/runs/{run_id}/reply")
    def reply(run_id: str, body: Pasted):
        run = pasteable(run_id)
        try:
            made = bridge.parse(body.reply, len(run["brief"]["must_be_true"]))
        except bridge.Unreadable as problem:
            raise HTTPException(422, str(problem)) from None
        store.redo(run_id, mode="pasted")
        engine = replace(ctx, ai=PastedAI(made, read=read_page))

        def job():
            try:
                research.run(engine, run_id)
            except Exception:
                # research.run has already stored a plain error step and marked the run failed.
                pass
        spawn(job)
        return {"kind": "research", "run": run_id}

    @kept.get("/api/runs/{run_id}/stream")
    def stream(run_id: str, after: int = 0):
        run_or_404(run_id)

        def events():
            seen, searches, cost, idle = 0, 0, 0.0, 0.0
            while True:
                fresh = store.steps(run_id, after=seen)
                for step in fresh:
                    seen = step["n"]
                    searches += step["searches"]
                    cost += step["cost"]
                    if seen > after:
                        yield _sse("step", {"n": step["n"], "kind": step["kind"], "label": step["label"], "data": step["data"],
                                            "totals": {"searches": searches, "cost": cost}}, step["n"])
                state = store.run(run_id)["status"]
                if state in ("done", "failed") and not store.steps(run_id, after=seen):
                    yield _sse("end", {"status": state})
                    return
                idle = 0.0 if fresh else idle + _STREAM_POLL
                if state == "grill" or idle > _STREAM_IDLE_LIMIT:
                    yield _sse("end", {"status": state})
                    return
                time.sleep(_STREAM_POLL)

        return StreamingResponse(events(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    @kept.get("/api/runs/{run_id}")
    def read(run_id: str):
        run_or_404(run_id)
        return report.build(store, run_id)

    @kept.post("/api/runs/{run_id}/result")
    def result(run_id: str, body: Result):
        run = run_or_404(run_id)
        if run["status"] != "done" or not run["test"]:
            raise HTTPException(409, "This report has no test yet.")
        out_of = run["test"].get("out_of")
        if out_of and body.number > out_of:
            raise HTTPException(422, f"The test counts out of {out_of}, so the number can be at most {out_of}.")
        outcome = smalltest.outcome(stop_below=run["test"]["stop_below"], number=body.number)
        store.set_run(run_id, result_number=body.number, result_outcome=outcome)
        return {"number": body.number, "outcome": outcome}

    @kept.get("/api/runs")
    def past():
        return [{k: run[k] for k in ("id", "created_at", "mode", "status", "idea", "verdict", "result_outcome")} for run in store.runs()]

    def example_or_404(slug: str) -> dict:
        if slug not in examples:
            raise HTTPException(404, "That example does not exist.")
        return examples[slug]

    @app.get("/api/examples")
    def list_examples():
        return [demo.summary(example) for example in examples.values()]

    @app.get("/api/examples/{slug}")
    def read_example(slug: str):
        example = example_or_404(slug)
        return {key: example[key] for key in ("slug", "title", "built", "note", "report")}

    @app.get("/api/examples/{slug}/stream")
    def replay_example(slug: str, fast: bool = False):
        steps = demo.research_steps(example_or_404(slug))

        def events():
            searches = 0
            for step in steps:
                if not fast:
                    time.sleep(_REPLAY_PAUSE.get(step["kind"], _REPLAY_DEFAULT_PAUSE))
                searches += step["searches"]
                yield _sse("step", {"n": step["n"], "kind": step["kind"], "label": step["label"], "data": step["data"],
                                    "totals": {"searches": searches, "cost": 0.0}}, step["n"])
            yield _sse("end", {"status": "done"})

        return StreamingResponse(events(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    @app.post("/api/examples/{slug}/result")
    def example_result(slug: str, body: Result):
        test = example_or_404(slug)["report"]["test"]
        if test.get("out_of") and body.number > test["out_of"]:
            raise HTTPException(422, f"The test counts out of {test['out_of']}, so the number can be at most {test['out_of']}.")
        # Nothing is saved: an example belongs to everyone who opens it.
        return {"number": body.number, "outcome": smalltest.outcome(stop_below=test["stop_below"], number=body.number)}

    if not settings.public:
        app.include_router(kept)
    add_page(app, web_dir or WEB)
    return app
