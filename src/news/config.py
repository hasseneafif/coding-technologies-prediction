"""Environment / OpenAI config for the news layer. Reads tech-radar/.env (gitignored)."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load_env() -> None:
    """Minimal .env loader (no dependency); does not override real env vars."""
    env = ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def api_key() -> str | None:
    load_env()
    return os.environ.get("OPENAI_API_KEY")


def model() -> str:
    load_env()
    return os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
