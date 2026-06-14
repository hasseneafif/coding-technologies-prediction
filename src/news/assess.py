"""LLM momentum assessment: read recent headlines, emit a bounded momentum signal.

The model returns, per technology, a momentum score in [-1, +1] (is near-term news
pointing up or down?) with a confidence in [0, 1] and a one-line rationale. We use
OpenAI structured outputs (JSON schema) so the result is always machine-readable.

These signals are turned into *bounded* nudges to each tech's recent growth in
adjust.py — the LLM tilts the forecast, it never overrides the data.
"""
from __future__ import annotations

import json

from openai import OpenAI

from src.news.config import api_key, model

SCHEMA = {
    "name": "tech_momentum",
    "schema": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "assessments": {
                "type": "array",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {
                        "tech": {"type": "string"},
                        "momentum": {"type": "number", "minimum": -1, "maximum": 1},
                        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                        "rationale": {"type": "string"},
                    },
                    "required": ["tech", "momentum", "confidence", "rationale"],
                },
            }
        },
        "required": ["assessments"],
    },
    "strict": True,
}

SYSTEM = (
    "You are a technology-trend analyst. Given recent news headlines about software "
    "technologies, judge each one's NEAR-TERM adoption momentum over the next 1-2 years. "
    "momentum: +1 = strong tailwind (breakout adoption, major release, ecosystem surge), "
    "0 = neutral/no signal, -1 = strong headwind (decline, deprecation, layoffs, license "
    "backlash, being displaced). confidence reflects how clearly the headlines support "
    "your read (low if headlines are sparse, generic, or off-topic). Be skeptical and "
    "conservative: most mature technologies are near 0. Keep rationale to one short clause."
)


def assess_batch(items: list[dict]) -> list[dict]:
    """items: [{'tech': str, 'headlines': [str, ...]}, ...] -> list of assessments."""
    key = api_key()
    if not key:
        raise RuntimeError("OPENAI_API_KEY not set (see .env)")
    client = OpenAI(api_key=key)

    payload = {it["tech"]: it["headlines"] for it in items if it["headlines"]}
    if not payload:
        return []
    user = (
        "Assess the near-term momentum of each technology from its headlines.\n\n"
        + json.dumps(payload, ensure_ascii=False, indent=2)
    )
    resp = client.chat.completions.create(
        model=model(),
        temperature=0.2,
        response_format={"type": "json_schema", "json_schema": SCHEMA},
        messages=[{"role": "system", "content": SYSTEM},
                  {"role": "user", "content": user}],
    )
    data = json.loads(resp.choices[0].message.content)
    return data.get("assessments", [])
