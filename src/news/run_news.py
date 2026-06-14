"""Orchestrate the news layer:

  1. pick the techs worth assessing (the headline contenders)
  2. pull recent headlines for each (Google News RSS)
  3. LLM -> bounded momentum signal -> bounded growth delta
  4. re-run the Monte Carlo WITH the deltas and show what moved

Outputs:
  outputs/news_deltas.json     per-tech momentum, confidence, rationale, delta
  outputs/tech_radar_news.csv  news-adjusted ranking
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

from src.news.adjust import deltas_from_assessments
from src.news.assess import assess_batch
from src.news.config import api_key, model
from src.news.ingest import fetch_headlines
from src.simulate.montecarlo import run

ROOT = Path(__file__).resolve().parents[2]
OUTPUTS = ROOT / "outputs"
BATCH = 15


def _pick_techs(limit: int) -> list[str]:
    csv = OUTPUTS / "tech_radar.csv"
    if csv.exists():
        df = pd.read_csv(csv)
        # contenders for "the future": top by score + the most-adopted incumbents
        top = list(df.head(limit)["tech"])
        big = list(df.sort_values("used_now", ascending=False).head(limit)["tech"])
        seen, out = set(), []
        for t in top + big:
            if t not in seen:
                seen.add(t); out.append(t)
        return out
    raise SystemExit("Run the base model first: python -m src.simulate.montecarlo")


def main(limit: int = 35, n_sims: int = 20000, refresh: bool = True):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    cache = OUTPUTS / "news_deltas.json"

    if not refresh and cache.exists():
        # reuse the last LLM assessment (no API call) — handy for regenerating outputs
        cached = json.loads(cache.read_text(encoding="utf-8"))
        by_tech = {t: v for t, v in cached.items()}
        deltas = {t: v.get("delta", 0.0) for t, v in cached.items()}
        print(f"News layer: reusing cached assessment ({len(deltas)} techs)")
    else:
        if not api_key():
            raise SystemExit("OPENAI_API_KEY not set — add it to tech-radar/.env (see DATA.md).")
        techs = _pick_techs(limit)
        print(f"News layer: assessing {len(techs)} techs with {model()}")
        items = []
        for t in techs:
            hl = fetch_headlines(t)
            items.append({"tech": t, "headlines": hl})
            print(f"\r  headlines: {t[:22]:23s} ({len(hl)})", end="", flush=True)
        print()
        assessments = []
        for i in range(0, len(items), BATCH):
            assessments += assess_batch(items[i:i + BATCH])
        deltas = deltas_from_assessments(assessments)
        by_tech = {a["tech"]: a for a in assessments}
        OUTPUTS.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(
            {t: {**by_tech.get(t, {}), "delta": round(deltas.get(t, 0.0), 4)} for t in techs},
            ensure_ascii=False, indent=2))

    base, last_year, horizon = run(n_sims=n_sims, tag="")
    adj, _, _ = run(n_sims=n_sims, deltas=deltas, tag="_news")

    # show the biggest movers
    m = base[["tech", "future_score", "proj_used"]].merge(
        adj[["tech", "future_score", "proj_used"]], on="tech", suffixes=("_base", "_news"))
    m["d_proj"] = m["proj_used_news"] - m["proj_used_base"]
    m["abs"] = m["d_proj"].abs()
    movers = m.sort_values("abs", ascending=False).head(12)
    print(f"\nBiggest news-driven moves (proj {horizon} adoption):")
    for _, r in movers.iterrows():
        a = by_tech.get(r["tech"], {})
        arrow = "up" if r["d_proj"] > 0 else "dn"
        print(f"  {r['tech'][:20]:21s} {arrow} {r['d_proj']*100:+4.1f}pp  "
              f"mom={a.get('momentum',0):+.2f} conf={a.get('confidence',0):.2f}  {a.get('rationale','')[:48]}")
    print("\n-> outputs/tech_radar_news.csv, outputs/news_deltas.json")


if __name__ == "__main__":
    import sys as _sys
    main(refresh="--cached" not in _sys.argv)
