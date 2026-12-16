"""Loads the 40 past returns and 15 notes into Hindsight. Run once, before the demo:

    python -m backend.load_memory
"""
import asyncio
import sys
import time

from .cases import load_json, starting_documents
from .config import load_settings
from .memory import HindsightMemory
from .schemas import AppError

BATCH = 8


async def main() -> int:
    settings = load_settings()
    if not settings.hindsight_key:
        print("HINDSIGHT_API_KEY is missing. Add it to .env first.")
        return 1
    docs = starting_documents(load_json(settings.data_dir / "past_returns.json"),
                              load_json(settings.data_dir / "notes.json"))
    memory, started = HindsightMemory(settings), time.time()
    try:
        await memory.create_bank()
        for i in range(0, len(docs), BATCH):  # oldest first, so beliefs build up in the right order
            await memory.save(docs[i:i + BATCH])
            print(f"Saved {min(i + BATCH, len(docs))} of {len(docs)} memories", flush=True)
        print("Hindsight is now forming beliefs in the background. Waiting for it to finish...")
        for _ in range(60):
            waiting = 0
            for status in ("pending", "processing"):
                waiting += (await memory.client.operations.list_operations(settings.bank, status=status)).total
            if not waiting:
                break
            await asyncio.sleep(10)
        else:
            print("Still working after 10 minutes. The app works now, but some beliefs may appear later.")
        for place in ("Hub 7", "Table 2", "Van 12"):
            found = await memory.beliefs(place)
            print(f"\nWhat it believes about {place}:")
            print("\n".join(f"  - {m.text}" for m in found[:3]) or "  nothing yet")
        print(f"\nDone in {time.time() - started:.0f} seconds.")
        return 0
    except AppError as error:
        print(error.message)
        return 1
    finally:
        await memory.close()


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
