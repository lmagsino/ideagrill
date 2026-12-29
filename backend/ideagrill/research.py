"""From the answers to a finished report: brief, research, check, verdict, test."""

from datetime import timedelta
from urllib.parse import urlparse

from . import smalltest
from .ai.base import ANGLES, TAGS, Usage
from .ctx import Ctx, profile_of
from .grill import says_dont_know
from .guard import gives_instructions, scores_or_predicts
from .money import Meter, cost
from .verdict import CHANGE_FIRST, DONT_SPEND, Checklist, pick_verdict

SEARCHES_PER_ANGLE = 2
MAX_LINES = 5
MAX_GUESSES = 6
MAX_OPTIONS = 5
MAX_FINDINGS = 5
MAX_UNKNOWNS = 4
MAX_TEXT = 300

# Token guesses used only to decide whether one more call still fits under a limit.
_CLOSING_CALLS = (8000, 2500)
_FIRST_RESEARCH_CALL = (30000, 1500)

_NOBODY_IN_PARTICULAR = {
    "everyone", "everybody", "anyone", "anybody", "people", "users", "customers", "consumers", "the public",
    "all", "businesses", "companies", "someone", "somebody", "individuals", "humans", "the world",
}
_WEAKEST_FIRST = ("contradicted", "not found", "disputed", "words only", "supported")


class NotReady(Exception):
    pass


def domain_of(url: str) -> str:
    host = urlparse(url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


def money_text(amount: float, currency: str) -> str:
    sign = {"PHP": "₱", "USD": "$"}.get(currency, f"{currency} ")
    return f"{sign}{amount:,.0f}" if float(amount).is_integer() else f"{sign}{amount:,.2f}"


def cards_phrase(numbers: list[int]) -> str:
    numbers = sorted(numbers)
    if not numbers:
        return "no card"
    if len(numbers) == 1:
        return f"card {numbers[0]}"
    return "cards " + ", ".join(str(n) for n in numbers[:-1]) + f" and {numbers[-1]}"


def is_named(person: str) -> bool:
    cleaned = (person or "").strip().lower().strip(".!")
    return bool(cleaned) and cleaned not in _NOBODY_IN_PARTICULAR and not says_dont_know(cleaned)


def standing(cards: list[dict]) -> str:
    """Where one "must be true" line stands, from the checked cards tied to it."""
    in_favour = [c for c in cards if c["side"] == "for"]
    opposed = [c for c in cards if c["side"] == "against"]
    if in_favour and opposed:
        return "disputed"
    if opposed:
        return "contradicted"
    if not in_favour:
        return "not found"
    return "supported" if any(c["tag"] in ("did", "paid") for c in in_favour) else "words only"


def _clean(text, limit=MAX_TEXT) -> str:
    """AI-written text that may be shown. Empty when it scores, predicts or reads like an instruction."""
    text = " ".join(str(text or "").split())[:limit]
    return "" if scores_or_predicts(text) or gives_instructions(text) else text


def run(ctx: Ctx, run_id: str) -> None:
    try:
        _run(ctx, run_id)
    except NotReady:
        raise
    except Exception as error:
        # The message is fixed on purpose: an exception's own text can carry request details.
        ctx.record(run_id, "error", "The run stopped because the AI service did not answer as expected. You can start again.",
                   data={"error": type(error).__name__})
        ctx.store.set_run(run_id, status="failed")
        raise


def _run(ctx: Ctx, run_id: str) -> None:
    store, ai, settings = ctx.store, ctx.ai, ctx.settings
    run_row = store.run(run_id)
    if not run_row or run_row["status"] != "ready":
        raise NotReady("The questions are not finished, or the research already ran.")
    store.set_run(run_id, status="research")

    profile = profile_of(run_row)
    turns = store.turns(run_id)
    today = ctx.now().date()
    last_day = today + timedelta(days=settings.window_days)
    notes = dict(run_row["notes"] or {})
    limits_hit: list[str] = []

    live = run_row["mode"] == "live"
    already = run_row["cost"]
    meter = Meter(
        max_searches=settings.max_searches, max_cost_report=settings.max_cost_report,
        max_cost_day=settings.max_cost_day, max_cost_total=settings.max_cost_total,
        spent_today=(store.spent(since=today.isoformat()) - already) if live else 0.0,
        spent_total=(store.spent() - already) if live else 0.0,
        cost=already,
    )

    def priced(usage: Usage) -> float:
        return cost(settings.model, usage.input_tokens, usage.output_tokens, usage.searches)

    def note(kind, label, usage=None, ms=0, data=None) -> int:
        if usage is not None:
            meter.add(priced(usage), usage.searches)
        return ctx.record(run_id, kind, label, usage, ms, data)

    def now(label: str) -> None:
        # Steps are stored when a call returns. This one goes in first, so the live page is never silent for a minute.
        ctx.record(run_id, "now", label)

    # An engine with no AI cannot search. Looked up on the class: a stand-in may answer every attribute.
    can_search = getattr(type(ai), "can_search", True)
    # A pasted reply is read in one pass: this app opens the pages it names and searches nothing.
    pasted = getattr(type(ai), "pasted", False)
    angles = (("pasted", "the pages your pasted reply names"),) if pasted else ANGLES

    # 1. The plain brief. Nothing after this line is shown the person's own wording.
    now("Rewriting your answers as plain facts" if can_search else "Listing your answers as plain facts")
    made, ms = ctx.call(run_id, ai.brief, run_row["idea"], profile, turns)
    lines = [" ".join(line.split()) for line in made.must_be_true if line and line.strip() and not gives_instructions(line)]
    lines = lines[:MAX_LINES] or ["People have this problem."]
    brief = {
        "facts": [" ".join(fact.split()) for fact in made.facts if fact and fact.strip()],
        "person": " ".join((made.person or "").split()),
        "must_be_true": lines,
    }
    store.set_run(run_id, brief=brief)
    store.set_assumptions(run_id, lines)
    note("brief", "Wrote the plain brief", made.usage, ms, data=brief)

    # 2. Research, one angle at a time, so the limits are checked between calls.
    reserve = cost(settings.model, *_CLOSING_CALLS, 0)
    next_call = cost(settings.model, *_FIRST_RESEARCH_CALL, SEARCHES_PER_ANGLE)
    guesses: list[str] = []
    supported: list[dict] = []
    rejected = 0

    def guess(text: str, why: str, usage=None, ms=0) -> None:
        text = " ".join(text.split())
        if text and text not in guesses:
            guesses.append(text)
        note("guess", text, usage, ms, data={"why": why})

    if not can_search:
        notes["lookups"] = ai.lookups(run_row["idea"])
        note("manual", "No AI is set up, so nothing was looked up. The report lists searches you can run yourself.",
             data={"lookups": notes["lookups"]})

    for angle, label in angles if can_search else ():
        stop = meter.research_stop(next_call=next_call, reserve=reserve)
        if stop:
            limits_hit.append(stop)
            note("limit", stop)
            break
        allowed = min(SEARCHES_PER_ANGLE, meter.searches_left())
        now(f"Opening {label}" if pasted else f"Searching the web: {label}")
        found, ms = ctx.call(run_id, ai.research, brief, angle, allowed)
        note("pages" if pasted else "angle", f"Opened {label}" if pasted else label, found.usage, ms,
             data={"angle": angle, "searches_allowed": allowed})
        next_call = max(next_call, priced(found.usage))

        for query in found.queries:
            note("search", query)
        returned = {}
        for source in found.sources:
            if not source.url:
                continue
            n = store.add_source(run_id, url=source.url, title=source.title, page_age=source.page_age)
            returned[source.url] = {"n": n, "url": source.url, "title": source.title, "page_age": source.page_age}
            note("read", f"{domain_of(source.url)} · {source.page_age or source.title or 'page'}", data=returned[source.url])

        if found.findings:
            now("Looking for each quote on its page" if pasted else "Checking each quote against its claim")
        for finding in found.findings:
            claim, quote = " ".join((finding.claim or "").split()), (finding.quote or "").strip()
            if gives_instructions(claim) or gives_instructions(quote):
                note("blocked", "A page tried to give instructions. It was ignored.", data={"domain": domain_of(finding.url or "")})
                continue
            source = returned.get(finding.url)
            # Rule 3: a link or a quote that search did not return is never shown as evidence.
            if not claim:
                continue
            if not source or not quote:
                guess(claim, "no source")
                continue
            checked, ms = ctx.call(run_id, ai.check, claim, quote)
            side = finding.side if finding.side in ("for", "against") else "context"
            line = finding.line if isinstance(finding.line, int) and 1 <= finding.line <= len(lines) else None
            if side != "context" and line is None:
                side = "context"
            tag = checked.tag if checked.tag in TAGS else "said"
            n = store.add_card(run_id, claim=claim, quote=quote, source_n=source["n"], side=side, tag=tag, line=line,
                               checked="supported" if checked.supported else "rejected")
            if not checked.supported:
                rejected += 1
                guess(claim, getattr(checked, "why", "") or "its quote does not support it", checked.usage, ms)
                continue
            card = {"n": n, "side": side, "tag": tag, "line": line, "claim": claim, "quote": quote, "url": source["url"],
                    "domain": domain_of(source["url"]), "title": source["title"], "page_age": source["page_age"]}
            supported.append(card)
            note("card", claim, checked.usage, ms, data=card)

        for text in found.guesses:
            if text and text.strip() and not gives_instructions(text):
                guess(text, "no source")

    if can_search:
        kept = "quotes were found on their pages" if pasted else "quotes support their claims"
        note("check", f"{len(supported)} {kept}. {len(guesses)} claims became guesses.",
             data={"supported": len(supported), "rejected": rejected, "guesses": len(guesses)})
    unread = [item for item in getattr(ai, "unread", None) or []
              if not gives_instructions(item["claim"]) and not gives_instructions(item["quote"])] if pasted else []
    if unread:
        notes["unread"] = unread
        note("unread", f"{len(unread)} claims could not be checked, because their pages would not open. The report lists them.",
             data={"unread": unread})

    # 3. Where each line stands, worked out from the cards.
    stands = []
    for n, text in enumerate(lines, 1):
        where = standing([card for card in supported if card["line"] == n])
        store.set_standing(run_id, n, where)
        stands.append({"n": n, "text": text, "standing": where})

    # 4. The judge points at cards; the table picks the verdict.
    by_number = {card["n"]: card for card in supported}
    for_judge = [{k: card[k] for k in ("n", "side", "tag", "line", "claim", "quote")} for card in supported]
    now("Weighing both sides" if can_search else "Filling the checklist from your answers")
    judged, ms = ctx.call(run_id, ai.judge, brief, profile, stands, for_judge)
    note("judge", "Filled the checklist", judged.usage, ms)

    def real_cards(numbers) -> list[int]:
        return sorted({n for n in (numbers or []) if isinstance(n, int) and n in by_number})

    existing = [n for n in real_cards(judged.existing) if by_number[n]["side"] != "for"]
    difference = _clean(judged.difference)
    problem_cards = [card["n"] for card in supported if card["line"] == 1 and card["side"] != "context"]
    paid_cards = [card["n"] for card in supported if card["tag"] == "paid" and card["side"] != "against"]
    checklist = Checklist(
        person_named=is_named(brief["person"]),
        problem={"contradicted": "contradicted", "not found": "nothing"}.get(stands[0]["standing"], "supported"),
        differs=not (existing and not difference),
        paid=bool(paid_cards),
        fits=bool(judged.fits),
    )
    verdict = pick_verdict(checklist)

    def answer_ref(topic: str) -> str:
        turn = next((t for t in turns if t["topic"] == topic), None)
        return f"answer {turn['n']}" if turn else "your idea"

    budget = money_text(profile.budget, profile.currency)
    if profile.given:
        fits_text = f"The smallest version fits {budget} and {profile.hours:g} hours a week"
        too_big = f"needs more than your {budget} or {profile.hours:g} hours a week"
        also_too_big = " The smallest version also needs more than your budget or hours."
    else:
        fits_text = "The smallest version is small enough to try within two weeks"
        too_big = "is too big to try within two weeks. Cut it down first"
        also_too_big = " The smallest version is also too big to try within two weeks."
    shown_checklist = [
        {"key": "person", "text": "A specific person has the problem", "yes": checklist.person_named,
         "ref": answer_ref("who"), "cards": []},
        {"key": "problem", "text": "Something shows people have the problem", "yes": checklist.problem == "supported",
         "ref": cards_phrase(problem_cards), "cards": problem_cards},
        {"key": "differs", "text": "It differs from what already exists", "yes": checklist.differs,
         "ref": cards_phrase(existing) if existing else "nothing like it found", "cards": existing},
        {"key": "paid", "text": "Someone has paid for this kind of thing", "yes": checklist.paid,
         "ref": cards_phrase(paid_cards), "cards": paid_cards},
        {"key": "fits", "text": fits_text, "yes": checklist.fits,
         "ref": answer_ref("smallest"), "cards": []},
    ]

    if verdict == DONT_SPEND and not checklist.person_named:
        lead = "No specific person or group is named yet, so there is nobody to test this with."
    elif verdict == DONT_SPEND:
        lead = f"Nothing found supports the problem, and {cards_phrase(problem_cards)} says the opposite."
    elif verdict == CHANGE_FIRST and not checklist.differs:
        lead = f"The same thing already exists free or cheaper ({cards_phrase(existing)}), and you have not said how yours differs."
        if not checklist.fits:
            lead += also_too_big
    elif verdict == CHANGE_FIRST:
        lead = f"The smallest version {too_big}."
    else:
        lead = "Nothing found rules this out, so it is worth one cheap test. That is not the same as a good idea."
    detail = _clean(judged.detail)
    reason = f"{lead} {detail}".strip()

    unknowns = [text for text in (_clean(u) for u in judged.unknowns) if text][:MAX_UNKNOWNS]
    if not unknowns:
        unknowns = [f"Whether this holds: {line['text']} No page found either way." for line in stands if line["standing"] == "not found"][:MAX_UNKNOWNS]
    if not unknowns:
        unknowns = ["Whether real people will act on this. Only the test can show it."]

    def cell(option: dict, part: str) -> dict:
        text = _clean(option.get(part), 140)
        cited = real_cards([option.get(f"{part}_card")])
        return {"text": text, "card": cited[0]} if text and cited else {"text": "Not found", "card": None}

    options = []
    for option in judged.options[:MAX_OPTIONS] if isinstance(judged.options, list) else []:
        if not isinstance(option, dict) or not _clean(option.get("name"), 60):
            continue
        row = {"name": _clean(option.get("name"), 60), **{part: cell(option, part) for part in ("does", "price", "complaint")}}
        if any(row[part]["card"] for part in ("does", "price", "complaint")):
            options.append(row)
    findings = []
    for finding in judged.findings if isinstance(judged.findings, list) else []:
        if isinstance(finding, dict) and _clean(finding.get("text")) and real_cards(finding.get("cards")):
            findings.append({"text": _clean(finding.get("text")), "cards": real_cards(finding.get("cards"))})
    field = {"options": options, "findings": findings[:MAX_FINDINGS]}

    # 5. One test, aimed at the weakest line. A plan that fails the checks is never shown.
    weakest = min(stands, key=lambda line: (_WEAKEST_FIRST.index(line["standing"]), line["n"]))
    if not checklist.person_named:
        # With nobody named there is no one to test the other lines on, so the test goes after line 1.
        weakest = stands[0]

    def faults(plan) -> list[str]:
        found = smalltest.problems(plan, budget=profile.budget, currency=profile.currency, today=today, window_days=settings.window_days)
        if isinstance(plan, dict) and not found:
            for part in ("do", "measure"):
                written = " ".join(plan[part].split())
                if brief["person"]:
                    # A test quotes who it is for. "grade 7 students" there is the person's wording, not a score.
                    written = written.replace(brief["person"], " ")
                if scores_or_predicts(written) or gives_instructions(written):
                    found.append(f"{part} must not score, predict or give instructions")
        return found

    plan, problems = None, []
    for _attempt in range(2):
        now("Writing one small test")
        draft, ms = ctx.call(run_id, ai.write_test, brief, profile, weakest, today.isoformat(), last_day.isoformat(), problems)
        note("test", "Wrote the test" if not problems else "Wrote the test again", draft.usage, ms)
        problems = faults(draft.plan)
        if not problems:
            plan = draft.plan
            break
    if plan is None:
        who = brief["person"] if checklist.person_named else "the person you have in mind"
        plan = {
            "do": f"Describe the idea in two sentences to 10 people who fit this: {who}. Ask each one for a 15-minute call this week.",
            "max_cost": 0, "currency": profile.currency, "by": last_day.isoformat(),
            "measure": "say yes to the call", "stop_below": 3, "out_of": 10,
        }
        notes["test_note"] = "This test comes from a fixed rule, because the AI's plan failed the checks twice."
    test = {
        "do": " ".join(plan["do"].split()), "max_cost": plan["max_cost"], "currency": profile.currency, "by": plan["by"],
        "measure": " ".join(plan["measure"].split()), "stop_below": plan["stop_below"], "out_of": plan.get("out_of"),
        "aims_at": weakest["n"], "aims_at_text": weakest["text"],
    }

    if limits_hit:
        notes["limits"] = limits_hit
    store.set_run(run_id, checklist=shown_checklist, verdict=verdict, reason=reason, unknowns=unknowns,
                  guesses=guesses[:MAX_GUESSES], field=field, test=test, notes=notes)
    note("verdict", verdict, data={"reason": reason})
    note("done", "Report ready")
    store.set_run(run_id, status="done")
