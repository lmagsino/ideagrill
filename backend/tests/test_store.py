import sqlite3

import pytest

from ideagrill.store import Store

IDEA = "A web page that tests an idea"
MORNING = "2026-12-29T08:00:00"
NEXT_DAY = "2026-12-30T08:00:00"


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "runs.db")


def new_run(store, mode="live", at=MORNING):
    return store.new_run(idea=IDEA, budget=5000, currency="PHP", hours=6, skills="coding", mode=mode, model="m", at=at)


def test_a_run_is_saved_and_read_back(store):
    run_id = new_run(store)
    run = store.run(run_id)
    assert (run["idea"], run["budget"], run["currency"], run["hours"], run["skills"]) == (IDEA, 5000, "PHP", 6, "coding")
    assert run["status"] == "grill"
    assert store.run("no-such-run") is None


def test_lists_and_dictionaries_survive_the_round_trip(store):
    run_id = new_run(store)
    store.set_run(run_id, unknowns=["a", "b"], test={"do": "x", "stop_below": 3}, verdict="Test it", status="done")
    run = store.run(run_id)
    assert run["unknowns"] == ["a", "b"]
    assert run["test"] == {"do": "x", "stop_below": 3}
    assert run["verdict"] == "Test it"


def test_an_unknown_column_is_refused(store):
    with pytest.raises(ValueError):
        store.set_run(new_run(store), no_such_column=1)


def test_turns_keep_their_order_and_their_push(store):
    run_id = new_run(store)
    first = store.add_turn(run_id, topic="who", question="Who has this problem?")
    store.set_turn(run_id, first, answer="everyone", push="Name one kind of person.")
    store.set_turn(run_id, first, push_answer="Developers with a day job")
    second = store.add_turn(run_id, topic="now", question="What do they do now?")
    turns = store.turns(run_id)
    assert [t["n"] for t in turns] == [first, second] == [1, 2]
    assert turns[0]["push_answer"] == "Developers with a day job"
    assert turns[1]["answer"] is None


def test_every_step_is_stored_in_order_with_time_tokens_and_cost(store):
    run_id = new_run(store)
    store.add_step(run_id, "search", "who already does this", data={"query": "q"}, ms=1200, input_tokens=900, output_tokens=100, searches=2, cost=0.03)
    store.add_step(run_id, "check", "1 quote supports its claim", ms=300, input_tokens=200, output_tokens=20, cost=0.01)
    steps = store.steps(run_id)
    assert [(s["n"], s["kind"]) for s in steps] == [(1, "search"), (2, "check")]
    assert steps[0]["data"] == {"query": "q"}
    assert (steps[0]["ms"], steps[0]["input_tokens"], steps[0]["output_tokens"], steps[0]["searches"]) == (1200, 900, 100, 2)
    assert store.steps(run_id, after=1) == steps[1:]


def test_run_totals_add_up_from_the_steps(store):
    run_id = new_run(store)
    store.add_step(run_id, "search", "a", ms=1200, input_tokens=900, output_tokens=100, searches=2, cost=0.03)
    store.add_step(run_id, "check", "b", ms=300, input_tokens=200, output_tokens=20, cost=0.01)
    run = store.run(run_id)
    assert (run["ms"], run["input_tokens"], run["output_tokens"], run["searches"]) == (1500, 1100, 120, 2)
    assert run["cost"] == pytest.approx(0.04)


def test_a_source_is_kept_once_exactly_as_search_returned_it(store):
    run_id = new_run(store)
    first = store.add_source(run_id, url="https://example.org/a", title="A page", page_age="10 Feb 2025")
    again = store.add_source(run_id, url="https://example.org/a", title="Another title", page_age=None)
    other = store.add_source(run_id, url="https://example.org/b", title="B", page_age=None)
    assert (first, again, other) == (1, 1, 2)
    assert store.sources(run_id)[0] == {"n": 1, "url": "https://example.org/a", "title": "A page", "page_age": "10 Feb 2025"}


def test_cards_and_assumptions_are_stored(store):
    run_id = new_run(store)
    store.set_assumptions(run_id, ["People have the problem.", "Nobody offers this free."])
    source = store.add_source(run_id, url="https://example.org/a", title="A", page_age=None)
    card = store.add_card(run_id, claim="A claim", quote="a quote", source_n=source, side="against", tag="did", line=2, checked="supported")
    store.set_standing(run_id, 2, "contradicted")
    assert store.cards(run_id) == [
        {"n": card, "claim": "A claim", "quote": "a quote", "source_n": 1, "side": "against", "tag": "did", "line": 2, "checked": "supported"}
    ]
    assert store.assumptions(run_id) == [
        {"n": 1, "text": "People have the problem.", "standing": None},
        {"n": 2, "text": "Nobody offers this free.", "standing": "contradicted"},
    ]


def test_spending_counts_live_runs_only_and_can_start_from_a_day(store):
    live_today = new_run(store, mode="live", at=MORNING)
    live_tomorrow = new_run(store, mode="live", at=NEXT_DAY)
    scripted = new_run(store, mode="fake", at=MORNING)
    store.add_step(live_today, "search", "a", cost=0.20)
    store.add_step(live_tomorrow, "search", "a", cost=0.30)
    store.add_step(scripted, "search", "a", cost=9.99)
    assert store.spent() == pytest.approx(0.50)
    assert store.spent(since="2026-12-30") == pytest.approx(0.30)


def test_past_runs_are_listed_newest_first(store):
    older = new_run(store, at=MORNING)
    newer = new_run(store, at=NEXT_DAY)
    assert [r["id"] for r in store.runs()] == [newer, older]


def test_a_store_with_no_path_lives_in_memory_and_writes_no_file(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    store = Store()
    run_id = new_run(store)
    store.add_turn(run_id, topic="who", question="Who is it for?")
    assert store.run(run_id)["idea"] == IDEA
    assert [turn["topic"] for turn in store.turns(run_id)] == ["who"]
    assert list(tmp_path.iterdir()) == []
    store.close()


def test_two_stores_in_memory_share_nothing():
    first, second = Store(), Store()
    run_id = new_run(first)
    assert second.run(run_id) is None
    assert second.runs() == []
    first.close()
    second.close()


def test_closing_a_store_in_memory_drops_what_it_held():
    store = Store()
    new_run(store)
    store.close()
    with pytest.raises(sqlite3.ProgrammingError):
        store.runs()


def test_a_store_in_memory_needs_no_shared_cache_and_no_address():
    """Some builds of SQLite leave the shared cache out, and the public copy's host is not ours to choose."""
    store = Store()
    assert store.path == ":memory:"
    store.close()


def test_a_failed_write_in_memory_is_undone(monkeypatch):
    store = Store()
    run_id = new_run(store)
    with pytest.raises(ValueError):
        with store._open() as db:
            db.execute("UPDATE runs SET idea = 'half done' WHERE id = ?", (run_id,))
            raise ValueError("stopped half-way")
    assert store.run(run_id)["idea"] == IDEA
    store.close()


def test_a_store_in_memory_can_be_used_from_another_thread():
    import threading

    store = Store()
    made = []
    worker = threading.Thread(target=lambda: made.append(new_run(store)))
    worker.start()
    worker.join()
    assert store.run(made[0])["idea"] == IDEA
    store.close()


def test_closing_a_store_on_disk_keeps_its_runs(store):
    run_id = new_run(store)
    store.close()
    assert store.run(run_id)["idea"] == IDEA
