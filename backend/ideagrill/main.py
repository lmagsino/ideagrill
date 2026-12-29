"""The web API."""

import json
import threading
import time
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field, field_validator

from . import grill, report, research, smalltest
from .ai.base import Profile
from .config import ROOT, Settings, load
from .ctx import Ctx
from .money import Meter
from .store import Store

CURRENCIES = ("PHP", "USD", "EUR", "GBP", "AUD", "CAD", "SGD", "INR")
NO_KEY = "No API key is set, so only the saved examples work. Put your key in .env to grill your own idea."
_FIELD_HELP = {
    "idea": "Check the idea: it needs 3 to 2,000 characters.",
    "budget": "Check the budget: it must be zero or more.",
    "hours": "Check the hours: they must be more than 0 and at most 168 a week.",
    "currency": "Check the currency: pick one from the list.",
    "skills": "Check the skills: keep them under 300 characters.",
    "text": "Check the answer: it needs 1 to 1,000 characters.",
    "number": "Check the number: it must be a whole number, zero or more.",
}
_STREAM_POLL = 0.25
# A live research call with web search can take minutes; past this with no new step the run is treated as stalled.
_STREAM_IDLE_LIMIT = 300


class NewRun(BaseModel):
    idea: str = Field(max_length=grill.MAX_IDEA)
    budget: float = Field(ge=0, le=1_000_000_000)
    currency: str = "PHP"
    hours: float = Field(gt=0, le=168)
    skills: str = Field(default="", max_length=300)

    @field_validator("idea")
    @classmethod
    def idea_says_something(cls, value: str) -> str:
        if len(value.strip()) < 3:
            raise ValueError("too short")
        return value

    @field_validator("currency")
    @classmethod
    def currency_is_listed(cls, value: str) -> str:
        if value not in CURRENCIES:
            raise ValueError("not listed")
        return value


class Answer(BaseModel):
    text: str = Field(min_length=1, max_length=grill.MAX_ANSWER)


class Result(BaseModel):
    number: int = Field(ge=0, le=1_000_000)


def _sse(event: str, data: dict, n: int | None = None) -> str:
    head = f"id: {n}\n" if n is not None else ""
    return f"{head}event: {event}\ndata: {json.dumps(data)}\n\n"


def _in_thread(job) -> None:
    threading.Thread(target=job, daemon=True).start()


def _choose_ai(settings: Settings):
    if settings.ai == "fake":
        from .ai.fake import FakeAI
        return FakeAI(), "fake"
    if settings.live:
        from .ai.claude import ClaudeAI
        return ClaudeAI(api_key=settings.api_key, model=settings.model), "live"
    return None, "demo"


def create_app(settings: Settings | None = None, ai=None, mode: str | None = None, now=datetime.now,
               spawn=_in_thread, examples_dir: Path | None = None) -> FastAPI:
    settings = settings or load()
    if mode is None:
        ai, mode = _choose_ai(settings)
    store = Store(settings.db_path)
    ctx = Ctx(store=store, ai=ai, settings=settings, mode=mode, now=now)

    app = FastAPI(title="Idea Grill", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.store = store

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
        }

    @app.post("/api/runs")
    def start(body: NewRun):
        stopped = block()
        if stopped:
            raise HTTPException(409, stopped)
        profile = Profile(budget=body.budget, currency=body.currency, hours=body.hours, skills=body.skills)
        return grill.start(ctx, body.idea, profile)

    @app.post("/api/runs/{run_id}/answer")
    def answer(run_id: str, body: Answer):
        run_or_404(run_id)
        try:
            move = grill.answer(ctx, run_id, body.text)
        except grill.NothingToAnswer as error:
            raise HTTPException(409, str(error))
        if move["kind"] == "research":
            def job():
                try:
                    research.run(ctx, run_id)
                except Exception:
                    # research.run has already stored a plain error step and marked the run failed.
                    pass
            spawn(job)
        return move

    @app.get("/api/runs/{run_id}/stream")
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

    @app.get("/api/runs/{run_id}")
    def read(run_id: str):
        run_or_404(run_id)
        return report.build(store, run_id)

    @app.post("/api/runs/{run_id}/result")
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

    @app.get("/api/runs")
    def past():
        return [{k: run[k] for k in ("id", "created_at", "mode", "status", "idea", "verdict", "result_outcome")} for run in store.runs()]

    return app
