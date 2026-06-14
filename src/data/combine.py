"""Merge the survey panel with external package/GitHub signals into one per-tech record.

Output: data/interim/panel.pkl  ->  dict[tech] = {
    category, used: {year: pct}, want: {year: pct},
    npm_yoy, npm_series, pypi_last_month, github_repos
}

This is a pure data merge — no modeling. trend.py turns these series into forecast
parameters; montecarlo.py simulates them.
"""
from __future__ import annotations

import json
import pickle
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
INTERIM = ROOT / "data" / "interim"


def _load_json(name: str) -> dict:
    p = INTERIM / name
    if p.exists():
        try:
            return json.loads(p.read_text())
        except json.JSONDecodeError:
            return {}
    return {}


def main() -> dict:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    panel_path = INTERIM / "survey_panel.pkl"
    if not panel_path.exists():
        raise SystemExit("Missing survey_panel.pkl — run: python -m src.data.ingest_survey")
    sp = pd.read_pickle(panel_path)

    pkg = _load_json("pkg_signals.json")
    gh = _load_json("github_signals.json")

    out: dict[str, dict] = {}
    for tech, g in sp.groupby("tech"):
        g = g.sort_values("year")
        rec = {
            "category": g["category"].iloc[0],
            "used": dict(zip(g["year"].astype(int), g["used_pct"].astype(float))),
            "want": dict(zip(g["year"].astype(int), g["want_pct"].astype(float))),
        }
        p = pkg.get(tech, {})
        rec["npm_yoy"] = p.get("npm_yoy")
        rec["npm_series"] = p.get("npm_series")
        rec["pypi_last_month"] = p.get("pypi_last_month")
        rec["github_repos"] = gh.get(tech, {}).get("repos")
        out[tech] = rec

    INTERIM.mkdir(parents=True, exist_ok=True)
    with open(INTERIM / "panel.pkl", "wb") as fh:
        pickle.dump(out, fh)

    n_pkg = sum(1 for t in out if out[t]["npm_yoy"] is not None or out[t]["pypi_last_month"])
    n_gh = sum(1 for t in out if out[t]["github_repos"])
    print(f"panel.pkl: {len(out)} techs  ({n_pkg} with package signals, {n_gh} with GitHub)")
    return out


if __name__ == "__main__":
    main()
