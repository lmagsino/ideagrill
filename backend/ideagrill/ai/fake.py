"""A scripted stand-in for the AI. It makes no network call and costs nothing."""

import copy

from .base import Ask, Brief, Check, Draft, Judgement, Profile, Research, Review, Usage

QUESTIONS = {
    "who": "Who has this problem? Name one kind of person.",
    "now": "What do they do about it today?",
    "pays": "Has anyone paid, or given up time, for something like this? Give me a product and a price.",
    "smallest": "What is the smallest version you could show someone within two weeks?",
    "why_you": "Why are you the one to do this?",
}
PUSH = "That is still too wide. Give me a name, a place or a number."
_TOO_WIDE = {"everyone", "everybody", "anyone", "people", "users", "customers", "all of them", "lots of people"}


def looks_vague(answer: str) -> bool:
    words = answer.strip().lower().rstrip(".!").split()
    if " ".join(words) in _TOO_WIDE:
        return True
    return len(words) < 4 and not any(ch.isdigit() for ch in answer)


class FakeAI:
    def __init__(self, *, skip=(), vague=looks_vague, questions=None, pushes=None, brief=None, person_from_answers=False,
                 research=None, checks=None, judgement=None, tests=None, usage=None):
        self.skip = set(skip)
        self.vague = vague
        self._questions = {**QUESTIONS, **(questions or {})}
        self._pushes = pushes
        self._person_from_answers = person_from_answers
        self._brief = brief
        self._research = research or {}
        self._checks = checks or {}
        self._judgement = judgement
        self._tests = list(tests or [])
        self._usage = usage or {}
        self.calls: list[tuple[str, dict]] = []

    def _used(self, method: str, searches: int = 0) -> Usage:
        base = self._usage.get(method, Usage(input_tokens=100, output_tokens=20))
        return Usage(base.input_tokens, base.output_tokens, searches)

    def ask(self, idea, profile: Profile, turns, topic) -> Ask:
        self.calls.append(("ask", {"idea": idea, "turns": copy.deepcopy(turns), "topic": topic}))
        if topic in self.skip:
            return Ask(skip=True, usage=self._used("ask"))
        return Ask(skip=False, question=self._questions[topic], usage=self._used("ask"))

    def review(self, topic, question, answer) -> Review:
        self.calls.append(("review", {"topic": topic, "question": question, "answer": answer}))
        if self._pushes is not None:
            push = self._pushes.get(topic, "")
            return Review(vague=bool(push), push=push, usage=self._used("review"))
        if self.vague(answer):
            return Review(vague=True, push=PUSH, usage=self._used("review"))
        return Review(vague=False, usage=self._used("review"))

    def brief(self, idea, profile: Profile, turns) -> Brief:
        self.calls.append(("brief", {"idea": idea, "turns": copy.deepcopy(turns)}))
        final = {t["topic"]: (t.get("push_answer") or t.get("answer") or "") for t in turns}
        if self._brief is not None:
            made = copy.deepcopy(self._brief)
            if self._person_from_answers:
                made.person = final.get("who", "")
            made.usage = self._used("brief")
            return made
        person = final.get("who", "")
        return Brief(
            facts=[f"{topic}: {text}" for topic, text in final.items() if text],
            person=person,
            must_be_true=[
                "People have this problem.",
                "Nobody already offers this free or cheaper.",
                "Someone will give money or time for it.",
            ],
            usage=self._used("brief"),
        )

    def research(self, brief, angle, max_searches) -> Research:
        self.calls.append(("research", {"brief": copy.deepcopy(brief), "angle": angle, "max_searches": max_searches}))
        scripted = self._research.get(angle)
        if scripted is None:
            return Research(usage=self._used("research"))
        made = copy.deepcopy(scripted)
        made.queries = made.queries[:max_searches]
        made.usage = self._used("research", searches=len(made.queries))
        return made

    def check(self, claim, quote) -> Check:
        self.calls.append(("check", {"claim": claim, "quote": quote}))
        scripted = self._checks.get(claim)
        if scripted is None:
            return Check(supported=True, tag="said", usage=self._used("check"))
        made = copy.deepcopy(scripted)
        made.usage = self._used("check")
        return made

    def judge(self, brief, profile: Profile, lines, cards) -> Judgement:
        self.calls.append(("judge", {"brief": copy.deepcopy(brief), "lines": copy.deepcopy(lines), "cards": copy.deepcopy(cards)}))
        made = copy.deepcopy(self._judgement) if self._judgement is not None else Judgement()
        made.usage = self._used("judge")
        return made

    def write_test(self, brief, profile: Profile, line, today, last_day, problems) -> Draft:
        self.calls.append(("write_test", {"brief": copy.deepcopy(brief), "line": copy.deepcopy(line), "problems": list(problems)}))
        if self._tests:
            return Draft(plan=copy.deepcopy(self._tests.pop(0)), usage=self._used("write_test"))
        return Draft(
            plan={
                "do": "Describe the idea in two sentences to 10 people who fit, and ask each for a 15-minute call.",
                "max_cost": 0,
                "currency": profile.currency,
                "by": last_day,
                "measure": "say yes to the call",
                "stop_below": 3,
                "out_of": 10,
            },
            usage=self._used("write_test"),
        )
