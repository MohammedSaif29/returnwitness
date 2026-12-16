import asyncio
from types import SimpleNamespace

import pytest

from backend.cases import load_json, starting_documents
from backend.config import Settings
from backend.memory import HindsightMemory, merge, only_decisions
from backend.schemas import AppError, Memory

DATA = Settings().data_dir
PAST, NOTES = load_json(DATA / "past_returns.json"), load_json(DATA / "notes.json")
R118 = next(c for c in PAST if c["case_id"] == "R-118")


def run(server, action):
    async def go():
        memory = HindsightMemory(Settings(hindsight_key="test", hindsight_url=server.url))
        try:
            return await action(memory)
        finally:
            await memory.close()
    return asyncio.run(go())


def test_everything_is_saved_without_customer_names(hindsight_server):
    docs = starting_documents(PAST, NOTES)
    run(hindsight_server, lambda m: m.save(docs))
    method, path, body = hindsight_server.seen[-1]
    assert (method, path) == ("POST", "/v1/default/banks/returnwitness/memories")
    assert len(body["items"]) == len(docs) == 87
    assert not any(c["customer"] in str(body) for c in PAST)
    by_id = {i["document_id"]: i for i in body["items"]}
    assert by_id["N-06"]["tags"] == ["table-2"] and by_id["N-06"]["observation_scopes"] == "per_tag"
    assert by_id["N-01"]["tags"] == ["table-1", "table-3"]
    assert by_id["N-05"]["observation_scopes"] == "shared"  # names no place
    assert [i["timestamp"] for i in body["items"]] == sorted(i["timestamp"] for i in body["items"])


def test_a_case_is_searched_by_each_place_it_passed(hindsight_server):
    hindsight_server.results = [
        {"id": "1", "text": "Own old decision", "type": "world", "document_id": "R-118-decision-1"},
        {"id": "2", "text": "Power cut at Hub 7", "type": "world", "document_id": "N-11", "mentioned_at": "2026-12-03T08:20:00+05:30"},
        {"id": "3", "text": "Hub 7 was reliable in November", "type": "observation", "proof_count": 4}]
    found = run(hindsight_server, lambda m: m.about_case(R118))
    searches = [b for _, p, b in hindsight_server.seen if p.endswith("recall")]
    assert sorted(str(s.get("tags")) for s in searches) == ["None"] + [f"['{p}']" for p in ("hub-7", "table-1", "van-6") for _ in "12"]
    assert all(s["tags_match"] == "any_strict" for s in searches if s.get("tags"))
    assert [m.text for m in found] == ["Power cut at Hub 7", "Hub 7 was reliable in November"]  # no repeats, no own decision
    assert found[1].kind == "belief" and found[1].supported_by == 4


@pytest.mark.parametrize("status,words", [(401, "HINDSIGHT_API_KEY"), (404, "load_memory"), (402, "billing"), (500, "Could not reach")])
def test_problems_are_explained(hindsight_server, status, words):
    hindsight_server.status = status
    with pytest.raises(AppError, match=words):
        run(hindsight_server, lambda m: m.about_case(R118))


def test_reset_deletes_only_what_it_is_given(hindsight_server):
    run(hindsight_server, lambda m: m.delete(["L-01", "R-118-decision-2"]))
    assert [(m, p.rsplit("/", 1)[-1]) for m, p, _ in hindsight_server.seen] == [("DELETE", "L-01"), ("DELETE", "R-118-decision-2")]


def test_unproved_and_own_decisions_are_not_used_against_a_place():
    other = Memory(text="The desk blamed the customer", doc_id="R-121-decision-1")
    own = Memory(text="A belief from its own decision", kind="belief", sources=["R-118-decision-1"])
    note = Memory(text="The scale was replaced", doc_id="L-01")
    assert only_decisions(other) and only_decisions(own) and not only_decisions(note)
    assert merge([[own, note], [Memory(text="Return R-118 was light", kind="belief")]], "R-118") == [note]


def test_a_search_that_fails_once_is_asked_again(monkeypatch):
    class Flaky:
        calls = 0

        async def arecall(self, **_):
            self.calls += 1
            if self.calls == 1:
                raise ConnectionError("the internet dropped")
            return SimpleNamespace(results=[], source_facts=None)

    client = Flaky()
    memory = HindsightMemory(Settings(hindsight_key="test"), client)
    assert asyncio.run(memory.beliefs("Hub 7")) == [] and client.calls == 2
