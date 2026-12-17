"""Scores the agent on the unseen returns, with memory off and then on. The testing member runs this:

    python -m backend.score          the 10 returns we used while building
    python -m backend.score fresh    10 returns written after the rules were final

It uses the same model and the same rules both times. It never prints the secret answers.
Run it on a freshly reset demo. It adds the Hub 7 scale note to memory, then removes it again.
"""
import asyncio
import json
import sys
from datetime import datetime

from .cases import load_json, note_document
from .config import ROOT, load_settings
from .judge import GroqJudge
from .ledger import Ledger
from .memory import HindsightMemory
from .schemas import AppError

PAUSE = 45  # seconds between returns, to stay under Groq's free limit for one minute


def load_tests(name: str) -> tuple[list[dict], dict]:
    answer_file = ROOT / f"answers_SECRET/{name}_answers.json"
    return load_json(ROOT / f"data/{name}_returns.json"), load_json(answer_file) if answer_file.exists() else {}


def count(results: dict, answers: dict) -> dict:
    return {"status_right": sum(r["status"] == answers[c]["status"] for c, r in results.items()),
            "cause_right": sum(r["cause"] == answers[c]["cause"] for c, r in results.items()),
            "out_of": len(results), "missed": [c for c, r in results.items() if r["status"] != answers[c]["status"]]}


async def main(name: str = "unseen") -> int:
    settings = load_settings()
    if settings.mode != "live":
        print("Scoring needs real keys, because practice mode is not the real agent. "
              f"Missing in .env: {', '.join(settings.missing_keys)}")
        return 1
    cases, answers = load_tests(name)
    if not answers:
        print("The secret answers are not in this copy. Ask the testing member to run this.")
        return 1
    if Ledger(settings.var_dir / "live.db").added_documents():
        print("The demo has been used since the last reset, so memory is not clean. Press Reset demo, then run this again.")
        return 1
    memory = HindsightMemory(settings)
    judge = GroqJudge(settings, allow_fallback=False, max_wait=90)  # one model for a fair comparison
    note = note_document(load_json(settings.data_dir / "live_demo_note.json"))
    off, on = {}, {}
    try:
        await memory.save([note])
        for case in cases:
            case_id = case["case_id"]
            if off:  # not the first one
                await asyncio.sleep(PAUSE)
            off[case_id] = (await judge.judge(case, None)).model_dump()
            on[case_id] = (await judge.judge(case, await memory.about_case(case))).model_dump()
            print(f"{case_id}: checked both ways", flush=True)
    except AppError as error:
        print(f"Stopped early, so there is no score. {error.message}")
        return 1
    finally:
        try:
            await memory.delete([note.doc_id])
        except AppError:
            print("Could not remove the test note from memory. Run backend.load_memory again before the demo.")
        await memory.close()
        await judge.close()
    result = {"at": datetime.now().isoformat(timespec="seconds"), "model": settings.model,
              "memory_off": count(off, answers), "memory_on": count(on, answers),
              "answers_given": {"memory_off": off, "memory_on": on}}
    (ROOT / "results").mkdir(exist_ok=True)
    saved = "results/score.json" if name == "unseen" else f"results/score-{name}.json"
    (ROOT / saved).write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for label, key in (("Memory off", "memory_off"), ("Memory on ", "memory_on")):
        s = result[key]
        print(f"{label}: {s['status_right']} of {s['out_of']} decisions right, {s['cause_right']} causes right. "
              f"Missed: {', '.join(s['missed']) or 'none'}")
    print(f"Saved to {saved}")
    return 0


if __name__ == "__main__":
    chosen = sys.argv[1] if len(sys.argv) > 1 else "unseen"
    if chosen not in ("unseen", "fresh"):
        sys.exit("Choose unseen or fresh.")
    sys.exit(asyncio.run(main(chosen)))
