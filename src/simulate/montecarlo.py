"""Monte Carlo forecast of technology adoption -> "which techs are the future".

For each technology we simulate thousands of forward adoption paths. Each year the
log-growth = damped momentum + fading leading-indicator premium + Gaussian shock
(sigma from the tech's own historical volatility). Aggregating the final-year
distribution gives, per tech:

  proj_used      median projected adoption at the horizon (+ 80% credible interval)
  growth_x       median (proj_used / used_now)
  P_rising       probability adoption is higher at the horizon than today
  trajectory     Rising / Stable / Declining
  future_score   blended percentile rank (projected level + growth + desire)

Outputs:
  outputs/tech_radar.csv    master ranking
  outputs/trajectories.pkl  per-tech history + forecast fan (for the Streamlit app)
  outputs/meta.json
"""
from __future__ import annotations

import json
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from src.models.trend import EPS, build_forecasts

ROOT = Path(__file__).resolve().parents[2]
INTERIM = ROOT / "data" / "interim"
OUTPUTS = ROOT / "outputs"

HORIZON_AHEAD = 3      # years past the latest survey year
RISE_P = 0.62          # P_rising threshold for "Rising"
RISE_G = 1.08
FALL_P = 0.38
FALL_G = 0.93
ADOPT_FLOOR = 0.03     # min current adoption to appear in headline "rising" list


def simulate_tech(fc, steps: int, n_sims: int, rng) -> dict:
    path_mean = np.array(fc.expected_path(steps))            # (steps,)
    noise = rng.normal(0.0, fc.sigma_g, size=(n_sims, steps))
    g = path_mean[None, :] + noise
    log_u = np.log(max(fc.used_now, EPS)) + np.cumsum(g, axis=1)
    u = np.clip(np.exp(log_u), 0.0, 0.99)                    # (n_sims, steps)

    final = u[:, -1]
    med_path = np.median(u, axis=0)
    p10_path = np.percentile(u, 10, axis=0)
    p90_path = np.percentile(u, 90, axis=0)
    return {
        "proj_used": float(np.median(final)),
        "p10": float(np.percentile(final, 10)),
        "p90": float(np.percentile(final, 90)),
        "growth_x": float(np.median(final) / fc.used_now) if fc.used_now > EPS else np.nan,
        "P_rising": float(np.mean(final > fc.used_now)),
        "med_path": med_path.tolist(),
        "p10_path": p10_path.tolist(),
        "p90_path": p90_path.tolist(),
    }


def classify(p_rising: float, growth_x: float) -> str:
    if p_rising >= RISE_P and growth_x >= RISE_G:
        return "Rising"
    if p_rising <= FALL_P and growth_x <= FALL_G:
        return "Declining"
    return "Stable"


def run(n_sims: int = 20000, seed: int = 42, deltas: dict | None = None, tag: str = ""):
    fcs = build_forecasts()
    if deltas:  # LLM news layer: bounded additive nudge to momentum
        for tech, d in deltas.items():
            if tech in fcs:
                fcs[tech].recent_g += d

    last_year = max(max(f.years) for f in fcs.values() if f.years)
    horizon_year = last_year + HORIZON_AHEAD
    steps = HORIZON_AHEAD
    rng = np.random.default_rng(seed)

    rows, trajectories = [], {}
    for tech, fc in fcs.items():
        if not fc.confident:
            continue
        sim = simulate_tech(fc, steps, n_sims, rng)
        rows.append({
            "tech": tech, "category": fc.category,
            "used_now": fc.used_now, "want_now": fc.want_now,
            "desire_ratio": fc.desire_ratio,
            "proj_used": sim["proj_used"], "p10": sim["p10"], "p90": sim["p90"],
            "growth_x": sim["growth_x"], "P_rising": sim["P_rising"],
            "trajectory": classify(sim["P_rising"], sim["growth_x"]),
            "n_years": fc.n_years,
            "npm_yoy": fc.signals.get("npm_yoy"),
            "github_repos": fc.signals.get("github_repos"),
        })
        trajectories[tech] = {
            "category": fc.category,
            "hist_years": fc.years,
            "hist_used": [fc.signals["used_series"].get(y, None) for y in fc.years],
            "fcast_years": list(range(last_year + 1, horizon_year + 1)),
            "med": sim["med_path"], "p10": sim["p10_path"], "p90": sim["p90_path"],
            "desire_ratio": fc.desire_ratio,
        }

    df = pd.DataFrame(rows)
    # future_score: blended percentile rank (projected level + growth + desire)
    df["r_level"] = df["proj_used"].rank(pct=True)
    df["r_growth"] = df["growth_x"].rank(pct=True)
    df["r_desire"] = df["desire_ratio"].rank(pct=True)
    df["future_score"] = (0.45 * df["r_level"] + 0.35 * df["r_growth"] + 0.20 * df["r_desire"])
    df = df.sort_values("future_score", ascending=False).reset_index(drop=True)

    OUTPUTS.mkdir(parents=True, exist_ok=True)
    cols = ["tech", "category", "used_now", "proj_used", "p10", "p90", "growth_x",
            "P_rising", "desire_ratio", "trajectory", "future_score", "n_years",
            "npm_yoy", "github_repos"]
    df[cols].to_csv(OUTPUTS / f"tech_radar{tag}.csv", index=False)
    with open(OUTPUTS / f"trajectories{tag}.pkl", "wb") as fh:
        pickle.dump(trajectories, fh)
    (OUTPUTS / f"meta{tag}.json").write_text(json.dumps({
        "n_sims": n_sims, "seed": seed, "last_survey_year": int(last_year),
        "horizon_year": int(horizon_year), "n_techs": len(df),
        "news_adjusted": bool(deltas),
    }, indent=2))
    return df, last_year, horizon_year


def _print_views(df: pd.DataFrame, last_year: int, horizon_year: int):
    def fmt(sub, score_col=None):
        for _, r in sub.iterrows():
            extra = f"{r['growth_x']:5.2f}x  P_rise {r['P_rising']*100:3.0f}%"
            print(f"  {r['tech'][:24]:25s}{r['category']:9s}"
                  f"{r['used_now']*100:5.1f}% -> {r['proj_used']*100:4.1f}%  {extra}")

    print(f"\n=== TECH RADAR: forecast to {horizon_year} (survey through {last_year}) ===")
    print(f"\nTop 15 'technologies of the future' (blended future score):")
    fmt(df.head(15))

    rising = df[(df.trajectory == "Rising") & (df.used_now >= ADOPT_FLOOR)].sort_values("growth_x", ascending=False)
    print(f"\nFastest rising (>= {ADOPT_FLOOR*100:.0f}% adoption today):")
    fmt(rising.head(12))

    declining = df[df.trajectory == "Declining"].sort_values("growth_x")
    print(f"\nDeclining:")
    fmt(declining.head(10))

    print(f"\nMost-adopted in {horizon_year} (projected):")
    fmt(df.sort_values("proj_used", ascending=False).head(10))


def main(n_sims: int = 20000, seed: int = 42):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    df, last_year, horizon_year = run(n_sims=n_sims, seed=seed)
    print(f"ran {n_sims:,} simulations (seed={seed}) -> outputs/tech_radar.csv")
    _print_views(df, last_year, horizon_year)
    return df


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 20000
    main(n_sims=n)
