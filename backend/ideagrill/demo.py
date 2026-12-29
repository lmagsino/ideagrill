"""Saved examples. Each is built by hand from real pages, then run through the same steps as a live report."""

import json
import sys
from datetime import datetime
from pathlib import Path

from . import grill, report, research
from .ai.base import ANGLES, Brief, Check, Finding, Judgement, Profile, Research, Source, Usage
from .ai.fake import FakeAI
from .config import ROOT, Settings
from .ctx import Ctx
from .store import GRILL_STEPS as _GRILL_STEPS
from .store import Store

EXAMPLES = ROOT / "examples"
_AI_JOBS = ("ask", "review", "brief", "research", "check", "judge", "write_test")


class BadExample(Exception):
    pass


def read_sources(folder: Path = EXAMPLES) -> list[dict]:
    sources = [json.loads(path.read_text(encoding="utf-8")) for path in sorted((Path(folder) / "src").glob("*.json"))]
    return sorted(sources, key=lambda source: source.get("order", 0))


def _findings(source: dict):
    for angle, _label in ANGLES:
        yield from source["research"].get(angle, {}).get("findings", [])


def scripted_ai(source: dict, *, react_to_answers: bool = False) -> FakeAI:
    """A scripted AI that replays one example. With react_to_answers it judges vagueness itself and takes the person from the answers."""
    numbers = {finding["id"]: n for n, finding in enumerate(_findings(source), 1)}

    def card(ref):
        if ref not in numbers:
            raise BadExample(f"{source['slug']}: no finding called {ref}")
        return numbers[ref]

    scripted = {}
    for angle, _label in ANGLES:
        part = source["research"].get(angle, {})
        scripted[angle] = Research(
            queries=list(part.get("queries", [])),
            sources=[Source(**page) for page in part.get("sources", [])],
            findings=[Finding(claim=f["claim"], quote=f["quote"], url=f["url"], side=f["side"], line=f["line"]) for f in part.get("findings", [])],
            guesses=list(part.get("guesses", [])),
        )
    judged = source["judgement"]
    options = []
    for option in judged.get("options", []):
        row = {"name": option["name"]}
        for part in ("does", "price", "complaint"):
            if part in option:
                row[part], row[f"{part}_card"] = option[part][0], card(option[part][1])
        options.append(row)
    profile = source["profile"]
    return FakeAI(
        questions=None if react_to_answers else source.get("questions"),
        pushes=None if react_to_answers else source.get("pushes", {}),
        brief=Brief(**source["brief"]),
        person_from_answers=react_to_answers,
        research=scripted,
        checks={f["claim"]: Check(supported=True, tag=f["tag"]) for f in _findings(source)},
        judgement=Judgement(
            existing=[card(ref) for ref in judged.get("existing", [])], difference=judged.get("difference", ""),
            fits=judged.get("fits", True), detail=judged.get("detail", ""), unknowns=list(judged.get("unknowns", [])),
            options=options, findings=[{"text": f["text"], "cards": [card(ref) for ref in f["cards"]]} for f in judged.get("findings", [])],
        ),
        tests=None if react_to_answers else [{**source["test"], "currency": profile["currency"]}],
        # Nothing was paid for a hand-built example, so its steps carry no tokens.
        usage={job: Usage() for job in _AI_JOBS},
    )


def build(source: dict, workdir: Path) -> dict:
    """Run one hand-built example through the pipeline and return the saved example."""
    slug = source["slug"]
    db = Path(workdir) / f"{slug}.db"
    for leftover in db.parent.glob(f"{slug}.db*"):
        leftover.unlink()
    built_at = datetime.fromisoformat(source["built"] + "T09:00:00")
    ctx = Ctx(store=Store(db), ai=scripted_ai(source), settings=Settings(), mode="example", now=lambda: built_at)

    move = grill.start(ctx, source["idea"], Profile(**source["profile"]))
    run_id = move["run"]
    while move["kind"] != "research":
        given = source["answers"][move["topic"]]
        move = grill.answer(ctx, run_id, given[0] if move["kind"] == "ask" else given[1])
    research.run(ctx, run_id)

    made = report.build(ctx.store, run_id)
    wanted = len(list(_findings(source)))
    kept = len([card for card in ctx.store.cards(run_id) if card["checked"] == "supported"])
    if kept != wanted:
        raise BadExample(f"{slug}: {wanted} findings were written but {kept} became cards")
    if made["notes"]["test_note"]:
        raise BadExample(f"{slug}: the written test failed the checks")

    made.update(id=slug, mode="example")
    made["totals"] = {"ms": 0, "input_tokens": 0, "output_tokens": 0, "searches": made["totals"]["searches"], "cost": 0.0}
    steps = [{"n": step["n"], "kind": step["kind"], "label": step["label"], "data": step["data"], "searches": step["searches"]}
             for step in ctx.store.steps(run_id)]
    day = f"{built_at.day} {built_at:%b %Y}"
    return {
        "slug": slug, "title": source["title"], "built": source["built"],
        "note": f"Built by hand from real pages on {day}. The AI did not write this one.",
        "report": made, "steps": steps,
    }


def load(folder: Path = EXAMPLES) -> dict[str, dict]:
    folder = Path(folder)
    found = [json.loads(path.read_text(encoding="utf-8")) for path in sorted(folder.glob("*.json"))] if folder.is_dir() else []
    order = {source["slug"]: source.get("order", 0) for source in read_sources(folder)} if (folder / "src").is_dir() else {}
    return {example["slug"]: example for example in sorted(found, key=lambda example: order.get(example["slug"], 0))}


def summary(example: dict) -> dict:
    made = example["report"]
    return {"slug": example["slug"], "title": example["title"], "idea": made["idea"], "verdict": made["verdict"], "note": example["note"]}


def research_steps(example: dict) -> list[dict]:
    return [step for step in example["steps"] if step["kind"] not in _GRILL_STEPS]


def main() -> None:
    workdir = ROOT / "tmp" / "examples-build"
    workdir.mkdir(parents=True, exist_ok=True)
    for source in read_sources():
        made = build(source, workdir)
        (EXAMPLES / f"{made['slug']}.json").write_text(json.dumps(made, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"{made['slug']}: {made['report']['verdict']}", file=sys.stderr)


if __name__ == "__main__":
    main()
