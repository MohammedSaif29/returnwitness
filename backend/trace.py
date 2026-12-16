"""Keeps a short list of what the agent is doing right now, so the screen can show it live.

Every entry is a real step with its real time. Nothing here is played back or invented.
"""
import time
from collections import deque
from contextlib import asynccontextmanager


class Trace:
    def __init__(self, size: int = 300):
        self.steps: deque[dict] = deque(maxlen=size)
        self.next_id = 1

    @asynccontextmanager
    async def step(self, name: str, who: str, case_id: str | None = None):
        entry = {"id": self.next_id, "name": name, "who": who, "case_id": case_id,
                 "state": "running", "detail": "", "ms": 0}
        self.next_id += 1
        self.steps.append(entry)
        started = time.perf_counter()
        try:
            yield entry
            entry["state"] = "done"
        except BaseException:
            entry["state"] = "failed"
            raise
        finally:
            entry["ms"] = round((time.perf_counter() - started) * 1000)

    def since(self, first_id: int) -> dict:
        return {"next": self.next_id, "steps": [s for s in self.steps if s["id"] >= first_id]}
