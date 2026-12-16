"""Settings, read from .env. Keys are never printed or sent to the screen."""
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    hindsight_key: str = field(default="", repr=False)
    groq_key: str = field(default="", repr=False)
    hindsight_url: str = "https://api.hindsight.ai"
    bank: str = "returnwitness"
    model: str = "openai/gpt-oss-120b"
    fallback_model: str = "openai/gpt-oss-20b"
    data_dir: Path = ROOT / "data"
    var_dir: Path = ROOT / "var"

    @property
    def missing_keys(self) -> list[str]:
        return [name for name, value in (("HINDSIGHT_API_KEY", self.hindsight_key),
                                         ("GROQ_API_KEY", self.groq_key)) if not value]

    @property
    def mode(self) -> str:
        """"live" uses Hindsight and Groq. "practice" is a labelled stand-in for building the screen."""
        return "practice" if self.missing_keys else "live"


def load_settings() -> Settings:
    load_dotenv(ROOT / ".env")

    def read(name: str, default: str = "") -> str:
        return (os.getenv(name) or default).strip()

    return Settings(
        hindsight_key=read("HINDSIGHT_API_KEY"),
        groq_key=read("GROQ_API_KEY"),
        hindsight_url=read("HINDSIGHT_BASE_URL", Settings.hindsight_url),
        bank=read("HINDSIGHT_BANK", Settings.bank),
        model=read("GROQ_MODEL", Settings.model),
        fallback_model=read("GROQ_FALLBACK_MODEL", Settings.fallback_model),
    )
