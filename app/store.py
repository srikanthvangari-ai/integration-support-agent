"""One SQLite file: investigations, their steps, proposals, the simulated systems and a log that shows tampering."""
import hashlib
import json
import logging
import sqlite3
import time
from collections.abc import Callable
from contextlib import contextmanager
from pathlib import Path

TABLES = """
CREATE TABLE IF NOT EXISTS runs (id INTEGER PRIMARY KEY, ticket TEXT, started_by TEXT, status TEXT, model TEXT,
    message TEXT DEFAULT '', tokens INTEGER DEFAULT 0, started REAL);
CREATE TABLE IF NOT EXISTS steps (run INTEGER, number INTEGER, tool TEXT, args TEXT, ok INTEGER, result TEXT, ms INTEGER,
    PRIMARY KEY (run, number));
CREATE TABLE IF NOT EXISTS proposals (id INTEGER PRIMARY KEY, run INTEGER, body TEXT, checks TEXT, status TEXT,
    decided_by TEXT DEFAULT '', outcome TEXT DEFAULT '', created REAL);
CREATE TABLE IF NOT EXISTS state (name TEXT PRIMARY KEY, body TEXT);
CREATE TABLE IF NOT EXISTS log (id INTEGER PRIMARY KEY, at REAL, event TEXT, body TEXT, hash TEXT);
"""
events = logging.getLogger("events")   # silent unless LOG_EVENTS=1, see app/main.py
events.propagate = False
events.addHandler(logging.NullHandler())


def chain(previous: str, at: float, event: str, body: str) -> str:
    return hashlib.sha256(json.dumps([previous, at, event, body]).encode()).hexdigest()


class Store:
    def __init__(self, path: Path | str):
        self.path = str(path)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with self.open() as db:
            db.executescript(TABLES)

    @contextmanager
    def open(self):
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            db.execute("BEGIN IMMEDIATE")
            yield db
            if db.in_transaction:
                db.execute("COMMIT")
        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise
        finally:
            db.close()

    def _log(self, db, event: str, **details) -> None:
        last = db.execute("SELECT hash FROM log ORDER BY id DESC LIMIT 1").fetchone()
        at, body = time.time(), json.dumps(details, sort_keys=True)
        db.execute("INSERT INTO log (at, event, body, hash) VALUES (?,?,?,?)",
                   (at, event, body, chain(last["hash"] if last else "", at, event, body)))
        events.info(json.dumps({"event": event, **details}))

    def log_is_intact(self) -> bool:
        previous = ""
        with self.open() as db:
            for row in db.execute("SELECT * FROM log ORDER BY id"):
                if row["hash"] != chain(previous, row["at"], row["event"], row["body"]):
                    return False
                previous = row["hash"]
        return True

    def log(self) -> list[dict]:
        with self.open() as db:
            return [{"event": r["event"], **json.loads(r["body"])} for r in db.execute("SELECT * FROM log ORDER BY id")]

    # Investigations

    def start(self, ticket: str, person: str, model: str) -> int:
        with self.open() as db:
            run = db.execute("INSERT INTO runs (ticket, started_by, status, model, started) VALUES (?,?,?,?,?)",
                             (ticket, person, "working", model, time.time())).lastrowid
            self._log(db, "started", run=run, by=person, model=model)
        return run

    def add_step(self, run: int, tool: str, args: dict, ok: bool, result: str, ms: int) -> int:
        with self.open() as db:
            number = db.execute("SELECT COUNT(*) FROM steps WHERE run=?", (run,)).fetchone()[0] + 1
            db.execute("INSERT INTO steps VALUES (?,?,?,?,?,?,?)", (run, number, tool, json.dumps(args), ok, result, ms))
            self._log(db, "step", run=run, number=number, tool=tool, args=args, ok=ok, ms=ms)
        return number

    def steps(self, run: int) -> list[dict]:
        with self.open() as db:
            return [{**dict(r), "args": json.loads(r["args"]), "ok": bool(r["ok"])}
                    for r in db.execute("SELECT * FROM steps WHERE run=? ORDER BY number", (run,))]

    def finish(self, run: int, status: str, message: str = "", tokens: int = 0) -> None:
        with self.open() as db:
            db.execute("UPDATE runs SET status=?, message=?, tokens=? WHERE id=?", (status, message, tokens, run))
            self._log(db, "finished", run=run, status=status, tokens=tokens)

    def runs(self) -> list[dict]:
        with self.open() as db:
            return [dict(r) for r in db.execute(
                "SELECT runs.*, proposals.status AS decision FROM runs LEFT JOIN proposals ON run=runs.id ORDER BY runs.id DESC LIMIT 50")]

    def run(self, run: int) -> dict:
        with self.open() as db:
            row = db.execute("SELECT * FROM runs WHERE id=?", (run,)).fetchone()
        if not row:
            raise LookupError("No such investigation")
        return dict(row)

    # Proposals

    def propose(self, run: int, body: dict, checks: list[str]) -> int:
        with self.open() as db:
            if db.execute("SELECT 1 FROM proposals WHERE run=?", (run,)).fetchone():
                raise ValueError("This investigation already has a proposal")
            number = db.execute("INSERT INTO proposals (run, body, checks, status, created) VALUES (?,?,?,?,?)",
                                (run, json.dumps(body), json.dumps(checks), "open", time.time())).lastrowid
            self._log(db, "proposed", run=run, proposal=number, action=body["action"], interface=body["interface"])
        return number

    def proposal(self, run: int) -> dict | None:
        with self.open() as db:
            row = db.execute("SELECT * FROM proposals WHERE run=?", (run,)).fetchone()
        return {**dict(row), "body": json.loads(row["body"]), "checks": json.loads(row["checks"])} if row else None

    def claim(self, proposal: int, person: str, status: str) -> bool:
        """Move an open proposal on. Only one caller can win, so two clicks never run an action twice."""
        with self.open() as db:
            won = db.execute("UPDATE proposals SET status=?, decided_by=? WHERE id=? AND status='open'",
                             (status, person, proposal)).rowcount == 1
            if won:
                self._log(db, "decided", proposal=proposal, by=person, status=status)
        return won

    def settle(self, proposal: int, status: str, outcome: str) -> None:
        with self.open() as db:
            db.execute("UPDATE proposals SET status=?, outcome=? WHERE id=?", (status, outcome, proposal))
            self._log(db, "settled", proposal=proposal, status=status, outcome=outcome)

    # State of the simulated systems

    def read_state(self, name: str) -> dict | None:
        with self.open() as db:
            row = db.execute("SELECT body FROM state WHERE name=?", (name,)).fetchone()
        return json.loads(row["body"]) if row else None

    def change_state(self, name: str, change: Callable[[dict], object]):
        with self.open() as db:
            row = db.execute("SELECT body FROM state WHERE name=?", (name,)).fetchone()
            body = json.loads(row["body"]) if row else {}
            answer = change(body)
            db.execute("INSERT OR REPLACE INTO state VALUES (?,?)", (name, json.dumps(body)))
        return answer
