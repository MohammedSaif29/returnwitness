"""Records one real run of the demo, so the website on GitHub can replay it without a server or keys.

Needs the keys in .env. Uses 7 Groq requests. Run from the project folder:

    python tools/record_demo.py [minutes to wait first]

It uses its own decision record and removes what it added to Hindsight at the end. Only the main model is used.
If Groq's limit is reached, it waits and tries the same step again. Only the attempt that worked is saved.
"""
import asyncio
import json
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.config import load_settings  # noqa: E402
from backend.judge import GroqJudge  # noqa: E402
from backend.ledger import Ledger  # noqa: E402
from backend.memory import HindsightMemory  # noqa: E402
from backend.schemas import AppError, NoteIn  # noqa: E402
from backend.service import IST, ReturnWitness  # noqa: E402

OUT = ROOT / "web" / "src" / "recorded" / "run.json"
RETRY = 300  # seconds


async def keep_trying(service: ReturnWitness, job) -> tuple[dict, list[dict], int]:
    """Runs one step until it works. Returns its answer, the steps it reported, and how long it took."""
    while True:
        first, started = service.trace.next_id, time.perf_counter()
        try:
            answer = await job()
            return answer, service.trace.since(first)["steps"], round((time.perf_counter() - started) * 1000)
        except AppError as error:
            print(f"  {error.message} Trying again in {RETRY // 60} minutes.", flush=True)
            await asyncio.sleep(RETRY)


async def main() -> None:
    settings = load_settings()
    if settings.mode != "live":
        sys.exit(f"Add {' and '.join(settings.missing_keys)} to .env first.")
    if len(sys.argv) > 1:
        await asyncio.sleep(float(sys.argv[1]) * 60)
    database = settings.var_dir / "recording.db"
    database.unlink(missing_ok=True)
    judge = GroqJudge(settings, allow_fallback=False, max_wait=0)
    service = ReturnWitness(settings, Ledger(database), HindsightMemory(settings), judge)
    try:
        run = {"recorded_at": datetime.now(IST).isoformat(timespec="seconds"), "start": service.state(),
               "beliefs": {place: await service.beliefs(place) for place in service.known_places},
               "checks": {}, "without_memory": {}}
        demo = run["start"]["demo_note"]
        note = NoteIn(text=demo["text"], author=demo["author"], at=demo["at"])
        result, steps, _ = await keep_trying(service, lambda: service.add_note(note))
        run["note"] = {"result": result, "steps": steps, "state": service.state()}
        print("Note:", steps[0]["detail"], "| reopened", result["reopened"], flush=True)
        for case_id in result["reopened"]:
            view, steps, _ = await keep_trying(service, lambda: service.check(case_id))
            run["checks"][case_id] = {"view": view, "steps": steps}
            print(case_id, "with memory:", view["current"]["status"], "/", view["current"]["cause"], "|", view["current"]["why"], flush=True)
        for case_id in result["reopened"]:
            view, _, ms = await keep_trying(service, lambda: service.check(case_id, use_memory=False))
            run["without_memory"][case_id] = {"verdict": view["without_memory"], "ms": ms}
            print(case_id, "without memory:", view["without_memory"]["status"], "|", view["without_memory"]["why"], flush=True)
        OUT.parent.mkdir(exist_ok=True)
        OUT.write_text(json.dumps(run, ensure_ascii=False, indent=1) + "\n")
        print("Saved", OUT.relative_to(ROOT), flush=True)
    finally:
        await service.reset()
        await service.memory.close()
        await judge.close()
        database.unlink(missing_ok=True)


if __name__ == "__main__":
    asyncio.run(main())
