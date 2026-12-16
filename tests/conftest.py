import threading
import time
from types import SimpleNamespace

import pytest
import uvicorn
from fastapi import FastAPI, Request

from backend.cases import load_json
from backend.config import Settings
from backend.ledger import Ledger
from backend.practice import PracticeJudge, PracticeMemory
from backend.service import ReturnWitness


@pytest.fixture
def service(tmp_path):
    settings = Settings(var_dir=tmp_path)
    ledger = Ledger(tmp_path / "test.db")
    past, notes = (load_json(settings.data_dir / f) for f in ("past_returns.json", "notes.json"))
    return ReturnWitness(settings, ledger, PracticeMemory(ledger, past, notes), PracticeJudge())


@pytest.fixture
def hindsight_server():
    """A small local server that stands in for Hindsight Cloud, so the real client sends real requests."""
    app, seen = FastAPI(), []
    box = SimpleNamespace(seen=seen, status=200, results=[], url="")

    @app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
    async def anything(path: str, request: Request):
        from fastapi.responses import JSONResponse
        body = await request.json() if await request.body() else None
        seen.append((request.method, "/" + path, body))
        if box.status != 200:
            return JSONResponse({"detail": "no"}, status_code=box.status)
        if path.endswith("recall"):
            return {"results": box.results}
        if path.endswith("operations"):
            return {"bank_id": "returnwitness", "total": 0, "limit": 20, "offset": 0, "operations": []}
        if request.method == "PUT":
            return {"bank_id": "returnwitness", "name": "returnwitness", "mission": "",
                    "disposition": {"skepticism": 3, "literalism": 3, "empathy": 3}}
        if request.method == "DELETE":
            return {"success": True, "message": "ok", "document_id": "x", "memory_units_deleted": 1}
        if path.endswith("memories"):
            return {"success": True, "bank_id": "returnwitness", "items_count": len(body["items"]), "async": False}
        return {}

    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=0, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.01)
    box.url = f"http://127.0.0.1:{server.servers[0].sockets[0].getsockname()[1]}"
    yield box
    server.should_exit = True
    thread.join()
