"""The public copy: the whole talk is worked out again from what the browser sends, and the server keeps nothing."""

import pytest
from shared import NOW

from ideagrill import public
from ideagrill.config import Settings
from ideagrill.verdict import VERDICTS

IDEA = "A weekend repair corner in my neighbourhood where people bring broken things and volunteers fix them."
ANSWERS = [
    "The 40 households on my street, mostly renters with old appliances",
    "They throw the thing away or wait weeks for a paid repair shop",
    "A repair shop in town charges about 500 pesos to look at a fan",
    "One Saturday morning with 2 volunteers and a table outside my gate",
    "I fix my own appliances and I know most of the neighbours",
]


def play(answers, idea=IDEA):
    return public.play(idea, answers, settings=Settings(), now=lambda: NOW)


def test_with_no_answers_it_asks_the_first_question():
    made = play([])
    assert made["move"]["kind"] == "ask"
    assert (made["move"]["n"], made["move"]["of"], made["move"]["topic"]) == (1, 5, "who")
    assert made["report"]["status"] == "grill"
    assert made["report"]["idea"] == IDEA
    assert [turn["answer"] for turn in made["report"]["turns"]] == [None]
    assert [step["kind"] for step in made["steps"]] == ["ask"]


def test_a_wide_answer_gets_the_push_and_the_next_answer_moves_on():
    pushed = play(["everyone"])
    assert pushed["move"]["kind"] == "push"
    assert pushed["report"]["turns"][0]["push"] == pushed["move"]["text"]

    moved_on = play(["everyone", "The 40 households on my street"])
    assert (moved_on["move"]["kind"], moved_on["move"]["n"]) == ("ask", 2)
    assert moved_on["move"]["comment"]
    assert moved_on["report"]["turns"][0]["push_answer"] == "The 40 households on my street"


def test_the_move_is_the_reply_to_the_last_answer_sent():
    made = play(ANSWERS[:2])
    assert (made["move"]["kind"], made["move"]["n"], made["move"]["topic"]) == ("ask", 3, "pays")
    assert [turn["answer"] for turn in made["report"]["turns"]] == [*ANSWERS[:2], None]


def test_with_every_answer_it_gives_the_finished_report_and_its_steps():
    made = play(ANSWERS)
    report = made["report"]
    assert made["move"]["kind"] == "research"
    assert (report["status"], report["mode"]) == ("done", "rules")
    assert report["verdict"] in VERDICTS
    assert report["test"]["max_cost"] == 0
    assert report["test"]["by"] == "2027-01-12"
    assert report["notes"]["lookups"]
    assert report["totals"]["cost"] == 0
    assert all(turn["comment"] for turn in report["turns"])
    kinds = [step["kind"] for step in made["steps"]]
    assert "verdict" in kinds and "test" in kinds
    assert [step["n"] for step in made["steps"]] == sorted(step["n"] for step in made["steps"])
    assert all(step["totals"] == {"searches": 0, "cost": 0.0} for step in made["steps"])


def test_the_same_answers_give_the_same_report_every_time():
    first, second = play(ANSWERS)["report"], play(ANSWERS)["report"]
    assert first["id"] != second["id"]
    for report in (first, second):
        del report["id"]
        del report["totals"]["ms"]
    assert first == second


def test_an_answer_too_many_is_refused():
    with pytest.raises(public.TooManyAnswers):
        play([*ANSWERS, "one more"])


def test_nothing_is_written_to_disk(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    play(ANSWERS)
    assert list(tmp_path.iterdir()) == []


def test_the_idea_and_each_answer_are_cut_to_the_same_lengths_as_everywhere_else():
    made = play(["b" * 5000], idea="a" * 5000)
    assert len(made["report"]["idea"]) == 2000
    assert len(made["report"]["turns"][0]["answer"]) == 1000
