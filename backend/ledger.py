"""A small SQLite file that records who decided what, and on which evidence.

Hindsight finds meaning. This file gives the guarantee: when a piece of evidence turns out
to be wrong, every decision that used it is found, not just the best search matches.
"""
import json
import sqlite3
import threading
from pathlib import Path

from .schemas import Document, Verdict

TABLES = """
CREATE TABLE IF NOT EXISTS decisions (
  case_id TEXT, number INTEGER, at TEXT, by TEXT, verdict TEXT, note_id TEXT,
  review TEXT NOT NULL DEFAULT 'waiting',      -- waiting, approved or rejected
  PRIMARY KEY (case_id, number));
CREATE TABLE IF NOT EXISTS outcomes (case_id TEXT PRIMARY KEY, body TEXT);
CREATE TABLE IF NOT EXISTS notes (note_id TEXT PRIMARY KEY, at TEXT, author TEXT, text TEXT, finding TEXT);
CREATE TABLE IF NOT EXISTS reopened (case_id TEXT PRIMARY KEY, note_id TEXT);
CREATE TABLE IF NOT EXISTS without_memory (case_id TEXT PRIMARY KEY, verdict TEXT);
CREATE TABLE IF NOT EXISTS added_documents (doc_id TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS practice_documents (doc_id TEXT PRIMARY KEY, body TEXT);
"""


class Ledger:
    def __init__(self, path: Path | str):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        self.db.executescript(TABLES)

    def _run(self, sql: str, *values) -> list[sqlite3.Row]:
        with self.lock, self.db:
            return self.db.execute(sql, values).fetchall()

    def seed(self, past: list[dict], notes: list[dict]) -> None:
        """Puts the starting data back. Keeps the saved 'without memory' answers, which do not change."""
        with self.lock, self.db:
            for table in ("decisions", "outcomes", "notes", "reopened", "added_documents"):
                self.db.execute(f"DELETE FROM {table}")
            for case in past:
                d = case["decision"]
                verdict = Verdict(status=d["status"], cause=d["cause"], why=d["why"],
                                  evidence_used=d["evidence_used"], model="")
                self.db.execute("INSERT INTO decisions VALUES (?,?,?,?,?,NULL,'approved')",
                                (case["case_id"], 1, d["at"], d["by"], verdict.model_dump_json()))
                if case["outcome"]:
                    self.db.execute("INSERT INTO outcomes VALUES (?,?)", (case["case_id"], json.dumps(case["outcome"])))
            for n in notes:
                self.db.execute("INSERT INTO notes VALUES (?,?,?,?,NULL)", (n["note_id"], n["at"], n["author"], n["text"]))

    def is_empty(self) -> bool:
        return not self._run("SELECT 1 FROM decisions LIMIT 1")

    # decisions
    def decisions(self, case_id: str | None = None) -> list[dict]:
        where, values = (" WHERE case_id=?", (case_id,)) if case_id else ("", ())
        rows = self._run(f"SELECT * FROM decisions{where} ORDER BY case_id, number", *values)
        return [{**json.loads(r["verdict"]), "case_id": r["case_id"], "number": r["number"], "at": r["at"],
                 "by": r["by"], "note_id": r["note_id"], "review": r["review"]} for r in rows]

    def add_decision(self, case_id: str, at: str, verdict: Verdict, note_id: str | None) -> dict:
        with self.lock:
            number = len(self.decisions(case_id)) + 1
            self._run("INSERT INTO decisions VALUES (?,?,?,?,?,?,'waiting')",
                      case_id, number, at, "ReturnWitness", verdict.model_dump_json(), note_id)
            self._run("DELETE FROM reopened WHERE case_id=?", case_id)
            return self.decisions(case_id)[-1]

    def review(self, case_id: str, number: int, approved: bool) -> None:
        self._run("UPDATE decisions SET review=? WHERE case_id=? AND number=?",
                  "approved" if approved else "rejected", case_id, number)

    # final results
    def outcomes(self) -> dict[str, dict]:
        return {r["case_id"]: json.loads(r["body"]) for r in self._run("SELECT * FROM outcomes")}

    def set_outcome(self, case_id: str, outcome: dict) -> None:
        self._run("INSERT OR REPLACE INTO outcomes VALUES (?,?)", case_id, json.dumps(outcome))

    # notes
    def notes(self) -> list[dict]:
        return [{**dict(r), "finding": json.loads(r["finding"]) if r["finding"] else None}
                for r in self._run("SELECT * FROM notes ORDER BY at DESC, note_id DESC")]

    def add_note(self, note: dict, finding: dict, reopened: list[str]) -> None:
        with self.lock, self.db:
            self.db.execute("INSERT INTO notes VALUES (?,?,?,?,?)",
                            (note["note_id"], note["at"], note["author"], note["text"], json.dumps(finding)))
            for case_id in reopened:
                self.db.execute("INSERT OR REPLACE INTO reopened VALUES (?,?)", (case_id, note["note_id"]))

    def reopened(self) -> dict[str, str]:
        return {r["case_id"]: r["note_id"] for r in self._run("SELECT * FROM reopened")}

    # the same case answered without memory
    def without_memory(self) -> dict[str, dict]:
        return {r["case_id"]: json.loads(r["verdict"]) for r in self._run("SELECT * FROM without_memory")}

    def set_without_memory(self, case_id: str, verdict: Verdict) -> None:
        self._run("INSERT OR REPLACE INTO without_memory VALUES (?,?)", case_id, verdict.model_dump_json())

    # documents added after loading, so a reset knows what to remove from Hindsight
    def mark_added(self, doc_ids: list[str]) -> None:
        for doc_id in doc_ids:
            self._run("INSERT OR IGNORE INTO added_documents VALUES (?)", doc_id)

    def added_documents(self) -> list[str]:
        return [r["doc_id"] for r in self._run("SELECT doc_id FROM added_documents")]

    # practice mode only
    def practice_documents(self) -> list[Document]:
        return [Document.model_validate_json(r["body"]) for r in self._run("SELECT body FROM practice_documents")]

    def practice_save(self, docs: list[Document]) -> None:
        for d in docs:
            self._run("INSERT OR REPLACE INTO practice_documents VALUES (?,?)", d.doc_id, d.model_dump_json())

    def practice_delete(self, doc_ids: list[str]) -> None:
        for doc_id in doc_ids:
            self._run("DELETE FROM practice_documents WHERE doc_id=?", doc_id)
