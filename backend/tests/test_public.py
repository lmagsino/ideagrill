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


# The web API of the public copy.

from fastapi.testclient import TestClient  # noqa: E402

from ideagrill.config import load  # noqa: E402
from ideagrill.demo import EXAMPLES  # noqa: E402
from ideagrill.main import create_app  # noqa: E402

SITE = "https://ideagrill.example"


class NeverBuilt:
    """Stands in for the AI where none may even be made."""

    def __getattr__(self, name):
        raise AssertionError(f"the AI was used: {name}")


def site(tmp_path, base_url=SITE, **settings):
    app = create_app(settings=Settings(public=True, db_path=str(tmp_path / "must-not-exist.db"), **settings),
                     now=lambda: NOW, examples_dir=EXAMPLES, web_dir=tmp_path / "no-page")
    return TestClient(app, base_url=base_url)


def test_the_setting_is_read_from_the_shell(tmp_path):
    assert load(env_file=None, environ={}).public is False
    assert load(env_file=None, environ={"IDEAGRILL_PUBLIC": "1"}).public is True
    assert load(env_file=None, environ={"IDEAGRILL_PUBLIC": "0"}).public is False


def test_the_public_copy_says_what_it_is_and_blocks_nothing(tmp_path):
    status = site(tmp_path).get("/api/status").json()
    assert (status["mode"], status["public"], status["block"], status["model"]) == ("rules", True, None, None)
    assert status["spent"] == {"today": 0, "total": 0}


def test_a_copy_on_one_computer_does_not_say_it_is_public(tmp_path):
    app = create_app(settings=Settings(db_path=str(tmp_path / "runs.db")), examples_dir=tmp_path / "none", web_dir=tmp_path / "no-page")
    local = TestClient(app, base_url="http://127.0.0.1:8787")
    assert local.get("/api/status").json()["public"] is False
    assert local.post("/api/play", json={"idea": IDEA, "answers": []}).status_code == 404


def test_play_answers_over_the_web(tmp_path):
    client = site(tmp_path)
    first = client.post("/api/play", json={"idea": IDEA, "answers": []})
    assert first.status_code == 200 and first.json()["move"]["kind"] == "ask"
    done = client.post("/api/play", json={"idea": IDEA, "answers": ANSWERS}).json()
    assert done["report"]["status"] == "done" and done["report"]["verdict"] in VERDICTS


def test_play_says_plainly_what_is_wrong_with_what_was_sent(tmp_path):
    client = site(tmp_path)
    assert client.post("/api/play", json={"idea": "ab", "answers": []}).json() == {"message": "Check the idea: it needs 3 to 2,000 characters."}
    assert client.post("/api/play", json={"idea": IDEA, "answers": [""]}).status_code == 422
    assert client.post("/api/play", json={"idea": IDEA, "answers": ["x" * 1001]}).status_code == 422
    assert client.post("/api/play", json={"idea": IDEA, "answers": ["a"] * 11}).status_code == 422
    too_many = client.post("/api/play", json={"idea": IDEA, "answers": [*ANSWERS, "one more"]})
    assert too_many.status_code == 409 and "nothing left to answer" in too_many.json()["message"]


def test_the_public_copy_has_nowhere_to_keep_a_run(tmp_path):
    client = site(tmp_path)
    client.post("/api/play", json={"idea": IDEA, "answers": ANSWERS})
    for method, path in (("GET", "/api/runs"), ("POST", "/api/runs"), ("GET", "/api/runs/abc"), ("GET", "/api/runs/abc/stream"),
                         ("POST", "/api/runs/abc/answer"), ("POST", "/api/runs/abc/next"), ("POST", "/api/runs/abc/result"),
                         ("GET", "/api/runs/abc/prompt"), ("POST", "/api/runs/abc/reply")):
        reply = client.request(method, path, json={} if method == "POST" else None)
        assert reply.status_code == 404, (method, path)
    assert list(tmp_path.iterdir()) == []


def test_the_public_copy_never_makes_an_ai_even_with_a_key(tmp_path, monkeypatch):
    monkeypatch.setattr("ideagrill.ai.claude.ClaudeAI", NeverBuilt)
    client = site(tmp_path, api_key="sk-not-a-real-key")
    assert client.get("/api/status").json()["mode"] == "rules"
    assert client.post("/api/play", json={"idea": IDEA, "answers": ANSWERS}).json()["report"]["mode"] == "rules"


def test_the_saved_examples_are_still_served(tmp_path):
    client = site(tmp_path)
    slugs = [example["slug"] for example in client.get("/api/examples").json()]
    assert len(slugs) == 3
    assert client.get(f"/api/examples/{slugs[0]}").json()["report"]["verdict"] in VERDICTS


def test_the_public_copy_answers_under_any_site_name(tmp_path):
    for name in (SITE, "https://ideagrill-abc123.vercel.app", "http://127.0.0.1:8799"):
        client = site(tmp_path, base_url=name)
        assert client.get("/api/status").status_code == 200, name
        assert client.post("/api/play", json={"idea": IDEA, "answers": []}).status_code == 200, name


def test_the_public_copy_refuses_a_post_from_another_site(tmp_path):
    client = site(tmp_path)
    body = {"idea": IDEA, "answers": []}
    assert client.post("/api/play", json=body, headers={"origin": "https://evil.example"}).status_code == 403
    assert client.post("/api/play", json=body, headers={"origin": "https://ideagrill.example.evil.example"}).status_code == 403
    assert client.post("/api/play", json=body, headers={"origin": SITE}).status_code == 200
    assert client.post("/api/play", content="idea=x", headers={"content-type": "application/x-www-form-urlencoded"}).status_code == 415


def test_the_public_copy_sends_the_same_safety_headers(tmp_path):
    headers = site(tmp_path).get("/api/status").headers
    assert "default-src 'self'" in headers["content-security-policy"]
    assert headers["x-content-type-options"] == "nosniff"


def test_a_host_that_passes_the_site_name_along_is_understood(tmp_path):
    """A host can put its own inner name in Host and the name the visitor used in X-Forwarded-Host."""
    client = site(tmp_path, base_url="http://inner-name.internal")
    body = {"idea": IDEA, "answers": []}
    behind = {"origin": SITE, "x-forwarded-host": "ideagrill.example"}
    assert client.post("/api/play", json=body, headers=behind).status_code == 200
    assert client.post("/api/play", json=body, headers={"origin": SITE}).status_code == 403
    assert client.post("/api/play", json=body, headers={**behind, "origin": "https://evil.example"}).status_code == 403


def test_the_copy_on_one_computer_does_not_trust_a_passed_along_name(tmp_path):
    app = create_app(settings=Settings(db_path=str(tmp_path / "runs.db")), examples_dir=tmp_path / "none", web_dir=tmp_path / "no-page")
    local = TestClient(app, base_url="http://127.0.0.1:8787")
    passed = {"origin": "https://evil.example", "x-forwarded-host": "evil.example"}
    assert local.post("/api/runs", json={"idea": IDEA}, headers=passed).status_code == 403
