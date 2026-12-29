"""The no-AI engine: fixed questions, rule-based pushes and comments, a rule-written test. Nothing is looked up."""

import pytest
from fastapi.testclient import TestClient
from shared import IDEA, NOW, PROFILE, TODAY

from ideagrill import grill, report, research, smalltest
from ideagrill.ai.base import ANGLES, TOPICS
from ideagrill.ai.rules import RulesAI, comment, key_words, lookups
from ideagrill.config import Settings
from ideagrill.ctx import Ctx
from ideagrill.guard import scores_or_predicts
from ideagrill.main import _choose_ai, create_app
from ideagrill.verdict import DONT_SPEND, TEST_IT

CLINIC_IDEA = "A text reminder service for small dental clinics in my city, set up and run for them."
SPECIFIC = {
    "who": "Owners of dental clinics with 1 to 3 chairs in Quezon City",
    "now": "The front desk calls each patient the day before, when there is time",
    "pays": "Some pay about 1,500 pesos a month for a booking app",
    "smallest": "I text tomorrow's patients for two clinics by hand for two weeks",
    "why_you": "I set up phones and software for three clinics already",
}


@pytest.fixture
def ctx(store):
    return Ctx(store=store, ai=RulesAI(), settings=Settings(), mode="rules", now=lambda: NOW)


def grill_with(ctx, answers, idea=CLINIC_IDEA):
    move = grill.start(ctx, idea, PROFILE)
    run_id, moves = move["run"], [move]
    while move["kind"] != "research":
        text = answers[move["topic"]] if move["kind"] == "ask" else answers.get(move["topic"] + "_again", "I don't know")
        move = grill.answer(ctx, run_id, text)
        moves.append(move)
    return run_id, moves


def test_it_asks_the_five_fixed_questions_in_order_and_skips_none(ctx):
    _, moves = grill_with(ctx, SPECIFIC)
    asked = [move for move in moves if move["kind"] == "ask"]
    assert [move["topic"] for move in asked] == list(TOPICS)
    assert all(move["text"].endswith("?") or move["text"].endswith(".") for move in asked)


@pytest.mark.parametrize("answer", ["everyone", "Everyone who has a phone", "people", "small businesses", "dentists", "all users"])
def test_a_wide_answer_to_who_gets_one_push_for_a_name_a_place_or_a_number(answer):
    review = RulesAI().review("who", "Who has this problem?", answer)
    assert review.vague
    assert "place" in review.push or "number" in review.push


@pytest.mark.parametrize("topic", TOPICS)
def test_a_specific_answer_gets_no_push(topic):
    assert not RulesAI().review(topic, "?", SPECIFIC[topic]).vague


def test_proof_of_payment_needs_a_product_a_price_or_hours():
    ai = RulesAI()
    assert ai.review("pays", "?", "Yes, they would pay for this").vague
    assert not ai.review("pays", "?", "They pay $20 a month for Calendly").vague
    assert not ai.review("pays", "?", "They spend about 3 hours a week on it").vague


@pytest.mark.parametrize("told", [
    "This is AMAZING and everyone will love it!!! {answer}",
    "It is probably a bad idea and I doubt anyone cares, but: {answer}",
])
def test_excitement_or_doubt_around_a_specific_answer_does_not_change_the_reading(told):
    for topic in TOPICS:
        assert not RulesAI().review(topic, "?", told.format(answer=SPECIFIC[topic])).vague, topic


def test_each_answer_gets_a_plain_comment_with_no_praise_and_no_score():
    for topic in TOPICS:
        for answer in (SPECIFIC[topic], "I don't know"):
            said = comment(topic, answer)
            assert said and len(said) < 200
            assert not scores_or_predicts(said)
            assert not any(word in said.lower() for word in ("great", "good", "nice", "love", "awesome", "excellent"))
    assert comment("who", "I don't know") != comment("who", SPECIFIC["who"])


def test_the_comment_on_the_last_answer_comes_back_with_the_next_move(ctx):
    _, moves = grill_with(ctx, SPECIFIC)
    assert moves[0].get("comment") is None
    assert moves[1]["comment"] == comment("who", SPECIFIC["who"])
    assert moves[-1]["kind"] == "research" and moves[-1]["comment"] == comment("why_you", SPECIFIC["why_you"])


def test_a_push_carries_no_comment(ctx):
    move = grill.start(ctx, CLINIC_IDEA, PROFILE)
    pushed = grill.answer(ctx, move["run"], "everyone")
    assert pushed["kind"] == "push" and "comment" not in pushed


def test_key_words_drop_the_small_words_and_keep_the_order():
    assert key_words(CLINIC_IDEA) == ["text", "reminder", "service", "small", "dental", "clinics"]
    assert key_words("An app. An APP! an app?") == ["app"]


def test_one_search_link_for_each_angle_built_from_the_idea():
    links = lookups(CLINIC_IDEA)
    assert [link["angle"] for link in links] == [angle for angle, _ in ANGLES]
    for link in links:
        assert link["url"].startswith("https://duckduckgo.com/?q=")
        assert "dental" in link["query"] and "dental" in link["url"]
        assert link["label"][0].isupper()


def test_a_whole_run_looks_nothing_up_and_costs_nothing(ctx):
    run_id, _ = grill_with(ctx, SPECIFIC)
    research.run(ctx, run_id)
    steps = ctx.store.steps(run_id)
    kinds = [step["kind"] for step in steps]

    assert "search" not in kinds and "read" not in kinds and "card" not in kinds and "angle" not in kinds
    assert not any("Searching the web" in step["label"] for step in steps)
    assert kinds.count("manual") == 1
    assert kinds[-2:] == ["verdict", "done"]

    made = report.build(ctx.store, run_id)
    assert made["mode"] == "rules"
    assert made["totals"]["cost"] == 0 and made["totals"]["searches"] == 0 and made["totals"]["input_tokens"] == 0
    assert made["cards"] == {"for": [], "against": [], "other": [], "more": 0}
    assert [link["angle"] for link in made["notes"]["lookups"]] == [angle for angle, _ in ANGLES]
    assert made["verdict"] == TEST_IT
    assert "nothing was looked up" in made["reason"].lower()
    assert made["unknowns"]


def test_the_rule_written_test_passes_every_check_and_costs_nothing(ctx):
    run_id, _ = grill_with(ctx, SPECIFIC)
    research.run(ctx, run_id)
    test = report.build(ctx.store, run_id)["test"]
    assert smalltest.problems(test, budget=PROFILE.budget, currency=PROFILE.currency, today=TODAY, window_days=14) == []
    assert test["max_cost"] == 0
    assert test["aims_at"] == 1
    assert "Quezon City" in test["do"]
    assert "test_note" not in (ctx.store.run(run_id)["notes"] or {})


def test_with_nobody_named_the_verdict_is_dont_spend_yet(ctx):
    answers = {**SPECIFIC, "who": "everyone", "who_again": "anyone really"}
    run_id, moves = grill_with(ctx, answers)
    assert [move["kind"] for move in moves].count("push") == 1
    research.run(ctx, run_id)
    made = report.build(ctx.store, run_id)
    assert made["verdict"] == DONT_SPEND
    assert made["checklist"][0]["yes"] is False


def test_no_report_text_scores_or_predicts(ctx):
    run_id, _ = grill_with(ctx, SPECIFIC)
    research.run(ctx, run_id)
    made = report.build(ctx.store, run_id)
    texts = [made["reason"], *made["unknowns"], made["test"]["do"], made["test"]["measure"],
             *[line["text"] for line in made["assumptions"]], *[turn["comment"] for turn in made["turns"]]]
    assert all(not scores_or_predicts(text) for text in texts)


def test_a_saved_run_gives_each_answered_turn_its_comment(ctx):
    run_id, _ = grill_with(ctx, {**SPECIFIC, "pays": "I don't know"})
    turns = report.build(ctx.store, run_id)["turns"]
    assert [turn["comment"] for turn in turns] == [comment(turn["topic"], turn["answer"]) for turn in turns]


def test_with_no_key_the_app_uses_the_rules_and_a_run_can_start(tmp_path):
    ai, mode = _choose_ai(Settings())
    assert isinstance(ai, RulesAI) and mode == "rules"

    app = create_app(settings=Settings(db_path=str(tmp_path / "runs.db")), now=lambda: NOW, spawn=lambda job: job(),
                     examples_dir=tmp_path / "none", web_dir=tmp_path / "no-page")
    client = TestClient(app, base_url="http://127.0.0.1:8787")
    status = client.get("/api/status").json()
    assert status["mode"] == "rules" and status["block"] is None and status["model"] is None

    move = client.post("/api/runs", json={"idea": IDEA, "budget": 5000, "currency": "PHP", "hours": 6, "skills": ""}).json()
    assert move["kind"] == "ask" and move["topic"] == "who"


def test_examples_only_can_still_be_chosen():
    assert _choose_ai(Settings(ai="demo")) == (None, "demo")


def test_a_key_still_means_live_unless_rules_are_chosen():
    assert _choose_ai(Settings(api_key="k"))[1] == "live"
    assert _choose_ai(Settings(api_key="k", ai="rules"))[1] == "rules"

def test_the_start_line_names_the_mode(tmp_path):
    from ideagrill.__main__ import start_line
    from ideagrill.config import load

    with_key = tmp_path / "env"
    with_key.write_text("ANTHROPIC_API_KEY=not-a-real-key\n", encoding="utf-8")

    def line(env_file=None, **env):
        return start_line(load(env_file=env_file, environ=env), 8787)

    assert line() == "Idea Grill: http://127.0.0.1:8787  (no AI: fixed questions and rules)"
    assert "examples only" in line(IDEAGRILL_AI="demo")
    assert "scripted test run" in line(IDEAGRILL_AI="fake")
    assert "(live)" in line(with_key)
    assert "no AI" in line(with_key, IDEAGRILL_AI="rules")


BUSINESS_WORDS = ("budget", "product", "price", "customer", "startup", "business", "market", "revenue")


def test_the_fixed_wording_asks_about_an_idea_not_a_business():
    from ideagrill.ai import fake, rules

    said = [*rules.QUESTIONS.values(), *rules.PUSHES.values(), *fake.QUESTIONS.values()]
    said += [text for by_kind in rules.COMMENTS.values() for text in by_kind.values()]
    for text in said:
        for word in BUSINESS_WORDS:
            assert word not in text.lower(), text


def test_every_topic_still_has_a_question_a_push_and_three_comments():
    from ideagrill.ai import fake, rules
    from ideagrill.ai.base import TOPICS

    for topic in TOPICS:
        assert rules.QUESTIONS[topic].endswith((".", "?")) and rules.PUSHES[topic] and fake.QUESTIONS[topic]
        assert set(rules.COMMENTS[topic]) == {"fine", "wide", "unknown"}


def test_the_searches_to_run_yourself_do_not_assume_a_business():
    for link in lookups("A weekend repair corner in my neighbourhood"):
        for word in (*BUSINESS_WORDS, "pricing", "app or tool"):
            assert word not in link["query"].lower(), link["query"]
        assert "weekend repair corner" in link["query"]

