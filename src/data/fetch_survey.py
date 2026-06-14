"""Auto-download the Stack Overflow Developer Survey results via the StackExchange/Survey
GitHub repo. The CSVs are stored with Git LFS, so we:

  1. read the LFS pointer file (results.csv on raw.githubusercontent.com) -> oid + size
  2. resolve the real download URL through the LFS batch API
  3. stream the CSV to data/raw/so-survey/<year>.csv

No auth, no manual download. Source:
  https://github.com/StackExchange/Survey/tree/main/packages/archive/<year>
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "so-survey"

REPO = "StackExchange/Survey"
RAW_BASE = f"https://raw.githubusercontent.com/{REPO}/main/packages/archive"
API_BASE = f"https://api.github.com/repos/{REPO}/contents/packages/archive"
LFS_BATCH = f"https://github.com/{REPO}.git/info/lfs/objects/batch"

DEFAULT_YEARS = list(range(2017, 2026))  # 2017-2025: tech "used/want" questions are usable


def _find_results_name(year: int) -> str:
    """Return the results CSV filename for a year (usually 'results.csv')."""
    r = requests.get(f"{API_BASE}/{year}", timeout=30)
    r.raise_for_status()
    files = [f["name"] for f in r.json() if f.get("type") == "file"]
    if "results.csv" in files:
        return "results.csv"
    csvs = [f for f in files if f.endswith(".csv") and "schema" not in f.lower()]
    if not csvs:
        raise FileNotFoundError(f"{year}: no results csv found (files: {files})")
    return csvs[0]


def _parse_pointer(text: str) -> tuple[str, int]:
    oid = re.search(r"oid sha256:([0-9a-f]+)", text)
    size = re.search(r"size (\d+)", text)
    if not (oid and size):
        raise ValueError("not a Git LFS pointer (file may be inlined or missing)")
    return oid.group(1), int(size.group(1))


def _resolve_lfs(oid: str, size: int) -> str:
    body = {
        "operation": "download",
        "transfers": ["basic"],
        "objects": [{"oid": oid, "size": size}],
    }
    headers = {
        "Accept": "application/vnd.git-lfs+json",
        "Content-Type": "application/vnd.git-lfs+json",
    }
    r = requests.post(LFS_BATCH, json=body, headers=headers, timeout=30)
    r.raise_for_status()
    obj = r.json()["objects"][0]
    if "actions" not in obj:
        raise RuntimeError(f"LFS gave no download action: {obj.get('error', obj)}")
    return obj["actions"]["download"]["href"]


def fetch_year(year: int, force: bool = False) -> Path | None:
    dest = RAW / f"{year}.csv"
    if dest.exists() and dest.stat().st_size > 1_000_000 and not force:
        print(f"  {year}: already have {dest.name} ({dest.stat().st_size/1e6:.0f} MB)")
        return dest

    name = _find_results_name(year)
    ptr = requests.get(f"{RAW_BASE}/{year}/{name}", timeout=30)
    ptr.raise_for_status()
    try:
        oid, size = _parse_pointer(ptr.text)
    except ValueError:
        # not LFS — the pointer endpoint already returned the real CSV
        dest.write_bytes(ptr.content)
        print(f"  {year}: saved inline {dest.name} ({len(ptr.content)/1e6:.1f} MB)")
        return dest

    href = _resolve_lfs(oid, size)
    RAW.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".csv.part")
    got = 0
    with requests.get(href, stream=True, timeout=120) as resp:
        resp.raise_for_status()
        with open(tmp, "wb") as fh:
            for chunk in resp.iter_content(chunk_size=1 << 20):
                fh.write(chunk)
                got += len(chunk)
                pct = got / size * 100 if size else 0
                print(f"\r  {year}: {got/1e6:6.0f}/{size/1e6:.0f} MB ({pct:4.0f}%)", end="", flush=True)
    tmp.replace(dest)
    print(f"  -> {dest.name}")
    return dest


def main(years: list[int] | None = None, force: bool = False):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    years = years or DEFAULT_YEARS
    print(f"Fetching SO survey results for {years[0]}-{years[-1]} into {RAW}")
    ok = []
    for y in years:
        try:
            if fetch_year(y, force=force):
                ok.append(y)
        except Exception as e:  # noqa: BLE001 - report and continue
            print(f"\n  {y}: FAILED ({e})")
    print(f"\nDone. Have {len(ok)} year(s): {ok}")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:]]
    force = "--force" in args
    yrs = [int(a) for a in args if a.isdigit()] or None
    main(years=yrs, force=force)
