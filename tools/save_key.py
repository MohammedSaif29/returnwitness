"""Saves the key you just copied into .env, without showing it.

Copy the key first, then run one of these:
    python3 tools/save_key.py groq
    python3 tools/save_key.py hindsight
"""
import re
import subprocess
import sys
from pathlib import Path

NAMES = {"groq": "GROQ_API_KEY", "hindsight": "HINDSIGHT_API_KEY"}
ENV = Path(__file__).resolve().parent.parent / ".env"


def save(which: str, copied: str, env: Path = ENV) -> str:
    key = copied.strip()
    if not re.fullmatch(r"[A-Za-z0-9_.\-]{20,400}", key):
        return "Not saved. What you copied doesn't look like a key. Press Copy next to the key, then run this again."
    if key.startswith("gsk_") != (which == "groq"):
        return f"Not saved. That looks like the wrong key for {which.title()}. Copy the {which.title()} key, then run this again."
    name = NAMES[which]
    text, found = re.subn(rf"(?m)^{name}=.*$", lambda _: f"{name}={key}", env.read_text(encoding="utf-8"))
    if not found:
        text = text.rstrip("\n") + f"\n{name}={key}\n"
    env.write_text(text, encoding="utf-8")
    env.chmod(0o600)
    return f"Saved your {which.title()} key. You can go back to Claude now."


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in NAMES:
        sys.exit("Use: python3 tools/save_key.py groq   or   python3 tools/save_key.py hindsight")
    if not ENV.exists():
        ENV.write_text((ENV.parent / ".env.example").read_text(encoding="utf-8"), encoding="utf-8")
    message = save(sys.argv[1], subprocess.run(["pbpaste"], capture_output=True, text=True).stdout)
    if message.startswith("Saved"):
        subprocess.run(["pbcopy"], input="", text=True)  # so the key is not pasted somewhere by mistake
    print(message)
