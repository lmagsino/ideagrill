"""What the app asks of an AI. The real client and the fake one both answer in these shapes."""

from dataclasses import dataclass, field
from typing import Protocol

TOPICS = ("who", "now", "pays", "smallest", "why_you")

ANGLES = (
    ("rivals", "who already does this, and what they charge"),
    ("complaints", "complaints about the existing options"),
    ("signs", "signs people have this problem"),
    ("stopped", "who tried this and stopped"),
    ("against", "the strongest case against"),
)

SIDES = ("for", "against", "context")
TAGS = ("said", "did", "paid")


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    searches: int = 0


@dataclass
class Profile:
    budget: float = 0
    currency: str = "PHP"
    hours: float = 0
    skills: str = ""

    @property
    def given(self) -> bool:
        """False when the person was only asked for the idea. Hours can be 0 in no other case."""
        return self.hours > 0


@dataclass
class Ask:
    skip: bool
    question: str = ""
    usage: Usage = field(default_factory=Usage)


@dataclass
class Review:
    vague: bool
    push: str = ""
    usage: Usage = field(default_factory=Usage)


@dataclass
class Brief:
    """The idea and answers as bare facts. Line 1 of must_be_true says the person has the problem."""

    facts: list[str]
    person: str
    must_be_true: list[str]
    usage: Usage = field(default_factory=Usage)


@dataclass
class Source:
    url: str
    title: str = ""
    page_age: str | None = None


@dataclass
class Finding:
    claim: str
    quote: str
    url: str
    side: str = "context"
    line: int | None = None


@dataclass
class Research:
    queries: list[str] = field(default_factory=list)
    sources: list[Source] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    guesses: list[str] = field(default_factory=list)
    usage: Usage = field(default_factory=Usage)


@dataclass
class Check:
    supported: bool
    tag: str = "said"
    why: str = ""
    usage: Usage = field(default_factory=Usage)


@dataclass
class Judgement:
    """The judge points at cards by number. It does not pick the verdict."""

    existing: list[int] = field(default_factory=list)
    difference: str = ""
    fits: bool = True
    detail: str = ""
    unknowns: list[str] = field(default_factory=list)
    options: list[dict] = field(default_factory=list)
    findings: list[dict] = field(default_factory=list)
    usage: Usage = field(default_factory=Usage)


@dataclass
class Draft:
    plan: dict
    usage: Usage = field(default_factory=Usage)


class AI(Protocol):
    def ask(self, idea: str, profile: Profile, turns: list[dict], topic: str) -> Ask: ...

    def review(self, topic: str, question: str, answer: str) -> Review: ...

    def brief(self, idea: str, profile: Profile, turns: list[dict]) -> Brief: ...

    def research(self, brief: dict, angle: str, max_searches: int) -> Research: ...

    def check(self, claim: str, quote: str) -> Check: ...

    def judge(self, brief: dict, profile: Profile, lines: list[dict], cards: list[dict]) -> Judgement: ...

    def write_test(self, brief: dict, profile: Profile, line: dict, today: str, last_day: str, problems: list[str]) -> Draft: ...
