"""Practice mode: a stand-in used only when the API keys are missing.

It lets the team build and click through the screen without keys. It is NOT the product:
no Hindsight, no Groq, just word matching and a few fixed rules. The screen says so in a banner,
and the scoring script refuses to run in this mode. Never show it to judges as the real thing.
"""
import re
from datetime import datetime, timedelta

from .cases import date_at, day, evidence_keys, places, places_in_text, starting_documents, tag
from .ledger import Ledger
from .schemas import Document, Memory, NoteFinding, Verdict

MONTHS = {m: i for i, m in enumerate(
    "january february march april may june july august september october november december".split(), 1)}


class PracticeMemory:
    name = "Practice memory"

    def __init__(self, ledger: Ledger, past: list[dict], notes: list[dict]):
        self.ledger = ledger
        if not ledger.practice_documents():
            ledger.practice_save(starting_documents(past, notes))

    async def close(self) -> None: ...

    async def save(self, docs: list[Document]) -> None:
        self.ledger.practice_save(docs)

    async def delete(self, doc_ids: list[str]) -> None:
        self.ledger.practice_delete(doc_ids)

    async def about_case(self, case: dict) -> list[Memory]:
        here = {tag(p) for p in places(case)}
        docs = [d for d in self.ledger.practice_documents()
                if here & set(d.tags) and not d.doc_id.startswith(f"{case['case_id']}-")]
        docs.sort(key=lambda d: ("-decision-" in d.doc_id, d.at))
        return [Memory(text=d.text, date=d.at, doc_id=d.doc_id) for d in docs[:24]]

    async def decisions_at(self, place: str, about: str) -> set[str]:
        return {d.doc_id.split("-decision-")[0] for d in self.ledger.practice_documents()
                if "-decision-" in d.doc_id and tag(place) in d.tags}

    async def beliefs(self, place: str) -> list[Memory]:
        return []  # Learned beliefs are made by Hindsight. Practice mode has none.


class PracticeJudge:
    name = "Practice rules"
    model = "practice rules"

    async def close(self) -> None: ...

    async def judge(self, case: dict, memories: list[Memory] | None) -> Verdict:
        j = case["journey"]
        packed, pickup, hub, wh = j["packed"], j["picked_up"], j["hub"], j["warehouse"]
        table_key, hub_key, *_ = evidence_keys(case)

        def verdict(status, cause, why, used, proof=()):
            return Verdict(status=status, cause=cause, why=why, evidence_used=used, proof=list(proof), model=self.model)

        if wh["serial_received"] and wh["serial_received"] != wh["serial_shipped"]:
            return verdict("suspicious", "customer", "The serial number is not the one we shipped.", ["serial"])
        if hub["weight_g"] is None or pickup["seal_no"] is None:
            return verdict("unclear", "unknown", "The hub weight or pickup seal was never recorded.", ["seal"])
        if pickup["seal_no"] != hub["seal_no"]:
            return verdict("genuine", "courier", "The seal was changed between pickup and the hub.", ["seal"])
        if case["standard_weight_g"] - packed["weight_g"] > 40:
            return verdict("genuine", "warehouse", "The box was already light when we packed it.", [table_key])
        if packed["weight_g"] - hub["weight_g"] > 40:
            for m in memories or []:
                found = read_dates(m.text, m.date or "")
                at = date_at(case, hub["name"])
                if found and hub["name"] in places_in_text(m.text) and found[0] <= at <= (found[1] or at):
                    return verdict("genuine", "scale_error",
                                   f"The {hub['name']} scale was reading wrong that day, and the serial number matches.",
                                   ["serial", table_key], [m])
            return verdict("suspicious", "customer", "The parcel was lighter at the hub than when it was packed.", [hub_key])
        return verdict("genuine", "none", "Serial number, seal and weight all match.", ["serial", "seal", hub_key])

    async def read_note(self, text: str, at: str, known_places: list[str]) -> NoteFinding:
        found = read_dates(text, at)
        place = next((p for p in places_in_text(text) if p in known_places), None)
        if not found or not place:
            return NoteFinding(affects_past_decisions=False, summary="This note does not change past decisions.")
        return NoteFinding(affects_past_decisions=True, place=place, problem="wrong_measurement",
                           from_date=found[0], to_date=found[1],
                           summary=f"The {place} scale gave wrong weights from {day(found[0])}.")


def read_dates(text: str, at: str) -> tuple[str, str | None] | None:
    """Understands only "scale ... since 3 December". The real app uses Groq for this."""
    match = re.search(r"since (\d{1,2}) ([A-Za-z]+)", text)
    if "scale" not in text.lower() or not match or match[2].lower() not in MONTHS or not at:
        return None
    written = datetime.fromisoformat(at)
    start = f"{written.year}-{MONTHS[match[2].lower()]:02d}-{int(match[1]):02d}"
    end = (written - timedelta(days=1)).strftime("%Y-%m-%d") if "yesterday" in text.lower() else at[:10]
    return start, end
