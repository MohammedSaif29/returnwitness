"""The web API. Start it with:  python -m backend.api"""
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .cases import load_json
from .config import ROOT, Settings, load_settings
from .judge import GroqJudge
from .ledger import Ledger
from .memory import HindsightMemory
from .practice import PracticeJudge, PracticeMemory
from .schemas import AppError, NoteIn
from .service import ReturnWitness


def build_service(settings: Settings) -> ReturnWitness:
    # Separate files, so practice answers can never mix with real ones.
    ledger = Ledger(settings.var_dir / f"{settings.mode}.db")
    if settings.mode == "live":
        return ReturnWitness(settings, ledger, HindsightMemory(settings), GroqJudge(settings))
    past = load_json(settings.data_dir / "past_returns.json")
    notes = load_json(settings.data_dir / "notes.json")
    return ReturnWitness(settings, ledger, PracticeMemory(ledger, past, notes), PracticeJudge())


class CheckIn(BaseModel):
    use_memory: bool = True


class ApproveIn(BaseModel):
    approved: bool


def create_app(service: ReturnWitness | None = None) -> FastAPI:
    service = service or build_service(load_settings())

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        yield
        await service.memory.close()
        await service.judge.close()

    app = FastAPI(title="ReturnWitness", lifespan=lifespan)
    app.add_middleware(GZipMiddleware, minimum_size=1000)  # much smaller replies over a shared link

    @app.exception_handler(AppError)
    async def explain(_: Request, error: AppError):
        return JSONResponse({"message": error.message}, status_code=error.status_code)

    @app.get("/api/state")
    async def state():
        return service.state()

    @app.get("/api/trace")
    async def trace(since: int = 1):
        return service.trace.since(since)

    @app.post("/api/cases/{case_id}/check")
    async def check(case_id: str, body: CheckIn):
        return await service.check(case_id, body.use_memory)

    @app.post("/api/cases/{case_id}/approve")
    async def approve(case_id: str, body: ApproveIn):
        return await service.approve(case_id, body.approved)

    @app.post("/api/notes")
    async def add_note(body: NoteIn):
        return await service.add_note(body)

    @app.get("/api/beliefs/{place}")
    async def beliefs(place: str):
        return await service.beliefs(place)

    @app.post("/api/reset")
    async def reset():
        return await service.reset()

    screen = ROOT / "web" / "dist"
    if screen.exists():
        app.mount("/", StaticFiles(directory=screen, html=True))
    return app


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(create_app(), host="127.0.0.1", port=8000)
