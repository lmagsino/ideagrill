import copy
import json
from datetime import date

import pytest

from ideagrill import demo, grill, report, research
from ideagrill.ai.base import Profile
from ideagrill.config import Settings
from ideagrill.ctx import Ctx
from ideagrill.guard import gives_instructions, scores_or_predicts
from ideagrill.smalltest import problems
from ideagrill.store import Store
from ideagrill.verdict import DONT_SPEND, VERDICTS

SOURCES = demo.read_sources()
SAVED = demo.load()
WINDOW_DAYS = 14


def all_cards(made):
    return made["cards"]["for"] + made["cards"]["against"] + made["cards"]["other"]


def test_there_is_one_saved_example_for_each_verdict():
    assert len(SAVED) == 3
    assert {example["report"]["verdict"] for example in SAVED.values()} == set(VERDICTS)


@pytest.mark.parametrize("source", SOURCES, ids=lambda source: source["slug"])
def test_each_saved_example_is_what_the_pipeline_makes_from_its_source(source, tmp_path):
    assert demo.build(source, tmp_path) == SAVED[source["slug"]]


@pytest.mark.parametrize("source", SOURCES, ids=lambda source: source["slug"])
def test_every_card_copies_a_link_and_quote_written_in_the_source(source):
    written = {(f["url"], f["quote"]) for part in source["research"].values() for f in part.get("findings", [])}
    listed = {page["url"] for part in source["research"].values() for page in part.get("sources", [])}
    cards = all_cards(SAVED[source["slug"]]["report"])
    assert cards
    for card in cards:
        assert (card["url"], card["quote"]) in written
        assert card["url"] in listed and card["url"].startswith("https://")


@pytest.mark.parametrize("example", SAVED.values(), ids=lambda example: example["slug"])
def test_no_saved_example_scores_predicts_or_carries_instructions(example):
    made = example["report"]
    texts = [made["reason"], *made["unknowns"], *made["guesses"], made["test"]["do"], made["test"]["measure"]]
    texts += [finding["text"] for finding in made["field"]["findings"]]
    for option in made["field"]["options"]:
        texts += [option["name"], *(option[part]["text"] for part in ("does", "price", "complaint"))]
    for text in texts:
        assert scores_or_predicts(text) == [], text
        assert not gives_instructions(text), text


@pytest.mark.parametrize("example", SAVED.values(), ids=lambda example: example["slug"])
def test_each_saved_test_is_complete_within_budget_and_within_two_weeks(example):
    made = example["report"]
    built = date.fromisoformat(example["built"])
    assert problems(made["test"], budget=made["profile"]["budget"], currency=made["profile"]["currency"], today=built, window_days=WINDOW_DAYS) == []
    assert made["unknowns"] and made["reason"]


@pytest.mark.parametrize("example", SAVED.values(), ids=lambda example: example["slug"])
def test_a_saved_example_says_it_was_built_by_hand_and_cost_nothing(example):
    assert "Built by hand" in example["note"] and "AI did not write" in example["note"]
    assert example["report"]["mode"] == "example"
    assert example["report"]["totals"]["cost"] == 0


def test_the_replay_starts_after_the_questions():
    for example in SAVED.values():
        kinds = [step["kind"] for step in demo.research_steps(example)]
        assert kinds[:2] == ["now", "brief"] and kinds[-1] == "done"
        assert not {"ask", "review", "skip"} & set(kinds)


def test_a_finding_with_a_link_its_search_did_not_return_stops_the_build(tmp_path):
    broken = copy.deepcopy(SOURCES[0])
    broken["research"]["signs"]["findings"][0]["url"] = "https://not-in-the-sources.example.org/"
    with pytest.raises(demo.BadExample):
        demo.build(broken, tmp_path)


def test_pointing_at_a_finding_that_does_not_exist_stops_the_build(tmp_path):
    broken = copy.deepcopy(SOURCES[0])
    broken["judgement"]["existing"] = ["no_such_finding"]
    with pytest.raises(demo.BadExample):
        demo.build(broken, tmp_path)


def test_the_scripted_test_run_reacts_to_what_is_typed(tmp_path):
    ai = demo.scripted_ai(SOURCES[0], react_to_answers=True)
    ctx = Ctx(store=Store(tmp_path / "runs.db"), ai=ai, settings=Settings(), mode="fake")
    move = grill.start(ctx, "An app", Profile(budget=1000, currency="PHP", hours=4, skills=""))
    pushes = 0
    while move["kind"] != "research":
        pushes += move["kind"] == "push"
        move = grill.answer(ctx, move["run"], "everyone")
    research.run(ctx, move["run"])
    made = report.build(ctx.store, move["run"])
    assert pushes == 5
    assert made["verdict"] == DONT_SPEND
    assert problems(made["test"], budget=1000, currency="PHP", today=ctx.now().date(), window_days=WINDOW_DAYS) == []


def test_saved_examples_hold_no_home_folder_paths():
    for example in SAVED.values():
        assert "/Users/" not in json.dumps(example)
