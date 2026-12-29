"""The app with no AI: fixed questions, rule-based pushes and comments, and a rule-written test.

It cannot read meaning and it looks nothing up. Every rule here works on the shape of an answer:
how long it is, whether it holds a number, whether its only nouns are too wide to go and find.
"""

import re
from urllib.parse import quote_plus

from ..grill import says_dont_know
from .base import ANGLES, Ask, Brief, Check, Draft, Judgement, Profile, Research, Review

QUESTIONS = {
    "who": "Who is this for? Name one kind of person: what they do, where they are, roughly how many.",
    "now": "What do they do today without it? Name the tool, the habit or the person they turn to.",
    "pays": "What shows they want it? Name something like it that people already give money or time to, with a rough number.",
    "smallest": "What is the smallest piece of this you could put in front of one of them within two weeks?",
    "why_you": "What do you bring to it? Name a skill, a way to reach these people, or say that you want this yourself.",
}

PUSHES = {
    "who": "That is too wide to go and find. Narrow it with a job, a place or a number, like "
           "\"first-year nursing students in Cebu City\".",
    "now": "Say what they actually do today, even if it is clumsy: a notebook, a spreadsheet, another app, a person "
           "they ask. \"Nothing\" is an answer too, but then say how you know.",
    "pays": "That gives nothing to check. Name one thing they already give money or time to, with a rough "
            "number. If you do not know, say \"I don't know\". That is useful too.",
    "smallest": "Make it smaller and more exact. What would one person see or get within two weeks: a message, a form, "
                "one page, something you do by hand?",
    "why_you": "Say what you have that helps here: a skill, a way to reach these people, or wanting this yourself.",
}

COMMENTS = {
    "who": {
        "fine": "Noted. That is someone you can go and find, so the test can use them.",
        "wide": "Still wide. With nobody particular named there is no one to test this with, and the report says so.",
        "unknown": "Noted as unknown. Until one kind of person is named there is no one to test this with.",
    },
    "now": {
        "fine": "Noted. That is what your idea has to beat.",
        "wide": "Noted, but thin. What they do today is what your idea has to beat, so ask the first person you talk to.",
        "unknown": "Noted as unknown. Ask the first person you talk to what they do today.",
    },
    "pays": {
        "fine": "Noted. Nobody has checked that, so treat it as your claim until a page or a person backs it.",
        "wide": "Noted, but with nothing they already give money or time to, it is a hope, not a sign. The test can aim here.",
        "unknown": "Noted as unknown. This is the most common gap, and the test can aim at it.",
    },
    "smallest": {
        "fine": "Noted. That is small enough to show someone soon. The test comes before you make it.",
        "wide": "Noted, but it is not yet something one person could see in two weeks. Keep cutting until it is.",
        "unknown": "Noted as unknown. The test in the report needs nothing built, so you can still run it.",
    },
    "why_you": {
        "fine": "Noted. That is your head start. The first test does not depend on it.",
        "wide": "Noted. Nothing here says what you bring to it. That does not block a first test.",
        "unknown": "Noted as unknown. It does not block a first test.",
    },
}

LINES = (
    "People have this problem often enough to want it fixed.",
    "What they do about it today is not enough for them.",
    "They cannot already get the same thing free or cheaper.",
    "Someone will give money or time for it.",
)

# One test for each line above. {who} is the person from answer 1.
_TESTS = {
    1: ("Describe the problem, not your idea, in two sentences to 10 people who fit this: {who}. "
        "Ask each one when it last happened to them and what they did about it.",
        "name a time in the last month when it happened"),
    2: ("Ask 10 people who fit this: {who}. What do you use for this today, and what about it annoys you?",
        "name something about today's way that annoys them"),
    3: ("Find the 3 closest existing options with the search links in this report and write down each price. "
        "Then ask 10 people who fit this: {who}. Would you pick the cheapest of those, or this?",
        "pick this over the cheapest existing option"),
    4: ("Offer it to 10 people who fit this: {who}. Before anything is built, ask each one for a small deposit "
        "or for one hour of their time next week.",
        "pay the deposit or give the hour"),
}

_SMALL_WORDS = set("""
a an the all any every most many some lots lot of who that which with in on at for to from and or is are was it its
they them their i my me we our you your do does did have has had this these those there here so very would will can
could should be been being not no yes think really just basically like kind sort about as if then than into over up
set run also too more much such by when what how why am i'm im it's because
""".split())
# Words that carry feeling, not facts. They must not make an answer look specific.
_TONE = set("""
amazing awesome great love loves best huge incredible revolutionary brilliant perfect exciting excited sure obviously
definitely literally totally bad doubt doubts stupid dumb terrible useless idea ideas cares care honestly probably
maybe guess hope hopefully believe
""".split())
_EVERYONE = {"everyone", "everybody", "anyone", "anybody"}
_WIDE = _EVERYONE | {
    "people", "users", "customers", "clients", "consumers", "public", "businesses", "companies", "humans", "folks",
    "individuals", "someone", "somebody", "world", "person", "persons", "user", "customer",
}
_ALL_OF_THEM = re.compile(r"\b(?:all|every|any)\s+(?:of\s+)?(?:the\s+)?(?:people|users|customers|businesses|companies|humans|one|body)\b", re.IGNORECASE)
_MONEY = re.compile(r"[₱$€£]|\b(?:pesos?|php|usd|dollars?|bucks|free|hours?|hrs?|minutes?)\b", re.IGNORECASE)
_CLAUSE = re.compile(r"[!?;:\n]+|\.(?:\s|$)|,\s+|\bbut\b|\bhowever\b|\bthough\b", re.IGNORECASE)
_WORD = re.compile(r"[a-z0-9][a-z0-9']*")
# How many words that say something an answer needs, when it holds no number.
_ENOUGH = {"who": 3, "now": 3, "smallest": 4, "why_you": 1}
MAX_KEY_WORDS = 6
SEARCH = "https://duckduckgo.com/?q="
_QUERIES = {
    "rivals": "{k} alternatives cost",
    "complaints": "{k} reviews complaints",
    "signs": "{k} problem reddit",
    "stopped": '{k} closed OR "shut down" OR "gave up"',
    "against": '{k} "does not work" OR "not worth it"',
}


def _says_something(clause: str, topic: str) -> bool:
    words = _WORD.findall(clause.lower())
    if topic == "who" and (_EVERYONE & set(words) or _ALL_OF_THEM.search(clause)):
        return False
    if any(ch.isdigit() for ch in clause):
        return True
    plain = [w for w in words if w not in _SMALL_WORDS and w not in _TONE and w not in _EVERYONE]
    if topic == "who":
        plain = [w for w in plain if w not in _WIDE]
    return len(plain) >= _ENOUGH[topic]


def vague(topic: str, answer: str) -> bool:
    """True when no part of the answer is specific enough for its question."""
    if topic == "pays":
        return not (any(ch.isdigit() for ch in answer) or _MONEY.search(answer))
    return not any(_says_something(clause, topic) for clause in _CLAUSE.split(answer) if clause.strip())


def comment(topic: str, answer: str) -> str:
    """One plain line on an answer: what it means for the test. Never praise, never a score."""
    kind = "unknown" if says_dont_know(answer) else "wide" if vague(topic, answer) else "fine"
    return COMMENTS[topic][kind]


def key_words(idea: str) -> list[str]:
    words = []
    for word in _WORD.findall(idea.lower()):
        if len(word) > 2 and word not in _SMALL_WORDS and word not in _TONE and word not in words:
            words.append(word)
    return words[:MAX_KEY_WORDS]


def lookups(idea: str) -> list[dict]:
    """One web search for each research angle, for the person to run. The app does not open them."""
    k = " ".join(key_words(idea)) or "idea"
    made = []
    for angle, label in ANGLES:
        query = _QUERIES[angle].format(k=k)
        made.append({"angle": angle, "label": label[:1].upper() + label[1:], "query": query, "url": SEARCH + quote_plus(query)})
    return made


def _final(turns: list[dict]) -> dict[str, str]:
    return {turn["topic"]: (turn.get("push_answer") or turn.get("answer") or "").strip() for turn in turns}


class RulesAI:
    """Answers in the same shapes as an AI, from fixed rules. No network call, no cost."""

    can_search = False

    def ask(self, idea, profile: Profile, turns, topic) -> Ask:
        return Ask(skip=False, question=QUESTIONS[topic])

    def review(self, topic, question, answer) -> Review:
        return Review(vague=True, push=PUSHES[topic]) if vague(topic, answer) else Review(vague=False)

    def comment(self, topic, answer) -> str:
        return comment(topic, answer)

    def lookups(self, idea) -> list[dict]:
        return lookups(idea)

    def brief(self, idea, profile: Profile, turns) -> Brief:
        final = _final(turns)
        who = final.get("who", "")
        named = bool(who) and not says_dont_know(who) and not vague("who", who)
        facts = [f"{topic}: {text}" for topic, text in final.items() if text and not says_dont_know(text)]
        return Brief(facts=facts, person=who.rstrip(".") if named else "", must_be_true=list(LINES))

    def research(self, brief, angle, max_searches) -> Research:
        return Research()

    def check(self, claim, quote) -> Check:
        return Check(supported=True)

    def judge(self, brief, profile: Profile, lines, cards) -> Judgement:
        return Judgement(
            detail="No AI was used, so nothing was looked up. This verdict rests on your own answers only.",
            unknowns=[
                "Whether anyone but you has this problem. Nothing was looked up.",
                "Whether the same thing already exists free or cheaper. Nothing was looked up.",
                "Whether anyone would give money or time for it. Only the test can show that.",
            ],
        )

    def write_test(self, brief, profile: Profile, line, today, last_day, problems) -> Draft:
        do, measure = _TESTS.get(line["n"], _TESTS[1])
        who = brief["person"] or "the kind of person you have in mind"
        return Draft(plan={
            "do": do.format(who=who), "max_cost": 0, "currency": profile.currency, "by": last_day,
            "measure": measure, "stop_below": 3, "out_of": 10,
        })
