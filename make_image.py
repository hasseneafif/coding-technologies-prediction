"""Generate LINKEDIN_IMAGE.html from outputs/tech_radar.csv (terminal/ML aesthetic).

Reproducible: rows are read from the model output, not hand-typed. Then:
    python render.py LINKEDIN_IMAGE.html LINKEDIN_IMAGE.png 1200 1245
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
OUTPUTS = ROOT / "outputs"

CAT = {  # category -> (label, color)
    "language": ("lang", "#7aa2f7"), "web": ("web", "#9ece6a"),
    "database": ("db", "#e0af68"), "cloud": ("cloud", "#bb9af7"),
    "mlops": ("ml", "#f7768e"), "tool": ("tool", "#7dcfff"),
}
TRAJ = {"Rising": "#9ece6a", "Stable": "#e0af68", "Declining": "#f7768e"}
ARROW = {"Rising": "▲", "Stable": "▬", "Declining": "▼"}

N = 12


def row_html(i: int, r: pd.Series, maxproj: float) -> str:
    clab, ccol = CAT.get(r["category"], ("tech", "#7dcfff"))
    tcol = TRAJ.get(r["trajectory"], "#7dcfff")
    now, proj = r["used_now"] * 100, r["proj_used"] * 100
    width = max(6, proj / maxproj * 100)
    medal = f"m{i}" if i <= 3 else ""
    top = "top1" if i == 1 else ""
    return f"""        <div class="row {top}">
          <div class="medal {medal}">{i}</div>
          <div class="who"><span class="nm">{r['tech']}</span><span class="chipcat" style="color:{ccol};border-color:{ccol}55">{clab}</span></div>
          <div class="track"><div class="fill" style="width:{width:.0f}%;background:linear-gradient(90deg,{tcol}55,{tcol})"></div>
            <span class="traj">{now:.0f}% <span class="ar" style="color:{tcol}">▸</span> {proj:.0f}%</span></div>
          <div class="gx" style="color:{tcol}">{ARROW[r['trajectory']]} {r['growth_x']:.2f}x</div>
          <div class="pr">{r['P_rising']*100:.0f}%</div>
        </div>"""


def main():
    df = pd.read_csv(OUTPUTS / "tech_radar.csv")
    meta = json.loads((OUTPUTS / "meta.json").read_text())
    hy = meta["horizon_year"]
    ly = meta["last_survey_year"]
    fy = ly - 8 if ly else 2017

    top = df.head(N).reset_index(drop=True)
    maxproj = (top["proj_used"] * 100).max()
    rows = "\n".join(row_html(i + 1, r, maxproj) for i, r in top.iterrows())

    # a one-line callout: fastest riser & sharpest decliner among well-adopted techs
    big = df[df["used_now"] >= 0.03]
    riser = big.sort_values("growth_x", ascending=False).iloc[0]
    faller = big.sort_values("growth_x").iloc[0]
    callout = (f"{riser['tech']} climbs fastest · {faller['tech']} fades")

    html = TEMPLATE.format(rows=rows, hy=hy, fy=fy, ly=ly, nsims=f"{meta['n_sims']:,}",
                           ntech=meta["n_techs"], callout=callout)
    out = ROOT / "LINKEDIN_IMAGE.html"
    out.write_text(html, encoding="utf-8")
    print(f"wrote {out}")


TEMPLATE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><style>
  :root{{
    --bg0:#0a0e17; --bg1:#0f1320; --win:#0c101b; --winbar:#141a2b;
    --txt:#c7d0e6; --dim:#6b7694; --line:#1d2436;
    --cy:#7dcfff; --cy2:#7aa2f7; --grn:#9ece6a; --pur:#bb9af7;
  }}
  *{{margin:0;padding:0;box-sizing:border-box;}}
  html,body{{width:1200px;height:1245px;}}
  body{{
    background:
      radial-gradient(1100px 560px at 86% -12%, rgba(125,207,255,.16), transparent 60%),
      radial-gradient(900px 650px at -6% 112%, rgba(187,154,247,.12), transparent 55%),
      linear-gradient(160deg,var(--bg0),var(--bg1));
    font-family:"Cascadia Code","JetBrains Mono",Consolas,"Courier New",monospace;
    display:flex;align-items:center;justify-content:center;color:var(--txt);
  }}
  .frame{{width:1090px;}}
  .kicker{{display:flex;align-items:baseline;gap:16px;margin:0 4px 18px;}}
  .kicker h1{{font-size:31px;font-weight:700;color:#eaf1ff;letter-spacing:.3px;}}
  .kicker h1 .au{{color:var(--cy);}}
  .kicker .sub{{margin-left:auto;font-size:15px;color:var(--dim);}}
  .window{{background:var(--win);border:1px solid #20283c;border-radius:14px;overflow:hidden;
    box-shadow:0 40px 90px -30px rgba(0,0,0,.85), 0 0 0 1px rgba(125,207,255,.06);}}
  .titlebar{{background:var(--winbar);display:flex;align-items:center;gap:8px;
    padding:14px 18px;border-bottom:1px solid var(--line);}}
  .tl{{width:13px;height:13px;border-radius:50%;}}
  .r{{background:#ff5f56;}} .y{{background:#ffbd2e;}} .g{{background:#27c93f;}}
  .titlebar .name{{margin-left:14px;font-size:15px;color:var(--dim);}}
  .titlebar .badge{{margin-left:auto;font-size:13px;color:var(--cy);
    border:1px solid rgba(125,207,255,.4);border-radius:20px;padding:3px 12px;}}
  .body{{padding:24px 30px 26px;font-size:16px;line-height:1.6;}}
  .prompt .c{{color:var(--grn);}} .prompt .arg{{color:var(--cy);}}
  .log{{color:var(--dim);font-size:14.5px;}}
  .log .hl{{color:var(--cy);}} .log .ok{{color:var(--grn);}}
  .rule{{height:1px;background:linear-gradient(90deg,var(--cy),transparent);margin:15px 0 12px;opacity:.5;}}
  .thead{{display:grid;grid-template-columns:54px 1fr 340px 118px 78px;
    color:var(--dim);font-size:12.5px;letter-spacing:1.3px;text-transform:uppercase;
    padding:0 4px 9px;border-bottom:1px solid var(--line);}}
  .thead .num{{text-align:right;}}
  .row{{display:grid;grid-template-columns:54px 1fr 340px 118px 78px;align-items:center;
    padding:8px 4px;border-bottom:1px dashed #161c2b;}}
  .row:last-child{{border-bottom:none;}}
  .medal{{width:29px;height:29px;border-radius:50%;display:flex;align-items:center;justify-content:center;
    font-size:13px;font-weight:700;background:#121828;border:1px solid #232c42;color:var(--dim);}}
  .m1{{background:linear-gradient(145deg,#aee2ff,#7dcfff);color:#06202e;box-shadow:0 0 16px rgba(125,207,255,.45);}}
  .m2{{background:linear-gradient(145deg,#c3ccff,#7aa2f7);color:#0a1430;}}
  .m3{{background:linear-gradient(145deg,#d8c4ff,#bb9af7);color:#1a0f30;}}
  .who{{display:flex;align-items:center;gap:11px;}}
  .who .nm{{color:#eef3ff;font-weight:600;font-size:17.5px;}}
  .chipcat{{font-size:11.5px;border:1px solid;border-radius:6px;padding:1px 7px;letter-spacing:.5px;}}
  .track{{position:relative;height:24px;background:#0a0f1a;border:1px solid #1c2336;border-radius:7px;overflow:hidden;}}
  .fill{{height:100%;border-radius:7px;}}
  .traj{{position:absolute;left:11px;top:0;height:24px;display:flex;align-items:center;
    font-size:13.5px;color:#dce5fb;text-shadow:0 1px 2px #000;}}
  .traj .ar{{margin:0 5px;font-weight:700;}}
  .gx{{text-align:right;font-weight:700;font-size:16px;}}
  .pr{{text-align:right;color:var(--dim);font-size:15px;}}
  .top1 .nm{{color:#fff;}}
  .foot{{display:flex;align-items:center;gap:10px;margin-top:18px;color:var(--dim);font-size:14px;flex-wrap:wrap;}}
  .chip{{border:1px solid #232c42;border-radius:8px;padding:4px 11px;color:#aab6d4;background:#0e1422;}}
  .foot .sp{{margin-left:auto;color:var(--cy);}}
</style></head>
<body><div class="frame">
  <div class="kicker">
    <h1>Tech Radar — what's <span class="au">next</span> in software</h1>
    <span class="sub">forecast to {hy}</span>
  </div>
  <div class="window">
    <div class="titlebar">
      <span class="tl r"></span><span class="tl y"></span><span class="tl g"></span>
      <span class="name">montecarlo.py — tech-radar — python</span>
      <span class="badge">◆ adoption forecast</span>
    </div>
    <div class="body">
      <div class="prompt"><span class="c">❯</span> python -m src.simulate.montecarlo <span class="arg">20000</span></div>
      <div class="log">loaded Stack Overflow surveys <span class="hl">{fy}–{ly}</span> · {ntech} technologies · + npm / GitHub signals</div>
      <div class="log">per tech: level × momentum × desire ratio (want ÷ use) · damped trend</div>
      <div class="log"><span class="ok">✓</span> {nsims} Monte Carlo paths simulated · 80% credible intervals</div>
      <div class="rule"></div>
      <div class="thead">
        <div>#</div><div>Technology</div><div>adoption today &nbsp;▸&nbsp; {hy}</div><div class="num">growth</div><div class="num">P(rise)</div>
      </div>
{rows}
      <div class="foot">
        <span class="chip">10 yrs of survey data</span>
        <span class="chip">leading indicator: want ÷ use</span>
        <span class="chip">Monte Carlo ×20k</span>
        <span class="sp">{callout}</span>
      </div>
    </div>
  </div>
</div></body></html>"""


if __name__ == "__main__":
    main()
