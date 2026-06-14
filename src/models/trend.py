"""Per-technology forecast parameters from the merged panel.

For each tech we turn its yearly adoption series into a small, interpretable set of
parameters that drive the Monte Carlo:

  used_now      latest adoption share (level)
  desire_ratio  want_now / used_now  -- the leading indicator (people want it more
                than they currently use it -> poised to grow; <1 -> falling out of favor)
  recent_g      blended recent annual log-growth (momentum), survey + npm/pypi
  sigma_g       volatility of annual log-growth (drives the uncertainty fan)

The expected future growth path damps momentum toward zero (no tech grows forever)
and adds a fading leading-indicator premium. montecarlo.py samples around it.
"""
from __future__ import annotations

import math
import pickle
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INTERIM = ROOT / "data" / "interim"

# --- model constants (interpretable, deliberately conservative) ---
DAMP = 0.65          # momentum & desire premium fade by this factor each year ahead
LI_BETA = 0.12       # leading-indicator premium per unit of (desire_ratio - 1)
LI_CAP = 0.15        # cap on the per-year desire premium (log-growth units)
EXT_W = 0.20         # weight on external (npm) growth when blending momentum (corroboration)
SIGMA_FLOOR = 0.07   # min annual log-growth volatility
SIGMA_CAP = 0.50     # max
MIN_YEARS = 3        # need at least this many positive years to rank confidently
EPS = 1e-4


@dataclass
class TechForecast:
    tech: str
    category: str
    years: list[int]
    used_now: float
    want_now: float
    desire_ratio: float
    survey_g: float
    recent_g: float
    sigma_g: float
    n_years: int
    confident: bool
    signals: dict = field(default_factory=dict)

    def expected_path(self, horizon: int) -> list[float]:
        """Mean annual log-growth for each step 1..horizon."""
        premium = max(-LI_CAP, min(LI_CAP, LI_BETA * (self.desire_ratio - 1.0)))
        path = []
        for h in range(1, horizon + 1):
            decay = DAMP ** (h - 1)
            path.append(self.recent_g * decay + premium * decay)
        return path


def _annual_log_growths(used: dict[int, float]) -> list[tuple[int, float]]:
    items = sorted((y, v) for y, v in used.items() if v and v > EPS)
    out = []
    for (y0, v0), (y1, v1) in zip(items, items[1:]):
        if y1 == y0 + 1 or y1 - y0 <= 2:  # tolerate a one-year gap
            out.append((y1, math.log(v1 / v0)))
    return out


def _weighted_recent(growths: list[float], k: int = 3) -> float:
    """Exponentially-weighted mean of the last k log-growths (recent weighs more)."""
    g = growths[-k:]
    if not g:
        return 0.0
    w = [DAMP ** (len(g) - 1 - i) for i in range(len(g))]
    return sum(wi * gi for wi, gi in zip(w, g)) / sum(w)


def _stdev(xs: list[float]) -> float:
    if len(xs) < 2:
        return SIGMA_FLOOR
    m = sum(xs) / len(xs)
    var = sum((x - m) ** 2 for x in xs) / (len(xs) - 1)
    return math.sqrt(var)


def build_one(tech: str, rec: dict) -> TechForecast:
    used = {int(y): float(v) for y, v in rec["used"].items()}
    want = {int(y): float(v) for y, v in rec.get("want", {}).items()}
    years = sorted(used)
    used_now = used[years[-1]] if years else 0.0
    # want_now: most recent year that has a want value (want stops in some years)
    want_years = sorted(y for y, v in want.items() if v and v > 0)
    want_now = want[want_years[-1]] if want_years else 0.0
    desire_ratio = (want_now / used_now) if used_now > EPS else 1.0

    g_pairs = _annual_log_growths(used)
    growths = [g for _y, g in g_pairs]
    survey_g = _weighted_recent(growths)
    sigma_g = max(SIGMA_FLOOR, min(SIGMA_CAP, _stdev(growths)))

    # blend external growth (npm yoy) into momentum when available
    recent_g = survey_g
    npm_yoy = rec.get("npm_yoy")
    if npm_yoy is not None:
        ext_g = math.log(1.0 + max(-0.5, min(1.0, npm_yoy)))
        recent_g = (1 - EXT_W) * survey_g + EXT_W * ext_g

    n_years = len([y for y in years if used[y] > EPS])
    confident = n_years >= MIN_YEARS and used_now > EPS

    return TechForecast(
        tech=tech, category=rec["category"], years=years,
        used_now=used_now, want_now=want_now, desire_ratio=desire_ratio,
        survey_g=survey_g, recent_g=recent_g, sigma_g=sigma_g,
        n_years=n_years, confident=confident,
        signals={
            "npm_yoy": npm_yoy,
            "pypi_last_month": rec.get("pypi_last_month"),
            "github_repos": rec.get("github_repos"),
            "used_series": used, "want_series": want,
        },
    )


def build_forecasts(panel: dict | None = None) -> dict[str, TechForecast]:
    if panel is None:
        with open(INTERIM / "panel.pkl", "rb") as fh:
            panel = pickle.load(fh)
    return {t: build_one(t, rec) for t, rec in panel.items()}


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    fcs = build_forecasts()
    rows = sorted(fcs.values(), key=lambda f: -f.used_now)
    print(f"{len(fcs)} techs\n")
    print(f"{'tech':26s}{'cat':9s}{'used%':>7s}{'want%':>7s}{'desire':>7s}{'recent_g':>9s}{'conf':>5s}")
    for f in rows[:40]:
        print(f"{f.tech[:25]:26s}{f.category:9s}{f.used_now*100:6.1f}%{f.want_now*100:6.1f}%"
              f"{f.desire_ratio:7.2f}{f.recent_g:+9.3f}{'Y' if f.confident else 'n':>5s}")
