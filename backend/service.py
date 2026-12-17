"""What ReturnWitness does, step by step. The API and the tests both use this."""
import asyncio
from datetime import datetime, timedelta, timezone

from .cases import approval_document, date_at, day, decision_document, join, load_json, note_document, places
from .config import Settings
from .ledger import Ledger
from .schemas import AppError, NoteFinding, NoteIn
from .trace import Trace

IST = timezone(timedelta(hours=5, minutes=30))


class ReturnWitness:
    def __init__(self, settings: Settings, ledger: Ledger, memory, judge):
        self.settings, self.ledger, self.memory, self.judge = settings, ledger, memory, judge
        self.past = load_json(settings.data_dir / "past_returns.json")
        self.start_notes = load_json(settings.data_dir / "notes.json")
        self.new = load_json(settings.data_dir / "unseen_returns.json")
        self.cases = {c["case_id"]: c for c in self.past + self.new}
        self.known_places = sorted({p for c in self.cases.values() for p in places(c)})
        self.trace = Trace()
        self.changing = asyncio.Lock()  # one change at a time, so double clicks cannot clash
        if ledger.is_empty():
            ledger.seed(self.past, self.start_notes)

    # ---------- reading ----------
    def case(self, case_id: str) -> dict:
        if case_id not in self.cases:
            raise AppError(f"There is no return called {case_id}.", 404)
        return self.cases[case_id]

    def view(self, case_id: str, decisions=None, outcomes=None, reopened=None, without=None) -> dict:
        case = self.case(case_id)
        decisions = self.ledger.decisions(case_id) if decisions is None else decisions
        outcome = (self.ledger.outcomes() if outcomes is None else outcomes).get(case_id)
        note_id = (self.ledger.reopened() if reopened is None else reopened).get(case_id)
        standing = [d for d in decisions if d["review"] != "rejected"]
        current = standing[-1] if standing else None
        if note_id:
            state = "reopened"
        elif not current:
            state = "new"
        elif current["review"] == "waiting":
            state = "review"
        else:
            state = "closed" if outcome else "open"
        return {**{k: case[k] for k in ("case_id", "order_id", "customer", "area", "product",
                                        "standard_weight_g", "customer_reason", "journey")},
                # A reopened approval is being looked at again, so its old final answer is not shown.
                "state": state, "current": current, "history": decisions, "outcome": outcome if state == "closed" else None,
                "reopened_by": note_id,
                "without_memory": (self.ledger.without_memory() if without is None else without).get(case_id)}

    def state(self) -> dict:
        grouped: dict[str, list] = {}
        for d in self.ledger.decisions():
            grouped.setdefault(d["case_id"], []).append(d)
        outcomes, reopened, without = self.ledger.outcomes(), self.ledger.reopened(), self.ledger.without_memory()
        return {
            "mode": self.settings.mode, "missing_keys": self.settings.missing_keys, "model": self.judge.model,
            "cases": [self.view(c, grouped.get(c, []), outcomes, reopened, without) for c in self.cases],
            "notes": self.ledger.notes(),
            "demo_note": load_json(self.settings.data_dir / "live_demo_note.json"),
            "places": self.known_places,
        }

    def now(self) -> str:
        """The current time, but never earlier than the newest note, so the order of events makes sense."""
        now = datetime.now(IST)
        for note in self.ledger.notes():
            now = max(now, datetime.fromisoformat(note["at"]) + timedelta(minutes=2))
        return now.isoformat(timespec="seconds")

    async def remember(self, *docs) -> None:
        # Marked first, so a reset also cleans up after a save that failed half way.
        self.ledger.mark_added([d.doc_id for d in docs])
        await self.memory.save(list(docs))

    # ---------- judging ----------
    async def check(self, case_id: str, use_memory: bool = True) -> dict:
        """Judge one return. Without memory, the answer is only shown for comparison and changes nothing."""
        case = self.case(case_id)
        if not use_memory:
            if case_id not in self.ledger.without_memory():
                self.ledger.set_without_memory(case_id, await self.judge.judge(case, None))
            return self.view(case_id)
        async with self.changing:
            before = self.view(case_id)
            if before["state"] not in ("new", "reopened"):
                return before  # already judged, for example after a double click
            async with self.trace.step("recall", self.memory.name, case_id) as step:
                memories = await self.memory.about_case(case)
                step["detail"] = f"{len(memories)} memories about {join(places(case))}"
            async with self.trace.step("judge", self.judge.name, case_id) as step:
                verdict = await self.judge.judge(case, memories)
                step["detail"] = f"{verdict.status.title()}, using {len(verdict.proof) or 'no'} remembered {'fact' if len(verdict.proof) == 1 else 'facts'}"
            at, number = self.now(), len(before["history"]) + 1
            async with self.trace.step("save", self.memory.name, case_id) as step:
                await self.remember(decision_document(
                    case, {**verdict.model_dump(), "at": at, "by": "ReturnWitness, waiting for a person to approve"}, number))
                step["detail"] = "New decision saved. The old one is kept." if number > 1 else "Decision saved with its evidence."
            self.ledger.add_decision(case_id, at, verdict, before["reopened_by"])
            return self.view(case_id)

    async def approve(self, case_id: str, approved: bool) -> dict:
        """A person has the last word. Their answer is remembered too.

        An approval is not proof. It closes the return, but a later note can still reopen it.
        """
        async with self.changing:
            view = self.view(case_id)
            if view["state"] != "review":
                raise AppError(f"{case_id} has no decision waiting for approval.", 409)
            current = view["current"]
            earlier = [d for d in view["history"] if d["review"] == "approved"]
            if not approved and not earlier:
                # A rejected first answer must not be learned from. The return goes back to "new".
                await self.memory.delete([f"{case_id}-decision-{current['number']}"])
                self.ledger.review(case_id, current["number"], False)
                return self.view(case_id)
            final = current if approved else earlier[-1]
            outcome = {"at": self.now(), "status": final["status"], "cause": final["cause"],
                       "how_we_know": (f"A person checked and approved the new decision. {current['why']}" if approved else
                                       f"A person checked the new decision and kept the earlier one. {final['why']}"),
                       "proved": False}
            await self.remember(approval_document(self.case(case_id), outcome, current["number"]))
            self.ledger.review(case_id, current["number"], approved)
            self.ledger.set_outcome(case_id, outcome)
            return self.view(case_id)

    # ---------- a new note arrives ----------
    async def add_note(self, note_in: NoteIn) -> dict:
        async with self.changing:
            at = self.read_time(note_in.at)
            numbers = [int(n["note_id"][2:]) for n in self.ledger.notes() if n["note_id"].startswith("L-")]
            note = {"note_id": f"L-{max(numbers, default=0) + 1:02d}", "at": at,
                    "author": note_in.author.strip() or "Staff", "text": note_in.text.strip()}
            async with self.trace.step("read", self.judge.name) as step:
                finding = await self.judge.read_note(note["text"], at, self.known_places)
                step["detail"] = self.describe(finding)
            async with self.trace.step("save", self.memory.name) as step:
                document = note_document(note)
                await self.remember(document)
                step["detail"] = f"Filed under {join([t.replace('-', ' ').capitalize() for t in document.tags]) if document.tags else 'general notes'}"
            async with self.trace.step("find", "Decision record and memory") as step:
                reopened = await self.find_affected(finding)
                step["detail"] = f"{len(reopened)} of {self.count_open()} open decisions relied on it"
            self.ledger.add_note(note, finding.model_dump(), reopened)
            return {"note": note, "finding": finding.model_dump(), "reopened": reopened}

    @staticmethod
    def describe(finding: NoteFinding) -> str:
        if not finding.affects_past_decisions or not finding.place:
            return "It does not change past decisions"
        start, end = (day(d).rsplit(" ", 1)[0] if d else None for d in (finding.from_date, finding.to_date))
        dates = f"{start} to {end}" if start and end else f"from {start}" if start else f"until {end}" if end else "no dates given"
        return f"{finding.place}, {dates}"

    def settled(self) -> set[str]:
        """Returns whose cause was proved. A person's approval alone does not settle a return."""
        return {case_id for case_id, outcome in self.ledger.outcomes().items() if outcome.get("proved", True)}

    def count_open(self) -> int:
        return len({d["case_id"] for d in self.ledger.decisions() if d["review"] != "rejected"} - self.settled())

    @staticmethod
    def read_time(value: str | None) -> str:
        if not value:
            return datetime.now(IST).isoformat(timespec="seconds")
        try:
            parsed = datetime.fromisoformat(value)
        except ValueError as error:
            raise AppError("The note's date is not valid.", 422) from error
        return (parsed if parsed.tzinfo else parsed.replace(tzinfo=IST)).isoformat(timespec="seconds")

    async def find_affected(self, finding: NoteFinding) -> list[str]:
        """Every unsettled decision that leaned on what the note says was wrong.

        The ledger finds each decision that used the bad evidence. Hindsight adds decisions it connects
        to the same place. Both must have passed through that place while the problem lasted.
        """
        if not finding.affects_past_decisions or not finding.place:
            return []
        place = finding.place
        weight_key = {"Hub": f"hub_weight:{place}", "Table": f"packed_weight:{place}"}.get(place.split()[0])
        measured = finding.problem == "wrong_measurement" and weight_key is not None
        remembered = await self.memory.decisions_at(place, "a recorded weight" if measured else "what happened")
        settled, affected = self.settled(), []
        for case_id, case in self.cases.items():
            decisions = [d for d in self.ledger.decisions(case_id) if d["review"] != "rejected"]
            at = date_at(case, place)
            if not decisions or case_id in settled or at is None:
                continue
            if not (finding.from_date or at) <= at <= (finding.to_date or at):
                continue
            used_it = weight_key in decisions[-1]["evidence_used"] if measured else decisions[-1]["status"] != "genuine"
            if used_it or (case_id in remembered and decisions[-1]["status"] != "genuine"):
                affected.append(case_id)
        return affected

    # ---------- beliefs and reset ----------
    async def beliefs(self, place: str) -> list[dict]:
        if place not in self.known_places:
            raise AppError(f"There is no place called {place}.", 404)
        return [m.model_dump() for m in await self.memory.beliefs(place)]

    async def reset(self) -> dict:
        """Back to the start of the demo: forget everything added since loading, then restore the cases."""
        async with self.changing:
            await self.memory.delete(self.ledger.added_documents())
            self.ledger.seed(self.past, self.start_notes)
        return self.state()
