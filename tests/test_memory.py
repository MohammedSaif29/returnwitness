import asyncio
from types import SimpleNamespace

import pytest

from backend.cases import load_json, starting_documents
from backend.config import Settings
from backend.memory import HindsightMemory, about_same_item, applies, label, merge, only_decisions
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


def test_code_checks_whether_an_old_problem_covered_this_parcel():
    # R-118 was at Hub 7 on 8 December. Hindsight gives dates in UTC, so these are whole days in India.
    def problem(start, end, **source):
        return Memory(text="The scale read low", place="Hub 7", date=start, until=end, **source)
    during = problem("2026-12-03T00:00:00+05:30", "2026-12-16T00:00:00+05:30", doc_id="L-01")
    before = problem("2026-11-12T00:00:00+05:30", "2026-11-19T00:00:00+05:30", doc_id="N-99")
    learned = problem("2026-11-12T00:00:00+05:30", "2026-11-19T00:00:00+05:30", kind="belief", sources=["N-99"])
    assert "staff note" in label(during, R118) and "on 8 Dec 2026, inside those dates" in label(during, R118)
    assert applies(during, R118) and not applies(before, R118) and not applies(learned, R118)
    by_item = Memory(text="Hub 7 scale read low", date="2026-11-12T00:00:00+05:30", until="2026-11-19T00:00:00+05:30", doc_id="N-99")
    assert not applies(by_item, R118)  # found by searching for the item, so the place is only in the words
    one_day = Memory(text="New driver", place="Van 6", date="2026-12-02T10:00:00+05:30", doc_id="N-98")
    assert applies(one_day, R118) and "inside" not in label(one_day, R118)  # one event has no period to compare with


def test_a_problem_on_the_parcels_own_day_comes_before_other_notes(hindsight_server):
    # Ten routine notes once pushed the scale note off the end of the list, so the agent never saw it.
    noise = [{"id": str(i), "text": f"Routine note number {i}", "type": "world", "document_id": f"N-{i}",
              "occurred_start": "2026-12-07T09:00:00+05:30"} for i in range(10)]
    hindsight_server.results = [*noise, {
        "id": "x", "text": "Hub 7 scale read low", "type": "world", "document_id": "L-01",
        "occurred_start": "2026-12-02T18:30:00+00:00", "occurred_end": "2026-12-16T18:29:59+00:00"}]
    found = run(hindsight_server, lambda m: m.about_case({**R118, "journey": {**R118["journey"],
                "packed": {**R118["journey"]["packed"], "at": "2026-12-04T11:00:00+05:30"}}}))
    assert found[0].doc_id == "L-01"


def test_memories_about_other_returns_say_so():
    other = label(Memory(text="The power bank is present", date="2026-12-11T14:07:00+05:30", doc_id="R-121-decision-1"), R118)
    assert "another return, R-121" in other and "not this parcel" in other


def test_dates_from_memory_are_read_in_indian_time(hindsight_server):
    hindsight_server.results = [{"id": "1", "text": "Scale low", "type": "world", "document_id": "L-01",
                                 "occurred_start": "2026-12-02T18:30:00+00:00", "occurred_end": "2026-12-15T18:30:00+00:00"}]
    found = run(hindsight_server, lambda m: m.about_case(R118))[0]
    assert found.date.startswith("2026-12-03") and found.until.startswith("2026-12-16") and found.place


def test_dates_are_read_from_the_words_when_the_date_fields_are_empty(hindsight_server):
    # Seen with the real service: about one save in four came back like this.
    hindsight_server.results = [{"id": "1", "type": "world", "document_id": "L-01", "occurred_start": None, "occurred_end": None,
                                 "mentioned_at": "2026-12-17T03:40:00+00:00",
                                 "text": "The old scale read 200 g low. | When: 2026-12-03 to 2026-12-16 | Where: Hub 7"}]
    found = run(hindsight_server, lambda m: m.about_case(R118))[0]
    assert found.date[:10] == "2026-12-03" and found.until[:10] == "2026-12-16" and "inside those dates" in found.label


def test_another_parcels_check_is_kept_only_for_the_same_serial_number():
    serial = R118["journey"]["warehouse"]["serial_received"]
    same = Memory(text=f"Serial {serial} came back before", doc_id="R-096-decision-1")
    unrelated = Memory(text="The phone is present", doc_id="R-121-decision-1")
    note = Memory(text="Same dead phone from two accounts", doc_id="N-14")
    assert about_same_item([same, unrelated, note], serial) == [same, note]
    assert about_same_item([same, unrelated, note], None) == [note]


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
