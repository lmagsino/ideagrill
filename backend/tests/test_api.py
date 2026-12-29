import json

import pytest
from fastapi.testclient import TestClient
from shared import IDEA, NOW

from ideagrill.ai.fake import FakeAI
from ideagrill.config import Settings
from ideagrill.main import create_app
from ideagrill.verdict import VERDICTS

ANSWER = "Developers with a day job who have 3 unfinished side projects"
NEW_RUN = {"idea": IDEA, "budget": 5000, "currency": "PHP", "hours": 6, "skills": "coding"}
DAY_LIMIT = 2.00


class NeverCalled:
    """Stands in for the AI where no AI call may happen."""

    def __getattr__(self, name):
        raise AssertionError(f"the AI was called: {name}")


def client_for(tmp_path, mode="fake", ai=None, **settings):
    settings = Settings(db_path=str(tmp_path / "runs.db"), **settings)
    app = create_app(settings=settings, ai=ai if ai is not None else FakeAI(), mode=mode, now=lambda: NOW,
                     spawn=lambda job: job(), examples_dir=tmp_path / "no-examples")
    return TestClient(app)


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


@pytest.mark.parametrize("change, word", [
    ({"idea": "  "}, "idea"),
    ({"idea": "x" * 2001}, "idea"),
    ({"budget": -1}, "budget"),
    ({"hours": 0}, "hours"),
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
