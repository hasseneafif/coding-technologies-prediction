"""One-command pipeline: data -> signals -> model -> forecast.

    python run_all.py                # full run (fetches data + signals if missing)
    python run_all.py --no-fetch     # skip downloads, use what's on disk
    python run_all.py --news         # also run the OpenAI news layer at the end

The Monte Carlo step is the headline; everything before it prepares its inputs.
"""
from __future__ import annotations

import sys


def main():
    args = set(sys.argv[1:])
    do_fetch = "--no-fetch" not in args
    do_news = "--news" in args

    if do_fetch:
        from src.data import fetch_survey
        fetch_survey.main()

    from src.data import ingest_survey
    ingest_survey.main()

    if do_fetch:
        # external signals are best-effort; never fail the pipeline on them
        try:
            from src.data import fetch_packages
            fetch_packages.main()
        except Exception as e:  # noqa: BLE001
            print(f"[skip] package signals: {e}")
        try:
            from src.data import fetch_github
            fetch_github.main()
        except Exception as e:  # noqa: BLE001
            print(f"[skip] github signals: {e}")

    from src.data import combine
    combine.main()

    from src.simulate import montecarlo
    montecarlo.main()

    if do_news:
        from src.news import run_news
        run_news.main()

    # build the shareable artifacts (standalone dashboard + image)
    import make_dashboard
    make_dashboard.main()
    import make_image
    make_image.main()
    print("\nartifacts: dashboard.html, LINKEDIN_IMAGE.html  "
          "(png: python render.py LINKEDIN_IMAGE.html LINKEDIN_IMAGE.png 1200 1245)")


if __name__ == "__main__":
    main()
