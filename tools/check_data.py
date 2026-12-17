"""Checks the sample data for mistakes and leaked answers.

Run from the project folder:  python3 tools/check_data.py
Safe for everyone to run: it never prints the secret answers.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATUSES = {"genuine", "suspicious", "unclear"}
CAUSES = {"none", "customer", "courier", "warehouse", "scale_error", "unknown"}


def load(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def fixed_rule(case):
    """What a simple rule-based tool would say. No memory, no notes."""
    hub, wh = case["journey"]["hub"], case["journey"]["warehouse"]
    if wh["serial_received"] and wh["serial_received"] != wh["serial_shipped"]:
        return "suspicious"
    if hub["weight_g"] is not None and case["standard_weight_g"] - hub["weight_g"] > 75:
        return "suspicious"
    return "genuine"


def main():
    past, notes = load("data/past_returns.json"), load("data/notes.json")
    live, unseen = load("data/live_demo_note.json"), load("data/unseen_returns.json")
    fresh = load("data/fresh_returns.json")
    tests = {"unseen": unseen, "fresh": fresh}
    has_answers = all((ROOT / f"answers_SECRET/{n}_answers.json").exists() for n in tests)
    answers = {n: load(f"answers_SECRET/{n}_answers.json") for n in tests} if has_answers else {}
    everyone = past + unseen + fresh

    assert (len(past), len(notes), len(unseen), len(fresh)) == (40, 15, 10, 10), "wrong number of records"
    for field in ("case_id", "order_id", "customer"):
        values = [c[field] for c in everyone]
        assert len(values) == len(set(values)), f"duplicate {field}"
    shipped = [c["journey"]["warehouse"]["serial_shipped"] for c in everyone]
    assert len(shipped) == len(set(shipped)), "duplicate shipped serial"

    for c in everyone:
        j = c["journey"]
        wh, note = j["warehouse"], j["warehouse"]["inspection_note"].lower()
        if "serial is different" in note or "serial does not match" in note:
            assert wh["serial_received"] != wh["serial_shipped"], f"{c['case_id']}: the note says the serial is different, the record says it is the same"
        times = [j[s]["at"] for s in ("packed", "delivered", "picked_up", "hub", "warehouse") if j[s]["at"]]
        for later in ("decision", "outcome"):
            if c.get(later):
                times.append(c[later]["at"])
                assert c[later]["status"] in STATUSES and c[later]["cause"] in CAUSES, c["case_id"]
        assert times == sorted(times), f"{c['case_id']}: steps are out of order"
        assert times[-1] < "2026-12-18", f"{c['case_id']}: something happens after the demo"

    light = lambda c: c["journey"]["packed"]["weight_g"] - c["journey"]["hub"]["weight_g"]
    hub7 = [c for c in past if c["journey"]["hub"]["name"] == "Hub 7"]
    affected = [c for c in hub7 if c["journey"]["hub"]["at"] >= "2026-12-03"]
    assert [c["case_id"] for c in affected] == ["R-118", "R-121", "R-124"], "demo returns changed"
    assert all(190 <= light(c) <= 210 and c["outcome"] is None for c in affected), "demo weights are wrong"
    assert all(abs(light(c)) <= 10 for c in hub7 if c not in affected), "Hub 7 was already off before 3 December"

    public = json.dumps([past, notes, unseen, fresh], ensure_ascii=False).lower()
    for leak in ("scale_error", "200 g low", "scale replaced", "bad scale", "faulty scale", "trap:"):
        assert leak not in public, f"answer leaked into the data: {leak}"
    assert live["text"].lower() not in public and live["note_id"].lower() not in public, "live note is in the preloaded notes"
    assert all("decision" not in c for c in unseen + fresh), "an unseen return already has a decision"

    if has_answers:
        for name, cases in tests.items():
            assert set(answers[name]) == {c["case_id"] for c in cases}, f"answers do not match the {name} returns"
            assert all(a["status"] in STATUSES and a["cause"] in CAUSES for a in answers[name].values())

    changed = sum(1 for c in past if c["outcome"] and c["outcome"]["status"] != c["decision"]["status"])
    print("All checks passed.")
    print(f"Past returns: {len(past)}, of which {changed} had their first decision overturned, "
          f"{sum(1 for c in past if not c['outcome'])} still open")
    print(f"Returns the live note should reopen: {', '.join(c['case_id'] for c in affected)}")
    if has_answers:
        for name, cases in tests.items():
            right = sum(fixed_rule(c) == answers[name][c["case_id"]]["status"] for c in cases)
            print(f"A simple fixed rule gets {right} of {len(cases)} {name} returns right. Your agent has to beat that.")
    else:
        print("Secret answers are not in this copy, so the fixed-rule score was skipped.")


if __name__ == "__main__":
    main()
