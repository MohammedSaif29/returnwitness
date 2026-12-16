"""The two scripts you run by hand: loading memory, and scoring."""
import asyncio
import json

from backend import load_memory, score
from backend.config import Settings
from backend.ledger import Ledger
from backend.practice import PracticeJudge


def live_settings(server, tmp_path):
    return Settings(hindsight_key="test", groq_key="test", hindsight_url=server.url, var_dir=tmp_path)


def test_load_memory_saves_everything_in_order(hindsight_server, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(load_memory, "load_settings", lambda: live_settings(hindsight_server, tmp_path))
    assert asyncio.run(load_memory.main()) == 0
    assert hindsight_server.seen[0][0] == "PUT"  # the memory bank is created first
    saved = [i for m, p, b in hindsight_server.seen if p.endswith("/memories") and m == "POST" for i in b["items"]]
    assert len(saved) == 87 and [i["timestamp"] for i in saved] == sorted(i["timestamp"] for i in saved)
    assert "L-01" not in {i["document_id"] for i in saved}  # the live note must stay out
    assert "Done in" in capsys.readouterr().out


def test_scripts_explain_missing_keys(tmp_path, monkeypatch, capsys):
    for script in (load_memory, score):
        monkeypatch.setattr(script, "load_settings", lambda: Settings(var_dir=tmp_path))
        assert asyncio.run(script.main()) == 1
    assert capsys.readouterr().out.count("HINDSIGHT_API_KEY") == 2


def scoring(hindsight_server, tmp_path, monkeypatch):
    (tmp_path / "data").mkdir()
    (tmp_path / "answers_SECRET").mkdir()
    cases = json.loads((Settings().data_dir / "unseen_returns.json").read_text())[:2]
    (tmp_path / "data/unseen_returns.json").write_text(json.dumps(cases))
    (tmp_path / "answers_SECRET/unseen_answers.json").write_text(json.dumps(
        {c["case_id"]: {"status": "genuine", "cause": "none", "why": "made up for this test"} for c in cases}))
    judge = PracticeJudge()
    monkeypatch.setattr(score, "ROOT", tmp_path)
    monkeypatch.setattr(score, "PAUSE", 0)
    monkeypatch.setattr(score, "GroqJudge", lambda *a, **k: judge)
    monkeypatch.setattr(score, "load_settings", lambda: live_settings(hindsight_server, tmp_path))


def test_scoring_checks_both_ways_and_cleans_up(hindsight_server, tmp_path, monkeypatch, capsys):
    scoring(hindsight_server, tmp_path, monkeypatch)
    assert asyncio.run(score.main()) == 0
    result = json.loads((tmp_path / "results/score.json").read_text())
    assert result["memory_off"]["out_of"] == result["memory_on"]["out_of"] == 2
    assert hindsight_server.seen[0][2]["items"][0]["document_id"] == "L-01"
    assert hindsight_server.seen[-1][0] == "DELETE" and hindsight_server.seen[-1][1].endswith("L-01")
    assert "made up for this test" not in capsys.readouterr().out


def test_scoring_refuses_a_used_demo(hindsight_server, tmp_path, monkeypatch, capsys):
    scoring(hindsight_server, tmp_path, monkeypatch)
    Ledger(tmp_path / "live.db").mark_added(["U-01-decision-1"])
    assert asyncio.run(score.main()) == 1 and "Reset demo" in capsys.readouterr().out
