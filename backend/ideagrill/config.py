"""Settings, read from the project's .env file."""

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

_NUMBERS = {
    "IDEAGRILL_MAX_QUESTIONS": ("max_questions", int),
    "IDEAGRILL_MAX_SEARCHES": ("max_searches", int),
    "IDEAGRILL_MAX_COST_PER_REPORT": ("max_cost_report", float),
    "IDEAGRILL_MAX_COST_PER_DAY": ("max_cost_day", float),
    "IDEAGRILL_MAX_COST_TOTAL": ("max_cost_total", float),
    "IDEAGRILL_TEST_WINDOW_DAYS": ("window_days", int),
}
_TEXT = {"IDEAGRILL_MODEL": "model", "IDEAGRILL_DB": "db_path", "IDEAGRILL_AI": "ai"}
_YES = ("1", "true", "yes", "on")


@dataclass(frozen=True)
class Settings:
    api_key: str = field(default="", repr=False)
    model: str = "claude-sonnet-5-6"
    max_questions: int = 5
    max_searches: int = 10
    max_cost_report: float = 0.50
    max_cost_day: float = 2.00
    max_cost_total: float = 5.00
    window_days: int = 14
    db_path: str = str(ROOT / "data" / "ideagrill.db")
    ai: str = "auto"
    # A copy on the open web: no AI, no key, and nothing kept on the server. See public.py.
    public: bool = False

    @property
    def live(self) -> bool:
        return bool(self.api_key)


def read_env_file(path) -> dict[str, str]:
    path = Path(path)
    if not path.is_file():
        return {}
    values = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, _, value = line.partition("=")
        values[name.strip()] = value.strip().strip("\"'")
    return values


def load(env_file="default", environ=os.environ) -> Settings:
    if env_file == "default":
        chosen = environ.get("IDEAGRILL_ENV_FILE", "")
        env_file = None if chosen == "none" else (chosen or ROOT / ".env")
    from_file = read_env_file(env_file) if env_file else {}

    # The key is taken from the file only. A key that happens to sit in the shell may belong
    # to other work, and only the key the owner put in .env may be spent.
    values = {"api_key": from_file.get("ANTHROPIC_API_KEY", "")}
    for name, (attr, kind) in _NUMBERS.items():
        raw = environ.get(name) or from_file.get(name)
        if raw:
            values[attr] = kind(raw)
    for name, attr in _TEXT.items():
        raw = environ.get(name) or from_file.get(name)
        if raw:
            values[attr] = raw
    values["public"] = (environ.get("IDEAGRILL_PUBLIC") or from_file.get("IDEAGRILL_PUBLIC") or "").lower() in _YES
    return Settings(**values)
