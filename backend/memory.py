"""All Hindsight calls live in this file.

retain  : save a decision, a final result or a staff note
recall  : find what we know about the places a parcel passed through
delete  : only used to reset the demo
"""
import asyncio

from hindsight_client import Hindsight

from .cases import date_at, day, places, tag
from .config import Settings
from .schemas import AppError, Document, Memory

RETAIN_MISSION = (
    "Remember how product returns were judged and what later proved true. Keep case numbers, dates, places "
    "(hubs, packing tables, vans), weights, seals and serial numbers exactly. For staff notes, keep which "
    "equipment or person is affected and the start and end dates."
)
OBSERVATIONS_MISSION = (
    "Build beliefs about each hub, packing table and van: how reliable its measurements and people are, "
    "during which dates, and which kinds of returns turned out genuine or suspicious. "
    "Update a belief when later evidence contradicts it, and keep the dates."
)


SEARCH_SECONDS = 15  # a search normally takes about two seconds


def explain(error: Exception) -> AppError:
    code = getattr(error, "status", None)
    if code in (401, 403):
        return AppError("Hindsight refused the key. Check HINDSIGHT_API_KEY in .env, then restart the app.")
    if code == 404:
        return AppError("Hindsight has no saved memory yet. Run: python -m backend.load_memory")
    if code in (402, 429):
        return AppError("Hindsight's usage limit was reached. Check billing in Hindsight Cloud, then try again.")
    if isinstance(error, (asyncio.TimeoutError, TimeoutError)):
        return AppError("Hindsight took too long to answer. Try again.")
    return AppError("Could not reach Hindsight. Check the internet connection, then try again.")


class HindsightMemory:
    name = "Hindsight"

    def __init__(self, settings: Settings, client: Hindsight | None = None):
        self.bank = settings.bank
        self._settings = settings
        self._client = client

    @property
    def client(self) -> Hindsight:
        if self._client is None:
            self._client = Hindsight(base_url=self._settings.hindsight_url,
                                     api_key=self._settings.hindsight_key, timeout=90.0)
        return self._client

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()

    async def create_bank(self) -> None:
        try:
            await self.client.acreate_bank(
                bank_id=self.bank, retain_mission=RETAIN_MISSION,
                enable_observations=True, observations_mission=OBSERVATIONS_MISSION)
        except Exception as error:
            raise explain(error) from error

    async def save(self, docs: list[Document]) -> None:
        """Waits until the facts are stored, so the next recall can already find them."""
        items = [{
            "content": d.text,
            "timestamp": d.at,
            "context": d.context,
            "document_id": d.doc_id,
            "tags": d.tags,
            # One belief per hub, table or van. Notes that name no place share one general pool.
            "observation_scopes": "per_tag" if d.tags else "shared",
        } for d in docs]
        try:
            await self.client.aretain_batch(bank_id=self.bank, items=items)
        except Exception as error:
            raise explain(error) from error

    async def _recall(self, query: str, **options) -> list[Memory]:
        for last_try in (False, True):  # a search changes nothing, so it is safe to ask again
            try:
                response = await asyncio.wait_for(self.client.arecall(
                    bank_id=self.bank, query=query, budget="mid", include_source_facts=True, **options), SEARCH_SECONDS)
                break
            except Exception as error:
                if last_try or getattr(error, "status", None) in (401, 402, 403, 404):
                    raise explain(error) from error
        facts = response.source_facts or {}
        return [Memory(text=r.text, date=(r.occurred_start or r.mentioned_at), doc_id=r.document_id,
                       kind="belief" if r.type == "observation" else "fact", supported_by=r.proof_count,
                       sources=sorted({facts[i].document_id for i in r.source_fact_ids or []
                                       if i in facts and facts[i].document_id}))
                for r in response.results]

    async def about_case(self, case: dict) -> list[Memory]:
        """Two short questions per place the parcel passed through, plus one about the item itself.

        Short questions matter. With both in one long question, a staff note about a place came 26th.
        """
        searches = []
        for place in places(case):
            here = {"tags": [tag(place)], "tags_match": "any_strict"}
            searches.append(self._recall(
                f"Was anything at {place} faulty, repaired, replaced or changed?", max_tokens=500, **here))
            searches.append(self._recall(
                f"What was finally proved about returns that went through {place}?", max_tokens=400, **here))
        serial = case["journey"]["warehouse"]["serial_received"]
        item = self._recall(
            f"{case['product']} returned. Serial number received: {serial or 'not checked'}. "
            f"{case['journey']['warehouse']['inspection_note']}", max_tokens=450)
        *by_place, about_item = await asyncio.gather(*searches, item)
        # A first decision about another return may be wrong, so a place is judged by notes and final results only.
        proved = [[m for m in group if not only_decisions(m)] for group in by_place]
        # What staff wrote about a place comes first. It is the most direct evidence, and there is little of it.
        notes = [[m for m in group if from_note(m)] for group in proved[::2]]
        first = merge(notes, case["case_id"], limit=8)
        rest = merge([*proved[::2], about_item, *proved[1::2]], case["case_id"])
        return merge([first + rest], case["case_id"])

    async def decisions_at(self, place: str, about: str) -> set[str]:
        """Case numbers that memory connects to a place."""
        found = await self._recall(f"Return decisions that relied on {about} at {place}",
                                   tags=[tag(place)], tags_match="any_strict", max_tokens=1500)
        return {m.doc_id.split("-decision-")[0] for m in found if m.doc_id and "-decision-" in m.doc_id}

    async def beliefs(self, place: str) -> list[Memory]:
        found = await self._recall(f"Was anything at {place} faulty, repaired, replaced or changed?",
                                   types=["observation"], tags=[tag(place)], tags_match="any_strict",
                                   max_tokens=700)
        return found[:6]

    async def delete(self, doc_ids: list[str]) -> None:
        for doc_id in doc_ids:
            try:
                await self.client.documents.delete_document(self.bank, doc_id)
            except Exception as error:
                if getattr(error, "status", None) != 404:  # already gone is fine
                    raise explain(error) from error


def came_from(memory: Memory) -> list[str]:
    return [memory.doc_id] if memory.doc_id else memory.sources


def from_note(memory: Memory) -> bool:
    return any(d.startswith(("N-", "L-")) for d in came_from(memory))


def only_decisions(memory: Memory) -> bool:
    """True if all that backs this memory is a first decision, which nobody has proved yet."""
    docs = came_from(memory)
    return bool(docs) and all("-decision-" in d for d in docs)


def merge(groups: list[list[Memory]], case_id: str, limit: int = 16) -> list[Memory]:
    """Join search results, best of each search first. Drops repeats and anything built on the case's own decision."""
    merged, seen = [], set()
    for rank in range(max((len(g) for g in groups), default=0)):
        for group in groups:
            if rank >= len(group):
                continue
            memory = group[rank]
            own = case_id in memory.text or any(d.startswith(f"{case_id}-") for d in came_from(memory))
            start = memory.text[:70].lower()  # a belief often starts with the same words as the fact behind it
            if own or start in seen:
                continue
            seen.add(start)
            merged.append(memory)
    return merged[:limit]
