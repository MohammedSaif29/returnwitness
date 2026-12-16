import asyncio
import json
from types import SimpleNamespace

import groq
import httpx
import pytest

from backend.cases import load_json
from backend.config import Settings
from backend.judge import JUDGE_RULES, NOTE_RULES, GroqJudge
from backend.schemas import AppError, Memory

SETTINGS = Settings(groq_key="test")
CASE = next(c for c in load_json(SETTINGS.data_dir / "past_returns.json") if c["case_id"] == "R-118")
GOOD = {"status": "genuine", "cause": "scale_error", "why": "The scale was wrong.",
        "evidence_used": ["serial", "serial"], "proof_ids": ["M1", "M99"]}


class FakeGroq:
    """Gives back prepared answers in order, and records what it was asked."""

    def __init__(self, *answers):
        self.answers, self.asked = list(answers), []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    async def create(self, **request):
        self.asked.append(request)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        text = answer if isinstance(answer, str) else json.dumps(answer)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))])


def error(kind, status, **headers):
    response = httpx.Response(status, headers=headers, request=httpx.Request("POST", "https://example.test"))
    return kind("no", response=response, body=None)


def ask(client, memories=None, **options):
    return asyncio.run(GroqJudge(SETTINGS, client, **options).judge(CASE, memories))


def test_proof_comes_from_memory_and_cannot_be_invented():
    memory = Memory(text="Hub 7 scale replaced", date="2026-12-17T09:10:00+05:30", doc_id="L-01")
    verdict = ask(FakeGroq(GOOD), [memory])
    assert verdict.proof == [memory]  # M99 does not exist, so it is dropped
    assert verdict.evidence_used == ["serial"]


def test_memory_on_and_off_use_the_same_rules_and_model():
    off, on = FakeGroq(GOOD), FakeGroq(GOOD)
    assert ask(off).proof == []
    ask(on, [Memory(text="Something remembered")])
    a, b = off.asked[0], on.asked[0]
    assert a["model"] == b["model"] and a["messages"][0] == b["messages"][0]
    assert "Something remembered" not in str(a) and "Something remembered" in str(b)
    assert CASE["customer"] not in str(a)


def test_rules_give_no_hint_about_the_demo():
    for word in ("hub 7", "200", "december", "table 2", "van 12", "charger"):
        assert word not in (JUDGE_RULES + NOTE_RULES).lower()


def test_backup_model_is_used_at_the_rate_limit():
    client = FakeGroq(error(groq.RateLimitError, 429), GOOD)
    assert ask(client).model == SETTINGS.fallback_model


def test_scoring_waits_instead_of_changing_model():
    client = FakeGroq(error(groq.RateLimitError, 429, **{"retry-after": "0"}), GOOD)
    assert ask(client, allow_fallback=False).model == SETTINGS.model


def test_bad_format_is_retried_then_explained():
    assert ask(FakeGroq("not json", GOOD)).status == "genuine"
    with pytest.raises(AppError, match="wrong format"):
        ask(FakeGroq(*["{}"] * 6))


def test_empty_answer_error_is_retried():
    client = FakeGroq(error(groq.BadRequestError, 400), error(groq.BadRequestError, 400), GOOD)
    assert ask(client, allow_fallback=False).status == "genuine"


def test_bad_key_is_explained():
    with pytest.raises(AppError, match="GROQ_API_KEY"):
        ask(FakeGroq(error(groq.AuthenticationError, 401)))
