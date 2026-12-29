"""What every step of a run needs: the store, the AI, the settings and a clock."""

import time
from dataclasses import dataclass
from datetime import datetime
from typing import Callable

from .ai.base import AI, Profile, Usage
from .config import Settings
from .money import cost
from .store import Store


@dataclass
class Ctx:
    store: Store
    ai: AI
    settings: Settings
    mode: str
    now: Callable[[], datetime] = datetime.now

    def record(self, run_id: str, kind: str, label: str, usage: Usage | None = None, ms: int = 0, data=None) -> int:
        usage = usage or Usage()
        return self.store.add_step(
            run_id, kind, label, data=data, ms=ms,
            input_tokens=usage.input_tokens, output_tokens=usage.output_tokens, searches=usage.searches,
            cost=cost(self.settings.model, usage.input_tokens, usage.output_tokens, usage.searches),
        )


    def call(self, run_id: str, job, *args):
        """Run one AI job and time it. Returns (result, milliseconds)."""
        started = time.perf_counter()
        try:
            return job(*args), int((time.perf_counter() - started) * 1000)
        except Exception as error:
            spent = getattr(error, "usage", None)
            if spent is not None:
                # A call can fail after it was billed. It still counts toward the limits.
                self.record(run_id, "spent", "A call failed after it was billed", spent)
            raise


def profile_of(run: dict) -> Profile:
    return Profile(budget=run["budget"], currency=run["currency"], hours=run["hours"], skills=run["skills"])
