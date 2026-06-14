# Data

Everything is fetched automatically — there is **no manual download step**.

## Stack Overflow Developer Survey (the adoption panel)

`src/data/fetch_survey.py` downloads the survey results straight from the public
`StackExchange/Survey` GitHub repo (years **2017–2025**). The CSVs are stored with
Git LFS, so the fetcher reads each LFS pointer, resolves the real file through the LFS
batch API, and streams it to `data/raw/so-survey/<year>.csv`.

```bash
python -m src.data.fetch_survey            # all years
python -m src.data.fetch_survey 2024 2025  # specific years
```

Source: https://github.com/StackExchange/Survey/tree/main/packages/archive — licensed
CC BY-SA. The raw CSVs are large and git-ignored.

`src/data/ingest_survey.py` then reads each CSV and, per technology per year, computes the
share of respondents who **use** it and who **want** to use it next year. Column names
changed across years (`LanguageWorkedWith` → `LanguageHaveWorkedWith`,
`LanguageDesireNextYear` → `LanguageWantToWorkWith`, and the 2017 `HaveWorked*` /
`WantWork*` scheme) — the loader detects "used" vs "want" columns by substring, so all
years parse without per-year hard-coding.

## External signals (no auth)

- **npm** (`api.npmjs.org`) — yearly download totals → a real multi-year series + YoY.
- **PyPI** (`pypistats.org`) — last-month downloads (recent window only).
- **GitHub** (search API) — repo counts per technology. Unauthenticated is rate-limited
  to ~10 req/min; set `GITHUB_TOKEN` to go faster.

```bash
python -m src.data.fetch_packages
python -m src.data.fetch_github
```

These are best-effort corroboration — the model runs fine without them.

## OpenAI key (only for the news layer)

The optional LLM news layer needs `OPENAI_API_KEY` (and optionally `OPENAI_MODEL`,
default `gpt-4o-mini`) in `tech-radar/.env` (git-ignored):

```
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4o-mini
```

## What's git-ignored

`data/raw/`, `data/interim/`, `.env`, `LINKEDIN_*`. The model `outputs/` (CSVs, the
trajectories, `dashboard.html`) **are** committed.
