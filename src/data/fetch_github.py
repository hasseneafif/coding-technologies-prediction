"""GitHub repo-count signal (current popularity cross-check), no auth required.

For languages we use the precise `language:` qualifier; for a few large frameworks/
tools we use `topic:`. This is a *current* snapshot (GitHub search has no historical
counts), used only to corroborate the survey's level/momentum and to flag fast-movers.

Unauthenticated search is rate-limited to ~10 req/min, so this is throttled and
best-effort: set GITHUB_TOKEN in the environment to go faster. Cached to
data/interim/github_signals.json — the model runs fine without it.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import requests

from src.data.taxonomy import CANON

ROOT = Path(__file__).resolve().parents[2]
INTERIM = ROOT / "data" / "interim"
SEARCH = "https://api.github.com/search/repositories"

# non-language techs that have a clean, well-populated GitHub topic
TOPICS = {
    "React": "react", "Vue.js": "vuejs", "Angular": "angular", "Svelte": "svelte",
    "Next.js": "nextjs", "Django": "django", "Flask": "flask", "FastAPI": "fastapi",
    "Spring": "spring-boot", "Laravel": "laravel", "Flutter": "flutter",
    "TensorFlow": "tensorflow", "PyTorch": "pytorch", "Kubernetes": "kubernetes",
    "Docker": "docker", "Terraform": "terraform", "PostgreSQL": "postgresql",
    "MongoDB": "mongodb", "Redis": "redis", "LangChain": "langchain",
}


def _headers() -> dict:
    h = {"Accept": "application/vnd.github+json"}
    tok = os.environ.get("GITHUB_TOKEN")
    if tok:
        h["Authorization"] = f"Bearer {tok}"
    return h


def _count(query: str, headers: dict) -> int | None:
    for attempt in range(3):
        r = requests.get(SEARCH, params={"q": query, "per_page": 1}, headers=headers, timeout=20)
        if r.status_code == 200:
            return int(r.json().get("total_count", 0))
        if r.status_code in (403, 429):  # rate limited
            wait = 20 * (attempt + 1)
            print(f"\n  rate limited, waiting {wait}s...", end="", flush=True)
            time.sleep(wait)
            continue
        return None
    return None


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    headers = _headers()
    authed = "Authorization" in headers
    delay = 2.0 if authed else 7.0  # respect unauth ~10/min
    print(f"Fetching GitHub repo counts ({'authed' if authed else 'unauth, slow'})")

    out: dict[str, dict] = {}
    languages = [t for t, (cat, _a) in CANON.items() if cat == "language"]
    jobs = [(t, f"language:{t}") for t in languages]
    jobs += [(t, f"topic:{topic}") for t, topic in TOPICS.items()]

    for tech, query in jobs:
        c = _count(query, headers)
        if c is not None:
            out[tech] = {"repos": c, "query": query}
        print(f"\r  {tech:28s} {c if c is not None else 'n/a':>10}", end="", flush=True)
        time.sleep(delay)

    INTERIM.mkdir(parents=True, exist_ok=True)
    (INTERIM / "github_signals.json").write_text(json.dumps(out, indent=2))
    print(f"\ngithub_signals.json: {len(out)} techs")
    return out


if __name__ == "__main__":
    main()
