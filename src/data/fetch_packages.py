"""External package-popularity signals (no auth):

  - npm   : yearly download totals per package -> a real multi-year series and a
            recent year-over-year growth rate (api.npmjs.org, lenient).
  - PyPI  : last-month downloads as a current-popularity snapshot (pypistats.org;
            the API only exposes recent windows, so no long history).

These corroborate the survey momentum and help techs the survey samples late or
thinly. Best-effort and cached to data/interim/pkg_signals.json — the model runs
fine without them.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
INTERIM = ROOT / "data" / "interim"

# canonical tech -> npm package (JS/TS ecosystem)
# only packages whose downloads actually represent the technology — e.g. the "node"
# and "deno" npm packages are NOT the runtimes, so they're deliberately excluded.
NPM = {
    "React": "react", "Vue.js": "vue", "Angular": "@angular/core", "Svelte": "svelte",
    "Next.js": "next", "Nuxt.js": "nuxt", "Express": "express", "TypeScript": "typescript",
    "Vite": "vite", "Webpack": "webpack", "jQuery": "jquery",
    "React Native": "react-native", "htmx": "htmx", "LangChain": "langchain",
}

# canonical tech -> PyPI package (Python ecosystem)
PYPI = {
    "Pandas": "pandas", "NumPy": "numpy", "PyTorch": "torch", "TensorFlow": "tensorflow",
    "scikit-learn": "scikit-learn", "Keras": "keras", "Django": "django", "Flask": "flask",
    "FastAPI": "fastapi", "LangChain": "langchain", "Hugging Face Transformers": "transformers",
    "Airflow": "apache-airflow", "Ray": "ray", "OpenCV": "opencv-python", "Spark": "pyspark",
}

NPM_POINT = "https://api.npmjs.org/downloads/point/{start}:{end}/{pkg}"
PYPI_RECENT = "https://pypistats.org/api/packages/{pkg}/recent"


def _get(url: str, tries: int = 3):
    for i in range(tries):
        try:
            r = requests.get(url, timeout=25)
            if r.status_code == 200:
                return r
            if r.status_code in (429, 500, 502, 503):
                time.sleep(1.5 * (i + 1))
                continue
            return None
        except requests.RequestException:
            time.sleep(1.0 * (i + 1))
    return None


def _npm_year(pkg: str, year: int) -> int | None:
    r = _get(NPM_POINT.format(start=f"{year}-01-01", end=f"{year}-12-31", pkg=pkg))
    if r is None:
        return None
    try:
        return int(r.json().get("downloads", 0)) or None
    except ValueError:
        return None


def fetch_npm(years: range) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for tech, pkg in NPM.items():
        series = {y: _npm_year(pkg, y) for y in years}
        series = {y: v for y, v in series.items() if v}
        if len(series) >= 2:
            ys = sorted(series)
            last, prev = series[ys[-1]], series[ys[-2]]
            yoy = (last / prev - 1.0) if prev else None
            out[tech] = {"series": series, "yoy": yoy, "latest": last, "src": "npm"}
        print(f"\r  npm  {tech:28s} {len(series)} yrs", end="", flush=True)
        time.sleep(0.05)
    print()
    return out


def fetch_pypi() -> dict[str, dict]:
    out: dict[str, dict] = {}
    for tech, pkg in PYPI.items():
        r = _get(PYPI_RECENT.format(pkg=pkg))
        if r is not None:
            try:
                out[tech] = {"last_month": int(r.json()["data"]["last_month"]), "src": "pypi"}
            except (KeyError, ValueError):
                pass
        print(f"\r  pypi {tech:28s}", end="", flush=True)
        time.sleep(0.5)
    print()
    return out


def main(start_year: int = 2018, end_year: int = 2025):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    years = range(start_year, end_year + 1)
    print(f"Fetching package signals ({start_year}-{end_year})")
    npm = fetch_npm(years)
    pypi = fetch_pypi()

    # merge: npm gives yoy + series; pypi gives a current snapshot
    merged: dict[str, dict] = {}
    for tech, d in npm.items():
        merged[tech] = {"npm_yoy": d.get("yoy"), "npm_latest": d.get("latest"),
                        "npm_series": d.get("series")}
    for tech, d in pypi.items():
        merged.setdefault(tech, {})["pypi_last_month"] = d.get("last_month")

    INTERIM.mkdir(parents=True, exist_ok=True)
    (INTERIM / "pkg_signals.json").write_text(json.dumps(merged, indent=2))
    print(f"\npkg_signals.json: {len(merged)} techs with package signals")
    return merged


if __name__ == "__main__":
    main()
