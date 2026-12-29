"""SQLite storage. Every step of a run is kept with its time, tokens and cost."""

import json
import secrets
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
  id TEXT PRIMARY KEY, created_at TEXT NOT NULL, mode TEXT NOT NULL, model TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'grill',
  idea TEXT NOT NULL, budget REAL NOT NULL, currency TEXT NOT NULL, hours REAL NOT NULL, skills TEXT NOT NULL,
  brief TEXT, checklist TEXT, verdict TEXT, reason TEXT, unknowns TEXT, guesses TEXT, field TEXT, test TEXT, notes TEXT,
  result_number INTEGER, result_outcome TEXT,
  ms INTEGER NOT NULL DEFAULT 0, input_tokens INTEGER NOT NULL DEFAULT 0, output_tokens INTEGER NOT NULL DEFAULT 0,
  searches INTEGER NOT NULL DEFAULT 0, cost REAL NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS turns (
  run_id TEXT NOT NULL, n INTEGER NOT NULL, topic TEXT NOT NULL, question TEXT NOT NULL,
  answer TEXT, push TEXT, push_answer TEXT, PRIMARY KEY (run_id, n)
);
CREATE TABLE IF NOT EXISTS steps (
  run_id TEXT NOT NULL, n INTEGER NOT NULL, kind TEXT NOT NULL, label TEXT NOT NULL, data TEXT,
  ms INTEGER NOT NULL DEFAULT 0, input_tokens INTEGER NOT NULL DEFAULT 0, output_tokens INTEGER NOT NULL DEFAULT 0,
  searches INTEGER NOT NULL DEFAULT 0, cost REAL NOT NULL DEFAULT 0, PRIMARY KEY (run_id, n)
);
CREATE TABLE IF NOT EXISTS sources (
  run_id TEXT NOT NULL, n INTEGER NOT NULL, url TEXT NOT NULL, title TEXT, page_age TEXT, PRIMARY KEY (run_id, n)
);
CREATE TABLE IF NOT EXISTS cards (
  run_id TEXT NOT NULL, n INTEGER NOT NULL, claim TEXT NOT NULL, quote TEXT NOT NULL, source_n INTEGER NOT NULL,
  side TEXT NOT NULL, tag TEXT NOT NULL, line INTEGER, checked TEXT NOT NULL, PRIMARY KEY (run_id, n)
);
CREATE TABLE IF NOT EXISTS assumptions (
  run_id TEXT NOT NULL, n INTEGER NOT NULL, text TEXT NOT NULL, standing TEXT, PRIMARY KEY (run_id, n)
);
"""

# Steps recorded while the questions are asked. The research steps come after them.
GRILL_STEPS = ("ask", "review", "skip")

_JSON_COLUMNS = {"brief", "checklist", "unknowns", "guesses", "field", "test", "notes"}
_RUN_COLUMNS = _JSON_COLUMNS | {"status", "verdict", "reason", "result_number", "result_outcome"}
_TURN_COLUMNS = {"answer", "push", "push_answer"}


class Store:
    def __init__(self, path=None):
        """With no path the store lives in memory and is gone on close(): the public copy keeps nothing."""
        self._memory = path is None
        if self._memory:
            self.path = ":memory:"
            # A database in memory belongs to its connection, so this one is kept open and every call shares it.
            self._held = sqlite3.connect(self.path, check_same_thread=False)
            self._held.row_factory = sqlite3.Row
            self._turn = threading.RLock()
        else:
            self.path = str(path)
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self._open() as db:
            db.executescript(SCHEMA)

    def close(self) -> None:
        if self._memory:
            self._held.close()

    # On disk, one short-lived connection per call: the research thread and the web requests share the file, not a connection.
    @contextmanager
    def _open(self):
        if self._memory:
            with self._turn:
                try:
                    yield self._held
                    self._held.commit()
                except BaseException:
                    self._held.rollback()
                    raise
            return
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA journal_mode=WAL")
        try:
            yield db
            db.commit()
        finally:
            db.close()

    def _rows(self, sql, args=()):
        with self._open() as db:
            return [dict(row) for row in db.execute(sql, args)]

    def _next_n(self, db, table, run_id) -> int:
        return db.execute(f"SELECT COALESCE(MAX(n), 0) + 1 FROM {table} WHERE run_id = ?", (run_id,)).fetchone()[0]

    def new_run(self, *, idea, budget, currency, hours, skills, mode, model, at) -> str:
        run_id = secrets.token_hex(6)
        with self._open() as db:
            db.execute(
                "INSERT INTO runs (id, created_at, mode, model, idea, budget, currency, hours, skills) VALUES (?,?,?,?,?,?,?,?,?)",
                (run_id, at, mode, model, idea, budget, currency, hours, skills),
            )
        return run_id

    def run(self, run_id) -> dict | None:
        rows = self._rows("SELECT * FROM runs WHERE id = ?", (run_id,))
        if not rows:
            return None
        run = rows[0]
        for column in _JSON_COLUMNS:
            if run[column] is not None:
                run[column] = json.loads(run[column])
        return run

    def runs(self) -> list[dict]:
        return self._rows(
            "SELECT id, created_at, mode, status, idea, verdict, test, result_outcome FROM runs ORDER BY created_at DESC, rowid DESC"
        )

    def set_run(self, run_id, **fields) -> None:
        unknown = set(fields) - _RUN_COLUMNS
        if unknown:
            raise ValueError(f"not a run column: {sorted(unknown)}")
        values = [json.dumps(v) if k in _JSON_COLUMNS and v is not None else v for k, v in fields.items()]
        with self._open() as db:
            db.execute(f"UPDATE runs SET {', '.join(f'{k} = ?' for k in fields)} WHERE id = ?", (*values, run_id))

    def redo(self, run_id, *, mode) -> None:
        """Throw away a run's research so it can run again in another mode. The idea, the answers and the brief stay."""
        marks = ",".join("?" for _ in GRILL_STEPS)
        with self._open() as db:
            db.execute(f"DELETE FROM steps WHERE run_id = ? AND kind NOT IN ({marks})", (run_id, *GRILL_STEPS))
            for table in ("sources", "cards", "assumptions"):
                db.execute(f"DELETE FROM {table} WHERE run_id = ?", (run_id,))
            db.execute(
                "UPDATE runs SET mode = ?, status = 'ready', checklist = NULL, verdict = NULL, reason = NULL, unknowns = NULL,"
                " guesses = NULL, field = NULL, test = NULL, notes = NULL, result_number = NULL, result_outcome = NULL,"
                " (ms, input_tokens, output_tokens, searches, cost) = (SELECT COALESCE(SUM(ms), 0), COALESCE(SUM(input_tokens), 0),"
                " COALESCE(SUM(output_tokens), 0), COALESCE(SUM(searches), 0), COALESCE(SUM(cost), 0) FROM steps WHERE run_id = ?)"
                " WHERE id = ?",
                (mode, run_id, run_id),
            )

    def add_turn(self, run_id, *, topic, question) -> int:
        with self._open() as db:
            n = self._next_n(db, "turns", run_id)
            db.execute("INSERT INTO turns (run_id, n, topic, question) VALUES (?,?,?,?)", (run_id, n, topic, question))
        return n

    def set_turn(self, run_id, n, **fields) -> None:
        unknown = set(fields) - _TURN_COLUMNS
        if unknown:
            raise ValueError(f"not a turn column: {sorted(unknown)}")
        with self._open() as db:
            db.execute(f"UPDATE turns SET {', '.join(f'{k} = ?' for k in fields)} WHERE run_id = ? AND n = ?", (*fields.values(), run_id, n))

    def turns(self, run_id) -> list[dict]:
        return self._rows("SELECT n, topic, question, answer, push, push_answer FROM turns WHERE run_id = ? ORDER BY n", (run_id,))

    def add_step(self, run_id, kind, label, *, data=None, ms=0, input_tokens=0, output_tokens=0, searches=0, cost=0.0) -> int:
        with self._open() as db:
            n = self._next_n(db, "steps", run_id)
            db.execute(
                "INSERT INTO steps (run_id, n, kind, label, data, ms, input_tokens, output_tokens, searches, cost) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (run_id, n, kind, label, None if data is None else json.dumps(data), ms, input_tokens, output_tokens, searches, cost),
            )
            db.execute(
                "UPDATE runs SET ms = ms + ?, input_tokens = input_tokens + ?, output_tokens = output_tokens + ?, searches = searches + ?, cost = cost + ? WHERE id = ?",
                (ms, input_tokens, output_tokens, searches, cost, run_id),
            )
        return n

    def steps(self, run_id, after=0) -> list[dict]:
        steps = self._rows(
            "SELECT n, kind, label, data, ms, input_tokens, output_tokens, searches, cost FROM steps WHERE run_id = ? AND n > ? ORDER BY n",
            (run_id, after),
        )
        for step in steps:
            step["data"] = json.loads(step["data"]) if step["data"] is not None else None
        return steps

    def add_source(self, run_id, *, url, title, page_age) -> int:
        with self._open() as db:
            known = db.execute("SELECT n FROM sources WHERE run_id = ? AND url = ?", (run_id, url)).fetchone()
            if known:
                return known[0]
            n = self._next_n(db, "sources", run_id)
            db.execute("INSERT INTO sources (run_id, n, url, title, page_age) VALUES (?,?,?,?,?)", (run_id, n, url, title, page_age))
        return n

    def sources(self, run_id) -> list[dict]:
        return self._rows("SELECT n, url, title, page_age FROM sources WHERE run_id = ? ORDER BY n", (run_id,))

    def add_card(self, run_id, *, claim, quote, source_n, side, tag, line, checked) -> int:
        with self._open() as db:
            n = self._next_n(db, "cards", run_id)
            db.execute(
                "INSERT INTO cards (run_id, n, claim, quote, source_n, side, tag, line, checked) VALUES (?,?,?,?,?,?,?,?,?)",
                (run_id, n, claim, quote, source_n, side, tag, line, checked),
            )
        return n

    def cards(self, run_id) -> list[dict]:
        return self._rows("SELECT n, claim, quote, source_n, side, tag, line, checked FROM cards WHERE run_id = ? ORDER BY n", (run_id,))

    def set_assumptions(self, run_id, lines: list[str]) -> None:
        with self._open() as db:
            db.execute("DELETE FROM assumptions WHERE run_id = ?", (run_id,))
            db.executemany("INSERT INTO assumptions (run_id, n, text) VALUES (?,?,?)", [(run_id, n, text) for n, text in enumerate(lines, 1)])

    def set_standing(self, run_id, n, standing) -> None:
        with self._open() as db:
            db.execute("UPDATE assumptions SET standing = ? WHERE run_id = ? AND n = ?", (standing, run_id, n))

    def assumptions(self, run_id) -> list[dict]:
        return self._rows("SELECT n, text, standing FROM assumptions WHERE run_id = ? ORDER BY n", (run_id,))

    def spent(self, since: str | None = None) -> float:
        """Dollars spent by live runs, from a day (YYYY-MM-DD) onward or in all."""
        sql = "SELECT COALESCE(SUM(cost), 0) FROM runs WHERE mode = 'live'"
        with self._open() as db:
            if since:
                return db.execute(sql + " AND created_at >= ?", (since,)).fetchone()[0]
            return db.execute(sql).fetchone()[0]
