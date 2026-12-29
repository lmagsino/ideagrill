"""Checks on the one cheap test a report gives. An invalid plan is never shown."""

from datetime import date, timedelta
from numbers import Real


def _is_number(value) -> bool:
    return isinstance(value, Real) and not isinstance(value, bool)


def problems(plan, *, budget: float, currency: str, today: date, window_days: int) -> list[str]:
    if not isinstance(plan, dict):
        return ["the plan is missing"]
    found = []

    for part in ("do", "measure"):
        if not isinstance(plan.get(part), str) or not plan[part].strip():
            found.append(f"{part} is missing")

    cost = plan.get("max_cost")
    if not _is_number(cost):
        found.append("max_cost is missing")
    elif cost < 0:
        found.append("max_cost is below zero")
    elif cost > budget:
        found.append(f"max_cost {cost:g} is more than the budget {budget:g}" if budget else "max_cost must be 0: no budget was given, so the test must cost nothing")
    if plan.get("currency", currency) != currency:
        found.append(f"currency must be {currency}")

    last_day = today + timedelta(days=window_days)
    try:
        by = date.fromisoformat(str(plan.get("by")))
    except ValueError:
        found.append("by is missing or is not a date like 2027-01-12")
    else:
        if by <= today:
            found.append("by must be after today")
        elif by > last_day:
            found.append(f"by must be on or before {last_day.isoformat()}")

    stop_below = plan.get("stop_below")
    if not isinstance(stop_below, int) or isinstance(stop_below, bool) or stop_below < 1:
        found.append("stop_below is missing or is not a whole number of 1 or more")
    else:
        out_of = plan.get("out_of")
        if out_of is not None and (not isinstance(out_of, int) or isinstance(out_of, bool) or out_of < stop_below):
            found.append("out_of must be a whole number that is at least stop_below")
    return found


def outcome(*, stop_below: int, number: int) -> str:
    return "Stop" if number < stop_below else "Continue"
