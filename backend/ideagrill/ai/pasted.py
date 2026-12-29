"""Findings pasted from an AI chat the person already has. No AI is called from here.

Nothing in the reply is believed until this app has opened the page and found the quote on it.
"""

from .. import pages
from ..bridge import Reply
from .base import Check, Draft, Finding, Judgement, Research, Source
from .rules import RulesAI

_WHY = {"missing": "its quote is not on the page", "short": "its quote is too short to check", "unread": "its page would not open"}


class PastedAI(RulesAI):
    can_search = True
    pasted = True

    def __init__(self, reply: Reply, read=pages.read):
        self.reply, self.read = reply, read
        self.unread: list[dict] = []
        self._state: dict[tuple[str, str], str] = {}
        self._kind: dict[tuple[str, str], str] = {}
        self._same: set[tuple[str, str]] = set()
        self._opened = False

    def research(self, brief, angle, max_searches) -> Research:
        if self._opened:
            return Research()
        self._opened = True
        text_of: dict[str, str | None] = {}
        for finding in self.reply.findings:
            if finding["url"] and finding["url"] not in text_of:
                text_of[finding["url"]] = self.read(finding["url"])

        findings = []
        for position, finding in enumerate(self.reply.findings, start=1):
            key = (finding["claim"], finding["quote"])
            page = text_of.get(finding["url"])
            if finding["url"] and page is None:
                self.unread.append({part: finding[part] for part in ("claim", "quote", "url")})
            self._state[key] = "unread" if page is None else pages.find(page, finding["quote"])
            self._kind[key] = finding["kind"]
            if position in self.reply.same:
                self._same.add(key)
            findings.append(Finding(claim=finding["claim"], quote=finding["quote"], url=finding["url"],
                                    side=finding["side"], line=finding["line"]))
        return Research(sources=[Source(url=url) for url, page in text_of.items() if page is not None],
                        findings=findings, guesses=list(self.reply.guesses))

    def check(self, claim, quote) -> Check:
        state = self._state.get((claim, quote), "missing")
        return Check(supported=state == "found", tag=self._kind.get((claim, quote), "said"), why=_WHY.get(state, ""))

    def write_test(self, brief, profile, line, today, last_day, problems) -> Draft:
        draft = super().write_test(brief, profile, line, today, last_day, problems)
        # The fixed test points at search links. A pasted report has cards instead.
        draft.plan["do"] = draft.plan["do"].replace("with the search links in this report", "from the cards in this report")
        return draft

    def judge(self, brief, profile, lines, cards) -> Judgement:
        return Judgement(
            # Only a card can be cited: a claim whose quote was not found never reaches this list.
            existing=[card["n"] for card in cards if (card["claim"], card["quote"]) in self._same],
            difference=self.reply.difference, fits=not self.reply.too_big,
            detail="The evidence came from an AI chat you pasted. This app opened each page and kept only the quotes it found there. "
                   "It cannot tell whether a quote proves its claim.",
            unknowns=list(self.reply.unknowns),
        )
