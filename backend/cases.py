"""Plain-code facts about a return. No model is involved here.

Serial numbers, seals and weights are compared in code, so the model never has to do it.
Customer names are left out of everything that goes to Hindsight or Groq.
"""
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .schemas import Document

PLACE = re.compile(r"\b(Hub|Table|Van)(?:\s+(\d+)|s\s+(\d+(?:(?:\s*,\s*|\s+and\s+)\d+)*))\b", re.IGNORECASE)


IST = timezone(timedelta(hours=5, minutes=30))


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def day(iso: str | None) -> str:
    if not iso:
        return "not recorded"
    d = datetime.fromisoformat(iso)
    return f"{d.day} {d:%b %Y}"


def in_india(iso: str | None) -> str | None:
    """Memory answers in UTC, where midnight in India is still the day before."""
    return datetime.fromisoformat(iso).astimezone(IST).isoformat() if iso else None


def places(case: dict) -> list[str]:
    j = case["journey"]
    return [j["packed"]["table"], j["picked_up"]["van"], j["hub"]["name"]]


def tag(place: str) -> str:
    return place.lower().replace(" ", "-")


def places_in_text(text: str) -> list[str]:
    """Finds "Hub 7", and both places in "Tables 1 and 3"."""
    found = [f"{kind.title()} {number}" for kind, one, many in PLACE.findall(text)
             for number in re.findall(r"\d+", one or many)]
    return list(dict.fromkeys(found))


def join(words: list[str]) -> str:
    return " and ".join([", ".join(words[:-1]), words[-1]] if len(words) > 1 else words)


def evidence_keys(case: dict) -> list[str]:
    j = case["journey"]
    return [f"packed_weight:{j['packed']['table']}", f"hub_weight:{j['hub']['name']}",
            "seal", "serial", "inspection"]


def date_at(case: dict, place: str) -> str | None:
    """The day this parcel was at a place, as YYYY-MM-DD."""
    j = case["journey"]
    for step, key in (("packed", "table"), ("picked_up", "van"), ("hub", "name")):
        if j[step][key] == place:
            return j[step]["at"][:10]
    return None


def compare(a, b, same: str, different: str, unknown: str) -> str:
    if a is None or b is None:
        return unknown
    return same if a == b else different


def against_full_box(case: dict) -> str:
    """Compared here in code, because the model is bad at noticing it. A few grams are normal."""
    change = case["journey"]["packed"]["weight_g"] - case["standard_weight_g"]
    if abs(change) <= 10:
        return "which is the weight of a complete box, so nothing was left out when we packed it"
    return f"{abs(change)} g {'lighter' if change < 0 else 'heavier'} than a complete box, so it was already wrong when it left us"


def facts(case: dict) -> str:
    """The case written out for the model and for memory. No customer name."""
    j = case["journey"]
    packed, pickup, hub, wh = j["packed"], j["picked_up"], j["hub"], j["warehouse"]
    if hub["weight_g"] is None:
        weight = f"Not weighed at {hub['name']}."
    else:
        change = hub["weight_g"] - packed["weight_g"]
        weight = (f"Weighed {hub['weight_g']} g at {hub['name']} on {day(hub['at'])}, "
                  + ("same as packed." if change == 0
                     else f"{abs(change)} g {'lighter' if change < 0 else 'heavier'} than packed."))
    seal = compare(pickup["seal_no"], hub["seal_no"],
                   "Seal number was the same at pickup and at the hub, so nobody opened it after the customer handed it over.",
                   "Seal number was DIFFERENT at pickup and at the hub, so it was opened after the customer handed it over.",
                   "Seal number was not written down at pickup.")
    serial = compare(wh["serial_shipped"], wh["serial_received"],
                     "Serial number received is the one we shipped.",
                     f"Serial number received ({wh['serial_received']}) is DIFFERENT from the one we shipped.",
                     "Serial number not checked yet.")
    return "\n".join([
        f"Product: {case['product']}. A complete box normally weighs {case['standard_weight_g']} g.",
        f"Customer's reason: {case['customer_reason']}",
        f"Packed on {day(packed['at'])} at {packed['table']}, {packed['weight_g']} g, {against_full_box(case)}.",
        f"Picked up on {day(pickup['at'])} by {pickup['van']}. Driver's note: {pickup['note']}",
        weight, seal, serial,
        f"Warehouse check on {day(wh['at'])}: {wh['inspection_note']}" if wh["at"]
        else f"Warehouse check: {wh['inspection_note']}",
    ])


def decision_document(case: dict, decision: dict, number: int) -> Document:
    return Document(
        doc_id=f"{case['case_id']}-decision-{number}",
        at=decision["at"],
        context="A return and the first decision made about it. The decision may later turn out to be wrong.",
        text=(f"Return {case['case_id']}.\n{facts(case)}\n"
              f"Decision on {day(decision['at'])} by {decision['by']}: {decision['status']}, "
              f"cause: {decision['cause']}. Reason: {decision['why']} "
              f"Evidence used: {', '.join(decision['evidence_used'])}."),
        tags=[tag(p) for p in places(case)],
    )


def outcome_document(case: dict, outcome: dict) -> Document:
    return Document(
        doc_id=f"{case['case_id']}-outcome",
        at=outcome["at"],
        context="What was finally proved about a return. This is more reliable than the first decision.",
        text=(f"Final result for return {case['case_id']} ({case['product']}, {', '.join(places(case))}; "
              f"packed {day(case['journey']['packed']['at'])}, at the hub {day(case['journey']['hub']['at'])}) "
              f"on {day(outcome['at'])}: {outcome['status']}, cause: {outcome['cause']}. "
              f"How we know: {outcome['how_we_know']}"),
        tags=[tag(p) for p in places(case)],
    )


def approval_document(case: dict, outcome: dict, number: int) -> Document:
    """A person approved a decision. That is not proof, so it is stored like a decision and can still be corrected."""
    return Document(
        doc_id=f"{case['case_id']}-decision-{number}-approved",
        at=outcome["at"],
        context="A person approved a decision about a return. It is not proved yet, so a later note can still change it.",
        text=(f"Approved decision for return {case['case_id']} ({case['product']}, {', '.join(places(case))}; "
              f"packed {day(case['journey']['packed']['at'])}, at the hub {day(case['journey']['hub']['at'])}) "
              f"on {day(outcome['at'])}: {outcome['status']}, cause: {outcome['cause']}. "
              f"What the person decided: {outcome['how_we_know']}"),
        tags=[tag(p) for p in places(case)],
    )


def note_document(note: dict) -> Document:
    return Document(
        doc_id=note["note_id"],
        at=note["at"],
        context=f"Staff note written by: {note['author']}",
        text=f"Staff note on {day(note['at'])} from {note['author']}: {note['text']}",
        tags=[tag(p) for p in places_in_text(note["text"])],
    )


def starting_documents(past: list[dict], notes: list[dict]) -> list[Document]:
    """Everything memory should hold before the demo, oldest first."""
    docs = [note_document(n) for n in notes]
    for case in past:
        docs.append(decision_document(case, case["decision"], 1))
        if case["outcome"]:
            docs.append(outcome_document(case, case["outcome"]))
    return sorted(docs, key=lambda d: d.at)
