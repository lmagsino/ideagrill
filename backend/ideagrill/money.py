"""What a call costs, and when a run has to stop spending."""

from dataclasses import dataclass

# US dollars per million tokens (input, output), read from the public price list on 29 Dec 2026.
PRICES = {
    "claude-opus-5-6": (4.00, 20.00),
    "claude-sonnet-5-6": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
}
SEARCH_PRICE = 0.01


def cost(model: str, input_tokens: int, output_tokens: int, searches: int) -> float:
    # An unknown model is priced as the dearest known one, so a limit is never under-counted.
    per_input, per_output = PRICES.get(model) or max(PRICES.values())
    return (input_tokens * per_input + output_tokens * per_output) / 1_000_000 + searches * SEARCH_PRICE


def dollars(amount: float) -> str:
    return f"US${amount:.2f}"


@dataclass
class Meter:
    max_searches: int
    max_cost_report: float
    max_cost_day: float
    max_cost_total: float
    spent_today: float = 0.0
    spent_total: float = 0.0
    searches: int = 0
    cost: float = 0.0

    def add(self, amount: float, searches: int = 0) -> None:
        self.cost += amount
        self.searches += searches

    def searches_left(self) -> int:
        return max(0, self.max_searches - self.searches)

    def start_block(self) -> str | None:
        """Why a new live run may not start. A run starts only with room for a whole report."""
        if self.max_cost_day - self.spent_today < self.max_cost_report:
            return f"The daily limit of {dollars(self.max_cost_day)} is reached. Live runs start again tomorrow. The examples still work."
        if self.max_cost_total - self.spent_total < self.max_cost_report:
            return f"The total limit of {dollars(self.max_cost_total)} is reached. Live runs are off until the limit is raised. The examples still work."
        return None

    def research_stop(self, *, next_call: float, reserve: float) -> str | None:
        """Why research must stop now. `reserve` is kept back for the verdict and the test."""
        if self.searches_left() == 0:
            return f"This report used all {self.max_searches} searches."
        after = self.cost + next_call + reserve
        if after > self.max_cost_report:
            return f"This report reached its cost limit of {dollars(self.max_cost_report)}, so research stopped early."
        if self.spent_today + after > self.max_cost_day:
            return f"The daily limit of {dollars(self.max_cost_day)} is reached, so research stopped early."
        if self.spent_total + after > self.max_cost_total:
            return f"The total limit of {dollars(self.max_cost_total)} is reached, so research stopped early."
        return None
