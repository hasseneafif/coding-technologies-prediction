"""Render an HTML file to PNG with headless Chrome/Edge (no extra deps).

    python render.py LINKEDIN_IMAGE.html LINKEDIN_IMAGE.png 1200 1240
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]


def find_browser() -> str:
    for c in CANDIDATES:
        if c and Path(c).exists():
            return c
    raise SystemExit("No Chrome/Edge found — install one or edit CANDIDATES in render.py")


def render(html: Path, png: Path, width: int, height: int):
    browser = find_browser()
    png = png.resolve()  # chrome resolves --screenshot against its own cwd; force absolute
    with tempfile.TemporaryDirectory() as profile:
        cmd = [
            browser, "--headless=new", "--disable-gpu", "--hide-scrollbars",
            "--force-device-scale-factor=2", f"--user-data-dir={profile}",
            f"--window-size={width},{height}",
            f"--screenshot={png}", html.resolve().as_uri(),
        ]
        subprocess.run(cmd, check=True, timeout=120,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if not png.exists():
        raise SystemExit("render failed (no PNG produced)")
    print(f"wrote {png} ({png.stat().st_size/1024:.0f} KB)")


if __name__ == "__main__":
    a = sys.argv[1:]
    html = Path(a[0]) if a else Path("LINKEDIN_IMAGE.html")
    png = Path(a[1]) if len(a) > 1 else html.with_suffix(".png")
    w = int(a[2]) if len(a) > 2 else 1200
    h = int(a[3]) if len(a) > 3 else 1240
    render(html, png, w, h)
