"""The demo, step by step, using the practice stand-ins."""
import asyncio

import pytest
from fastapi.testclient import TestClient

from backend.api import create_app
from backend.schemas import AppError, NoteFinding

DEMO = ["R-118", "R-121", "R-124"]


@pytest.fixture
def web(service):
    with TestClient(create_app(service)) as client:
        yield client


def cases(web):
    return {c["case_id"]: c for c in web.get("/api/state").json()["cases"]}


def add_demo_note(web):
    note = web.get("/api/state").json()["demo_note"]
    return web.post("/api/notes", json={k: note[k] for k in ("text", "author", "at")}).json()


def test_the_demo(web):
    assert all(cases(web)[c]["current"]["status"] == "suspicious" for c in DEMO)
    assert add_demo_note(web)["reopened"] == DEMO
    assert all(cases(web)[c]["state"] == "reopened" for c in DEMO)

    after = [web.post(f"/api/cases/{c}/check", json={"use_memory": True}).json() for c in DEMO]
    assert [c["current"]["status"] for c in after] == ["genuine", "genuine", "suspicious"]
    assert after[0]["current"]["proof"][0]["doc_id"] == "L-01"
    assert all(c["state"] == "review" and len(c["history"]) == 2 for c in after)  # the old decision is kept

    off = web.post("/api/cases/R-118/check", json={"use_memory": False}).json()
    assert off["without_memory"]["status"] == "suspicious" and off["current"]["status"] == "genuine"

    done = web.post("/api/cases/R-118/approve", json={"approved": True}).json()
    assert done["state"] == "closed" and done["outcome"]["status"] == "genuine"
    assert done["history"][0]["at"] < done["history"][1]["at"] <= done["outcome"]["at"]


def test_reset_puts_everything_back(web, service):
    before, memories = cases(web), len(service.ledger.practice_documents())
    add_demo_note(web)
    web.post("/api/cases/R-118/check", json={"use_memory": True})
    web.post("/api/cases/R-118/approve", json={"approved": True})
    assert len(service.ledger.practice_documents()) == memories + 3
    web.post("/api/reset")
    assert cases(web) == before and len(service.ledger.practice_documents()) == memories


def test_keeping_the_old_decision(web):
    add_demo_note(web)
    web.post("/api/cases/R-118/check", json={"use_memory": True})
    kept = web.post("/api/cases/R-118/approve", json={"approved": False}).json()
    assert kept["current"]["status"] == "suspicious" and kept["outcome"]["status"] == "suspicious"


def test_rejecting_a_first_answer_is_not_learned(web, service):
    web.post("/api/cases/U-09/check", json={"use_memory": True})
    assert any(d.doc_id == "U-09-decision-1" for d in service.ledger.practice_documents())
    assert web.post("/api/cases/U-09/approve", json={"approved": False}).json()["state"] == "new"
    assert not any(d.doc_id == "U-09-decision-1" for d in service.ledger.practice_documents())
    assert web.post("/api/cases/U-09/check", json={"use_memory": True}).json()["state"] == "review"  # can be asked again


def test_double_click_judges_once(web):
    for _ in range(2):
        view = web.post("/api/cases/U-09/check", json={"use_memory": True}).json()
    assert len(view["history"]) == 1


def test_ordinary_note_reopens_nothing(web):
    assert web.post("/api/notes", json={"text": "New chairs arrive at Hub 7 tomorrow."}).json()["reopened"] == []


def test_a_new_return_is_reopened_too(web):
    """A return the agent judged itself is also corrected when its evidence turns out wrong."""
    assert web.post("/api/cases/U-01/check", json={"use_memory": True}).json()["current"]["status"] == "suspicious"
    assert "U-01" in add_demo_note(web)["reopened"]
    assert web.post("/api/cases/U-01/check", json={"use_memory": True}).json()["current"]["status"] == "genuine"


def test_an_approved_return_can_still_be_corrected(web, service):
    """A person's approval is not proof. A later note can still reopen the return."""
    web.post("/api/cases/U-01/check", json={"use_memory": True})
    approved = web.post("/api/cases/U-01/approve", json={"approved": True}).json()
    assert approved["state"] == "closed" and approved["current"]["status"] == "suspicious"
    saved = [d for d in service.ledger.practice_documents() if d.doc_id.startswith("U-01-")]
    assert [d.doc_id for d in saved] == ["U-01-decision-1", "U-01-decision-1-approved"]
    assert "not proved yet" in saved[1].context

    assert "U-01" in add_demo_note(web)["reopened"]
    reopened = cases(web)["U-01"]
    assert reopened["state"] == "reopened" and reopened["outcome"] is None  # the old answer is not shown as final
    assert web.post("/api/cases/U-01/check", json={"use_memory": True}).json()["current"]["status"] == "genuine"


def test_settled_returns_and_other_dates_stay_closed(service):
    finding = NoteFinding(affects_past_decisions=True, place="Hub 7", problem="wrong_measurement")
    found = asyncio.run(service.find_affected(finding))
    assert found == DEMO  # R-111 also used the Hub 7 weight, but its cause was already proved
    finding.from_date, finding.to_date = "2026-12-10", "2026-12-10"
    assert asyncio.run(service.find_affected(finding)) == ["R-121"]


def test_if_memory_fails_nothing_changes(web, service):
    before = web.get("/api/state").json()

    async def broken(_):
        raise AppError("Could not reach Hindsight.")
    service.memory.save = broken
    note = web.get("/api/state").json()["demo_note"]
    reply = web.post("/api/notes", json={k: note[k] for k in ("text", "author", "at")})
    assert reply.status_code == 502 and reply.json()["message"] == "Could not reach Hindsight."
    assert web.get("/api/state").json() == before


def test_bad_requests_are_refused(web):
    assert web.post("/api/notes", json={"text": ""}).status_code == 422
    assert web.post("/api/notes", json={"text": "Hub 7 note", "at": "yesterday"}).status_code == 422
    assert web.post("/api/cases/R-999/check", json={}).status_code == 404
    assert web.post("/api/cases/R-118/approve", json={"approved": True}).status_code == 409


def test_keys_never_reach_the_screen(service):
    from backend.config import Settings
    settings = Settings(hindsight_key="hs-secret", groq_key="gq-secret")
    assert "secret" not in repr(settings)
    service.settings = settings
    assert "secret" not in str(service.state())


def test_every_step_is_reported_as_it_happens(web):
    start = web.get("/api/trace").json()["next"]
    add_demo_note(web)
    web.post("/api/cases/R-118/check", json={"use_memory": True})
    steps = web.get("/api/trace", params={"since": start}).json()["steps"]
    assert [(s["name"], s["case_id"]) for s in steps] == [
        ("read", None), ("save", None), ("find", None), ("recall", "R-118"), ("judge", "R-118"), ("save", "R-118")]
    assert all(s["state"] == "done" and s["detail"] for s in steps)
    assert steps[0]["detail"] == "Hub 7, 3 Dec to 16 Dec"
    assert steps[2]["detail"] == "3 of 8 open decisions relied on it"


def test_a_failed_step_is_shown_as_failed(web, service):
    async def broken(_):
        raise AppError("Could not reach Hindsight.")
    service.memory.about_case = broken
    web.post("/api/cases/U-09/check", json={"use_memory": True})
    assert [(s["name"], s["state"]) for s in web.get("/api/trace").json()["steps"]] == [("recall", "failed")]
