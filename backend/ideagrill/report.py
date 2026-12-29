"""The report a person reads, put together from what the run stored."""

from .ai import rules
from .research import domain_of

CARDS_PER_SIDE = 4
_STRONGEST_FIRST = {"paid": 0, "did": 1, "said": 2}


def build(store, run_id: str) -> dict | None:
    run = store.run(run_id)
    if not run:
        return None
    sources = {source["n"]: source for source in store.sources(run_id)}

    cards = []
    for card in store.cards(run_id):
        # A claim the checker rejected stays in the run's record and is never shown as evidence.
        if card["checked"] != "supported":
            continue
        source = sources[card["source_n"]]
        cards.append({
            "n": card["n"], "side": card["side"], "tag": card["tag"], "line": card["line"],
            "claim": card["claim"], "quote": card["quote"], "url": source["url"],
            "domain": domain_of(source["url"]), "title": source["title"], "page_age": source["page_age"],
        })

    shown = {}
    for side in ("for", "against"):
        strongest = sorted((c for c in cards if c["side"] == side), key=lambda c: (_STRONGEST_FIRST[c["tag"]], c["n"]))
        shown[side] = sorted(strongest[:CARDS_PER_SIDE], key=lambda c: c["n"])
    visible = {card["n"] for side in shown.values() for card in side}

    field = run["field"] or {"options": [], "findings": []}
    cited = set()
    for option in field["options"]:
        cited.update(option[part]["card"] for part in ("does", "price", "complaint") if option[part]["card"])
    for finding in field["findings"]:
        cited.update(finding["cards"])
    for line in run["checklist"] or []:
        cited.update(line.get("cards", []))
    other = [card for card in cards if card["n"] in cited and card["n"] not in visible]

    turns = store.turns(run_id)
    if run["mode"] in ("rules", "pasted"):
        # Worked out again from the answer each time, so nothing extra is stored.
        for turn in turns:
            final = turn["push_answer"] if turn["push"] is not None else turn["answer"]
            turn["comment"] = rules.comment(turn["topic"], final) if final is not None else None

    notes = run["notes"] or {}
    shown_notes = {"limits": notes.get("limits", []), "test_note": notes.get("test_note")}
    if notes.get("lookups"):
        shown_notes["lookups"] = notes["lookups"]
    if notes.get("unread"):
        shown_notes["unread"] = notes["unread"]
    return {
        "id": run["id"], "created_at": run["created_at"], "mode": run["mode"], "status": run["status"],
        "idea": run["idea"],
        "profile": {"budget": run["budget"], "currency": run["currency"], "hours": run["hours"], "skills": run["skills"]},
        "turns": turns,
        "brief": run["brief"],
        "verdict": run["verdict"], "reason": run["reason"], "unknowns": run["unknowns"] or [],
        "checklist": run["checklist"] or [],
        "assumptions": store.assumptions(run_id),
        "field": field,
        "cards": {"for": shown["for"], "against": shown["against"], "other": other, "more": len(cards) - len(visible) - len(other)},
        "guesses": run["guesses"] or [],
        "test": run["test"],
        "result": {"number": run["result_number"], "outcome": run["result_outcome"]},
        "notes": shown_notes,
        "totals": {key: run[key] for key in ("ms", "input_tokens", "output_tokens", "searches", "cost")},
    }
