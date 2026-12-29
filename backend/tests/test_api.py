import json

import pytest
from fastapi.testclient import TestClient
from shared import IDEA, NOW

from ideagrill.ai.fake import FakeAI
from ideagrill.config import Settings
from ideagrill.demo import EXAMPLES
from ideagrill.main import create_app
from ideagrill.verdict import VERDICTS

ANSWER = "Developers with a day job who have 3 unfinished side projects"
NEW_RUN = {"idea": IDEA, "budget": 5000, "currency": "PHP", "hours": 6, "skills": "coding"}
DAY_LIMIT = 2.00
HERE = "http://127.0.0.1:8787"


class NeverCalled:
    """Stands in for the AI where no AI call may happen."""

    def __getattr__(self, name):
        raise AssertionError(f"the AI was called: {name}")


def no_page(url):
    raise AssertionError(f"a web page was opened: {url}")


def client_for(tmp_path, mode="fake", ai=None, examples_dir=None, read_page=no_page, **settings):
    settings = Settings(db_path=str(tmp_path / "runs.db"), **settings)
    app = create_app(settings=settings, ai=ai if ai is not None else FakeAI(), mode=mode, now=lambda: NOW,
                     spawn=lambda job: job(), examples_dir=examples_dir or tmp_path / "no-examples", read_page=read_page)
    return TestClient(app, base_url=HERE)


def demo_client(tmp_path):
    """No key: only the saved examples, and any AI call fails the test."""
    return client_for(tmp_path, mode="demo", ai=NeverCalled(), examples_dir=EXAMPLES)


def grill_to_the_end(client):
    move = client.post("/api/runs", json=NEW_RUN).json()
    run_id = move["run"]
    while move["kind"] != "research":
        move = client.post(f"/api/runs/{run_id}/answer", json={"text": ANSWER}).json()
    return run_id


def read_stream(client, url):
    events = []
    with client.stream("GET", url) as response:
        assert response.headers["content-type"].startswith("text/event-stream")
        name = None
        for line in response.iter_lines():
            if line.startswith("event: "):
                name = line[7:]
            elif line.startswith("data: "):
                events.append((name, json.loads(line[6:])))
    return events


def test_status_names_the_mode_and_the_limits(tmp_path):
    status = client_for(tmp_path).get("/api/status").json()
    assert status["mode"] == "fake"
    assert status["limits"] == {"questions": 5, "searches": 10, "cost_report": 0.5, "cost_day": 2.0, "cost_total": 5.0}
    assert status["block"] is None


def test_without_a_key_a_run_cannot_start_and_the_ai_is_never_called(tmp_path):
    client = client_for(tmp_path, mode="demo", ai=NeverCalled())
    assert client.get("/api/status").json()["mode"] == "demo"
    refused = client.post("/api/runs", json=NEW_RUN)
    assert refused.status_code == 409
    assert "examples" in refused.json()["message"]
    assert client.get("/api/runs").json() == []


def test_a_whole_run_over_http(tmp_path):
    client = client_for(tmp_path)
    first = client.post("/api/runs", json=NEW_RUN).json()
    assert (first["kind"], first["n"], first["of"]) == ("ask", 1, 5)

    run_id = grill_to_the_end(client)
    events = read_stream(client, f"/api/runs/{run_id}/stream")
    assert events[-1] == ("end", {"status": "done"})
    kinds = [data["kind"] for name, data in events if name == "step"]
    assert kinds[0] == "ask" and "brief" in kinds and kinds[-1] == "done"

    made = client.get(f"/api/runs/{run_id}").json()
    assert made["verdict"] in VERDICTS and made["reason"] and made["unknowns"] and made["test"]

    listed = client.get("/api/runs").json()
    assert [run["id"] for run in listed] == [run_id, first["run"]]


def test_the_stream_carries_running_totals_and_can_resume(tmp_path):
    client = client_for(tmp_path)
    run_id = grill_to_the_end(client)
    events = [data for name, data in read_stream(client, f"/api/runs/{run_id}/stream") if name == "step"]
    made = client.get(f"/api/runs/{run_id}").json()
    assert events[-1]["totals"]["cost"] == pytest.approx(made["totals"]["cost"])
    assert events[-1]["totals"]["searches"] == made["totals"]["searches"]

    later = [data for name, data in read_stream(client, f"/api/runs/{run_id}/stream?after={events[3]['n']}") if name == "step"]
    assert later == events[4:]


def test_the_result_answers_stop_or_continue(tmp_path):
    client = client_for(tmp_path)
    run_id = grill_to_the_end(client)
    test = client.get(f"/api/runs/{run_id}").json()["test"]
    below = client.post(f"/api/runs/{run_id}/result", json={"number": test["stop_below"] - 1}).json()
    assert below["outcome"] == "Stop"
    at = client.post(f"/api/runs/{run_id}/result", json={"number": test["stop_below"]}).json()
    assert at["outcome"] == "Continue"
    assert client.get(f"/api/runs/{run_id}").json()["result"] == {"number": test["stop_below"], "outcome": "Continue"}


def test_a_result_above_the_number_asked_is_refused(tmp_path):
    client = client_for(tmp_path)
    run_id = grill_to_the_end(client)
    out_of = client.get(f"/api/runs/{run_id}").json()["test"]["out_of"]
    refused = client.post(f"/api/runs/{run_id}/result", json={"number": out_of + 1})
    assert refused.status_code == 422 and str(out_of) in refused.json()["message"]


def test_a_result_before_the_report_is_refused(tmp_path):
    client = client_for(tmp_path)
    run_id = client.post("/api/runs", json=NEW_RUN).json()["run"]
    assert client.post(f"/api/runs/{run_id}/result", json={"number": 1}).status_code == 409


def test_a_run_starts_from_the_idea_alone(tmp_path):
    client = client_for(tmp_path)
    started = client.post("/api/runs", json={"idea": IDEA})
    assert started.status_code == 200 and started.json()["kind"] == "ask"
    profile = client.get(f"/api/runs/{started.json()['run']}").json()["profile"]
    assert (profile["budget"], profile["hours"], profile["skills"]) == (0, 0, "")


@pytest.mark.parametrize("change, word", [
    ({"idea": "  "}, "idea"),
    ({"idea": "x" * 2001}, "idea"),
    ({"budget": -1}, "budget"),
    ({"hours": -1}, "hours"),
    ({"hours": 169}, "hours"),
    ({"currency": "DOGE"}, "currency"),
])
def test_bad_input_gets_a_plain_message(tmp_path, change, word):
    refused = client_for(tmp_path).post("/api/runs", json={**NEW_RUN, **change})
    assert refused.status_code == 422
    assert word in refused.json()["message"].lower()


def test_an_answer_over_the_limit_is_refused(tmp_path):
    client = client_for(tmp_path)
    run_id = client.post("/api/runs", json=NEW_RUN).json()["run"]
    refused = client.post(f"/api/runs/{run_id}/answer", json={"text": "x" * 1001})
    assert refused.status_code == 422 and "answer" in refused.json()["message"].lower()


def test_answering_with_no_question_waiting_is_refused(tmp_path):
    client = client_for(tmp_path)
    run_id = grill_to_the_end(client)
    assert client.post(f"/api/runs/{run_id}/answer", json={"text": ANSWER}).status_code == 409


def test_unknown_runs_are_not_found(tmp_path):
    client = client_for(tmp_path)
    assert client.get("/api/runs/nope").status_code == 404
    assert client.get("/api/runs/nope/stream").status_code == 404
    assert client.post("/api/runs/nope/result", json={"number": 1}).status_code == 404


def test_the_daily_limit_stops_new_live_runs_with_a_plain_message(tmp_path):
    client = client_for(tmp_path, mode="live")
    run_id = grill_to_the_end(client)
    app_store = client.app.state.store
    app_store.add_step(run_id, "search", "spend the rest of today's limit", cost=DAY_LIMIT)

    refused = client.post("/api/runs", json=NEW_RUN)
    assert refused.status_code == 409
    assert "daily limit" in refused.json()["message"]
    assert "daily limit" in client.get("/api/status").json()["block"]


def test_the_total_limit_stops_new_live_runs_with_a_plain_message(tmp_path):
    client = client_for(tmp_path, mode="live", max_cost_day=100.0)
    run_id = grill_to_the_end(client)
    client.app.state.store.add_step(run_id, "search", "spend the total limit", cost=5.00)
    refused = client.post("/api/runs", json=NEW_RUN)
    assert refused.status_code == 409 and "total limit" in refused.json()["message"]


def test_scripted_runs_are_never_stopped_by_money_limits(tmp_path):
    client = client_for(tmp_path, mode="fake")
    run_id = grill_to_the_end(client)
    client.app.state.store.add_step(run_id, "search", "pretend spend", cost=99.0)
    assert client.post("/api/runs", json=NEW_RUN).status_code == 200


def test_with_no_key_the_saved_examples_open_without_any_ai_call(tmp_path):
    client = demo_client(tmp_path)
    listed = client.get("/api/examples").json()
    assert [example["slug"] for example in listed] == ["idea-tester", "clinic-reminders", "ai-productivity-app"]
    assert {example["verdict"] for example in listed} == set(VERDICTS)
    for example in listed:
        opened = client.get(f"/api/examples/{example['slug']}").json()
        assert opened["report"]["verdict"] == example["verdict"]
        assert "Built by hand" in opened["note"]


def test_an_example_replays_its_research_steps(tmp_path):
    client = demo_client(tmp_path)
    events = read_stream(client, "/api/examples/clinic-reminders/stream?fast=1")
    steps = [data for name, data in events if name == "step"]
    assert [step["kind"] for step in steps[:2]] == ["now", "brief"] and steps[-1]["kind"] == "done"
    assert [step["kind"] for step in steps].count("card") == 8
    assert steps[-1]["totals"] == {"searches": 6, "cost": 0.0}
    assert events[-1] == ("end", {"status": "done"})


def test_an_example_answers_stop_or_continue_and_saves_nothing(tmp_path):
    client = demo_client(tmp_path)
    assert client.post("/api/examples/idea-tester/result", json={"number": 2}).json() == {"number": 2, "outcome": "Stop"}
    assert client.post("/api/examples/idea-tester/result", json={"number": 4}).json() == {"number": 4, "outcome": "Continue"}
    assert client.post("/api/examples/idea-tester/result", json={"number": 11}).status_code == 422
    assert client.get("/api/examples/idea-tester").json()["report"]["result"] == {"number": None, "outcome": None}
    assert client.get("/api/runs").json() == []


def test_an_unknown_example_is_not_found(tmp_path):
    client = demo_client(tmp_path)
    assert client.get("/api/examples/nope").status_code == 404
    assert client.get("/api/examples/nope/stream").status_code == 404


class DownOnce(FakeAI):
    def __init__(self):
        super().__init__()
        self.down = True

    def ask(self, *args):
        if self.down:
            self.down = False
            raise RuntimeError("secret upstream detail")
        return super().ask(*args)


def test_when_the_ai_is_down_the_page_gets_a_plain_message_and_can_try_again(tmp_path):
    client = client_for(tmp_path, ai=DownOnce())
    failed = client.post("/api/runs", json=NEW_RUN)
    assert failed.status_code == 502
    assert "did not answer" in failed.json()["message"] and "secret" not in failed.text
    again = client.post(f"/api/runs/{failed.json()['run']}/next", json={})
    assert again.status_code == 200 and again.json()["kind"] == "ask"
    assert client.post(f"/api/runs/{failed.json()['run']}/next", json={}).status_code == 409


class DownOnSecondAsk(FakeAI):
    """Every later topic is already answered, and the first try at saying so fails."""

    def __init__(self):
        super().__init__(skip=("now", "pays", "smallest", "why_you"))
        self.asks = 0

    def ask(self, *args):
        self.asks += 1
        if self.asks == 2:
            raise RuntimeError("down")
        return super().ask(*args)


def test_carrying_on_starts_the_research_when_no_question_is_left(tmp_path):
    client = client_for(tmp_path, ai=DownOnSecondAsk())
    run_id = client.post("/api/runs", json=NEW_RUN).json()["run"]
    assert client.post(f"/api/runs/{run_id}/answer", json={"text": ANSWER}).status_code == 502
    assert client.post(f"/api/runs/{run_id}/next", json={}).json()["kind"] == "research"
    assert client.get(f"/api/runs/{run_id}").json()["status"] == "done"


def test_an_idea_that_needs_no_questions_goes_straight_to_research(tmp_path):
    client = client_for(tmp_path, ai=FakeAI(skip=("who", "now", "pays", "smallest", "why_you")))
    move = client.post("/api/runs", json=NEW_RUN).json()
    assert move["kind"] == "research"
    assert client.get(f"/api/runs/{move['run']}").json()["status"] == "done"
