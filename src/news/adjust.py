"""Turn LLM momentum signals into BOUNDED nudges to each tech's growth rate.

delta = clip(SCALE * momentum * confidence, -CAP, +CAP), in annual log-growth units.
With SCALE=0.05 the strongest possible signal moves growth by ~5 percentage points/yr —
enough to matter, never enough to override years of survey data.
"""
from __future__ import annotations

SCALE = 0.05
CAP = 0.06


def to_delta(momentum: float, confidence: float) -> float:
    d = SCALE * float(momentum) * float(confidence)
    return max(-CAP, min(CAP, d))


def deltas_from_assessments(assessments: list[dict]) -> dict[str, float]:
    out: dict[str, float] = {}
    for a in assessments:
        tech = a.get("tech")
        if not tech:
            continue
        out[tech] = to_delta(a.get("momentum", 0.0), a.get("confidence", 0.0))
    return out
