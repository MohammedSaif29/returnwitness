"""The shapes that move between the parts."""
from typing import Literal

from pydantic import BaseModel, Field

Status = Literal["genuine", "suspicious", "unclear"]
Cause = Literal["none", "customer", "courier", "warehouse", "scale_error", "unknown"]


class AppError(Exception):
    """A problem we can explain to the person using the screen."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class Document(BaseModel):
    """One thing to remember."""
    doc_id: str
    at: str
    context: str
    text: str
    tags: list[str] = []


class Memory(BaseModel):
    """One thing that came back from memory."""
    text: str
    date: str | None = None
    until: str | None = None      # last day, when it describes a period
    place: str | None = None      # the hub, table or van we were asking about
    label: str = ""               # what our own code can say about it, for the model
    doc_id: str | None = None
    kind: str = "fact"            # "fact" or "belief"
    supported_by: int | None = None  # for beliefs: how many facts back it up
    sources: list[str] = []          # for beliefs: the saved documents it was built from


class ModelVerdict(BaseModel):
    """What the language model returns. proof_ids point at memories we gave it."""
    status: Status
    cause: Cause
    why: str
    evidence_used: list[str]
    proof_ids: list[str]


class Verdict(BaseModel):
    """What the app stores and shows. Proof is copied from memory, never written by the model."""
    status: Status
    cause: Cause
    why: str
    evidence_used: list[str] = []
    proof: list[Memory] = []
    model: str = ""


class NoteFinding(BaseModel):
    """What a staff note means for decisions we already made."""
    affects_past_decisions: bool
    place: str | None = None
    problem: Literal["wrong_measurement", "other_problem", "none"] = "none"
    from_date: str | None = None
    to_date: str | None = None
    summary: str = ""


class NoteIn(BaseModel):
    text: str = Field(min_length=3, max_length=1500)
    author: str = Field(default="Staff", max_length=60)
    at: str | None = None
