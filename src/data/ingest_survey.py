"""Read Stack Overflow Developer Survey ZIPs -> tidy yearly popularity panel.

For each year we compute, per tracked technology:
  - used_pct : share of respondents who report currently using it
  - want_pct : share who report wanting to use it next year (the leading indicator)

Column names drift across years; we detect "used" vs "want" columns by substring
rather than hard-coding per year:
  used  <- *HaveWorkedWith* / *WorkedWith* / *HaveWorked*   (e.g. LanguageWorkedWith)
  want  <- *WantToWorkWith* / *DesireNextYear* / *WantWork* (e.g. LanguageDesireNextYear)

Multi-answer cells are ';'-separated. Each respondent counts once per technology.
Output: data/interim/survey_panel.pkl  (long: tech, category, year, used_pct, want_pct, n_resp)
"""
from __future__ import annotations

import io
import re
import zipfile
from pathlib import Path

import pandas as pd

from src.data.taxonomy import canonicalize, category_of

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "so-survey"
INTERIM = ROOT / "data" / "interim"

WANT_PATTERNS = ("wanttoworkwith", "desirenextyear", "wantwork")
USED_PATTERNS = ("haveworkedwith", "workedwith", "haveworked")


def _year_of(name: str) -> int | None:
    m = re.search(r"(20\d{2})", name)
    return int(m.group(1)) if m else None


def _col_kind(col: str) -> str | None:
    c = col.lower().replace("_", "").replace(" ", "")
    if any(p in c for p in WANT_PATTERNS):
        return "want"
    if any(p in c for p in USED_PATTERNS):
        return "used"
    return None


def _open_csv_bytes(path: Path) -> bytes:
    """Return the bytes of survey_results_public.csv from a zip, dir, or csv path."""
    if path.is_dir():
        cand = list(path.rglob("survey_results_public.csv"))
        if not cand:
            raise FileNotFoundError(f"no survey_results_public.csv under {path}")
        return cand[0].read_bytes()
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as z:
            inner = [n for n in z.namelist() if n.endswith("survey_results_public.csv")]
            if not inner:
                raise FileNotFoundError(f"no survey_results_public.csv inside {path.name}")
            return z.read(inner[0])
    if path.suffix.lower() == ".csv":
        return path.read_bytes()
    raise ValueError(f"unsupported source: {path}")


def _shares(df: pd.DataFrame, cols: list[str]) -> tuple[dict[str, int], int]:
    """Count respondents (once each) mentioning each canonical tech across `cols`.

    Returns (counts_by_tech, n_respondents_with_any_answer).
    """
    if not cols:
        return {}, 0
    counts: dict[str, int] = {}
    answered = 0
    sub = df[cols]
    for row in sub.itertuples(index=False):
        seen: set[str] = set()
        any_ans = False
        for cell in row:
            if not isinstance(cell, str) or not cell.strip():
                continue
            any_ans = True
            for raw in cell.split(";"):
                canon = canonicalize(raw)
                if canon:
                    seen.add(canon)
        if any_ans:
            answered += 1
        for t in seen:
            counts[t] = counts.get(t, 0) + 1
    return counts, answered


def load_one(path: Path, year: int) -> pd.DataFrame:
    raw = _open_csv_bytes(path)
    header = pd.read_csv(io.BytesIO(raw), nrows=0)
    used_cols = [c for c in header.columns if _col_kind(c) == "used"]
    want_cols = [c for c in header.columns if _col_kind(c) == "want"]
    keep = used_cols + want_cols
    if not used_cols:
        raise ValueError(f"{year}: no 'used' columns detected (have {list(header.columns)[:8]}...)")
    df = pd.read_csv(io.BytesIO(raw), usecols=keep, dtype=str, low_memory=False)

    used_counts, n_used = _shares(df, used_cols)
    want_counts, n_want = _shares(df, want_cols)
    n_resp = max(n_used, n_want, 1)

    techs = set(used_counts) | set(want_counts)
    rows = []
    for t in techs:
        rows.append({
            "tech": t,
            "category": category_of(t),
            "year": year,
            "used_pct": used_counts.get(t, 0) / n_used if n_used else 0.0,
            "want_pct": want_counts.get(t, 0) / n_want if n_want else 0.0,
            "n_resp": n_resp,
        })
    return pd.DataFrame(rows)


def discover_sources() -> dict[int, Path]:
    """Map year -> source path (zip / dir / csv) found under data/raw/so-survey/."""
    out: dict[int, Path] = {}
    if not RAW.exists():
        return out
    for p in sorted(RAW.iterdir()):
        if p.name.startswith("."):
            continue
        y = _year_of(p.name)
        if y and (p.suffix.lower() in (".zip", ".csv") or p.is_dir()):
            out.setdefault(y, p)  # first match per year wins
    return out


def main() -> pd.DataFrame:
    import sys
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    sources = discover_sources()
    if not sources:
        raise SystemExit(
            f"No survey files found in {RAW}.\n"
            "See DATA.md: download the SO Developer Survey ZIPs (2017-2024) there."
        )

    frames = []
    for year, path in sorted(sources.items()):
        try:
            f = load_one(path, year)
            frames.append(f)
            print(f"  {year}: {len(f):3d} techs  <- {path.name}")
        except Exception as e:  # noqa: BLE001 - report and skip a bad year
            print(f"  {year}: SKIPPED ({e})")

    if not frames:
        raise SystemExit("No survey years could be parsed.")

    panel = pd.concat(frames, ignore_index=True).sort_values(["tech", "year"])
    INTERIM.mkdir(parents=True, exist_ok=True)
    panel.to_pickle(INTERIM / "survey_panel.pkl")

    yrs = sorted(panel["year"].unique())
    print(f"\nsurvey_panel.pkl: {panel['tech'].nunique()} techs x {len(yrs)} years "
          f"({yrs[0]}-{yrs[-1]}) -> {len(panel)} rows")
    return panel


if __name__ == "__main__":
    main()
