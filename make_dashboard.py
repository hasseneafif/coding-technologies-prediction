"""Generate a standalone interactive dashboard (dashboard.html) from the model outputs.

Self-contained: data is embedded as JSON, charts use Plotly via CDN. No server, no
Streamlit. Open dashboard.html in any browser.

    python make_dashboard.py
"""
from __future__ import annotations

import json
import pickle
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
OUTPUTS = ROOT / "outputs"


def _load():
    base = pd.read_csv(OUTPUTS / "tech_radar.csv")
    meta = json.loads((OUTPUTS / "meta.json").read_text())
    with open(OUTPUTS / "trajectories.pkl", "rb") as fh:
        traj = pickle.load(fh)
    news = news_traj = deltas = None
    if (OUTPUTS / "tech_radar_news.csv").exists():
        news = pd.read_csv(OUTPUTS / "tech_radar_news.csv").set_index("tech")
        with open(OUTPUTS / "trajectories_news.pkl", "rb") as fh:
            news_traj = pickle.load(fh)
        deltas = json.loads((OUTPUTS / "news_deltas.json").read_text(encoding="utf-8"))
    return base, meta, traj, news, news_traj, deltas


def build_data() -> dict:
    base, meta, traj, news, news_traj, deltas = _load()
    recs = []
    for _, r in base.iterrows():
        t = r["tech"]
        tj = traj.get(t, {})
        rec = {
            "tech": t, "category": r["category"],
            "used_now": round(float(r["used_now"]), 4),
            "proj_used": round(float(r["proj_used"]), 4),
            "p10": round(float(r["p10"]), 4), "p90": round(float(r["p90"]), 4),
            "growth_x": round(float(r["growth_x"]), 3),
            "P_rising": round(float(r["P_rising"]), 3),
            "desire_ratio": round(float(r["desire_ratio"]), 3),
            "trajectory": r["trajectory"],
            "future_score": round(float(r["future_score"]), 4),
            "hist_years": tj.get("hist_years", []),
            "hist_used": [None if v is None else round(v, 4) for v in tj.get("hist_used", [])],
            "fcast_years": tj.get("fcast_years", []),
            "med": [round(v, 4) for v in tj.get("med", [])],
            "lo": [round(v, 4) for v in tj.get("p10", [])],
            "hi": [round(v, 4) for v in tj.get("p90", [])],
        }
        if news is not None and t in news.index:
            nr = news.loc[t]
            ntj = news_traj.get(t, {})
            d = deltas.get(t, {}) if deltas else {}
            rec["news"] = {
                "proj_used": round(float(nr["proj_used"]), 4),
                "growth_x": round(float(nr["growth_x"]), 3),
                "P_rising": round(float(nr["P_rising"]), 3),
                "trajectory": nr["trajectory"],
                "med": [round(v, 4) for v in ntj.get("med", [])],
                "lo": [round(v, 4) for v in ntj.get("p10", [])],
                "hi": [round(v, 4) for v in ntj.get("p90", [])],
                "delta": round(float(d.get("delta", 0.0)), 4),
                "momentum": d.get("momentum"),
                "confidence": d.get("confidence"),
                "rationale": d.get("rationale", ""),
            }
        recs.append(rec)
    return {"meta": meta, "techs": recs, "has_news": news is not None}


def main():
    data = build_data()
    html = HEAD + "<script>window.DATA=" + json.dumps(data) + ";</script>\n" + BODY
    out = ROOT / "dashboard.html"
    out.write_text(html, encoding="utf-8")
    print(f"wrote {out}  ({out.stat().st_size/1024:.0f} KB, {len(data['techs'])} techs)")


HEAD = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Tech Radar 2028 - what's next in software</title>
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js" charset="utf-8"></script>
<style>
  :root{
    --bg0:#0a0e17; --bg1:#0f1320; --panel:#0c101b; --bar:#141a2b;
    --txt:#c7d0e6; --dim:#6b7694; --line:#1d2436; --line2:#161c2b;
    --cy:#7dcfff; --cy2:#7aa2f7; --grn:#9ece6a; --amb:#e0af68; --red:#f7768e; --pur:#bb9af7;
  }
  *{margin:0;padding:0;box-sizing:border-box;}
  body{background:
      radial-gradient(1200px 600px at 88% -10%, rgba(125,207,255,.10), transparent 60%),
      radial-gradient(900px 650px at -6% 110%, rgba(187,154,247,.08), transparent 55%),
      linear-gradient(160deg,var(--bg0),var(--bg1)) fixed;
    color:var(--txt);font-family:"Cascadia Code","JetBrains Mono",ui-monospace,Consolas,monospace;
    min-height:100vh;padding:26px 30px 40px;}
  a{color:var(--cy);}
  .head{display:flex;align-items:flex-end;gap:18px;flex-wrap:wrap;margin-bottom:6px;}
  h1{font-size:27px;color:#eaf1ff;font-weight:700;letter-spacing:.3px;}
  h1 .au{color:var(--cy);}
  .sub{color:var(--dim);font-size:13.5px;line-height:1.5;max-width:760px;margin-bottom:18px;}
  .toggle{margin-left:auto;display:flex;align-items:center;gap:0;border:1px solid var(--line);
    border-radius:9px;overflow:hidden;}
  .toggle button{background:transparent;color:var(--dim);border:none;padding:8px 15px;
    font-family:inherit;font-size:13px;cursor:pointer;}
  .toggle button.on{background:var(--bar);color:var(--cy);}
  .cards{display:grid;grid-template-columns:repeat(5,1fr);gap:12px;margin-bottom:18px;}
  .card{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:14px 16px;}
  .card .k{color:var(--dim);font-size:11.5px;text-transform:uppercase;letter-spacing:1px;}
  .card .v{font-size:23px;color:#eef3ff;font-weight:700;margin-top:5px;}
  .card .v small{font-size:13px;color:var(--dim);font-weight:400;}
  .grid{display:grid;grid-template-columns:1.15fr 1fr;gap:18px;align-items:start;}
  .panel{background:var(--panel);border:1px solid var(--line);border-radius:13px;overflow:hidden;}
  .ph{display:flex;align-items:center;gap:10px;padding:13px 16px;border-bottom:1px solid var(--line);
    font-size:13px;color:var(--dim);}
  .ph .dot{width:11px;height:11px;border-radius:50%;}
  .filters{display:flex;flex-wrap:wrap;gap:7px;padding:12px 16px;border-bottom:1px solid var(--line2);}
  .chip{border:1px solid var(--line);background:#0e1422;color:var(--dim);border-radius:7px;
    padding:5px 11px;font-size:12px;cursor:pointer;user-select:none;font-family:inherit;}
  .chip.on{color:#06202e;font-weight:700;}
  #search{flex:1;min-width:120px;background:#0a0f1a;border:1px solid var(--line);border-radius:7px;
    color:var(--txt);padding:6px 11px;font-family:inherit;font-size:12.5px;}
  .tablewrap{max-height:638px;overflow-y:auto;}
  table{width:100%;border-collapse:collapse;font-size:13px;}
  th{position:sticky;top:0;background:var(--bar);color:var(--dim);text-align:right;font-weight:600;
    padding:9px 12px;font-size:11px;text-transform:uppercase;letter-spacing:.6px;cursor:pointer;
    border-bottom:1px solid var(--line);white-space:nowrap;}
  th.l,td.l{text-align:left;}
  th:hover{color:var(--cy);}
  td{padding:8px 12px;text-align:right;border-bottom:1px solid var(--line2);white-space:nowrap;}
  tr{cursor:pointer;}
  tr:hover td{background:#0f1626;}
  tr.sel td{background:#11203a;}
  .nm{color:#eef3ff;font-weight:600;}
  .cat{font-size:10.5px;border:1px solid;border-radius:5px;padding:1px 6px;margin-left:8px;}
  .tg{font-weight:700;font-size:11px;padding:2px 8px;border-radius:6px;}
  .arrow{font-weight:700;}
  .detail{padding:16px;}
  .detail h2{font-size:19px;color:#fff;margin-bottom:2px;}
  .metrics{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin:14px 0;}
  .metric{background:#0a0f1a;border:1px solid var(--line2);border-radius:9px;padding:10px 12px;}
  .metric .k{color:var(--dim);font-size:10.5px;text-transform:uppercase;letter-spacing:.7px;}
  .metric .v{font-size:18px;color:#eef3ff;font-weight:700;margin-top:3px;}
  #traj{height:300px;}
  .news{background:#0a0f1a;border:1px solid var(--line2);border-left:3px solid var(--cy);
    border-radius:8px;padding:11px 13px;margin-top:6px;font-size:12.5px;color:var(--dim);line-height:1.55;}
  .news b{color:var(--cy);font-weight:600;}
  #quad{height:560px;}
  .foot{color:var(--dim);font-size:12px;margin-top:18px;line-height:1.6;}
  .legend{display:flex;flex-wrap:wrap;gap:13px;padding:11px 16px;font-size:12px;color:var(--dim);}
  .legend span{display:flex;align-items:center;gap:6px;}
  .sw{width:11px;height:11px;border-radius:3px;}
  @media(max-width:1100px){.grid{grid-template-columns:1fr;}.cards{grid-template-columns:repeat(2,1fr);}}
</style></head>
<body>
"""

BODY = """
<div class="head">
  <h1>Tech Radar <span class="au">2028</span></h1>
  <div class="toggle" id="toggle" style="display:none">
    <button data-mode="base" class="on">base model</button>
    <button data-mode="news">news-adjusted (LLM)</button>
  </div>
</div>
<div class="sub" id="sub"></div>

<div class="cards" id="cards"></div>

<div class="grid">
  <div class="panel">
    <div class="ph"><span class="dot" style="background:#ff5f56"></span>
      <span class="dot" style="background:#ffbd2e"></span>
      <span class="dot" style="background:#27c93f"></span>
      <span style="margin-left:6px">ranking - click a row to inspect a technology</span></div>
    <div class="filters" id="catf"></div>
    <div class="filters" id="trajf" style="border-bottom:1px solid var(--line)"></div>
    <div class="tablewrap"><table id="tbl"><thead></thead><tbody></tbody></table></div>
  </div>

  <div>
    <div class="panel" style="margin-bottom:18px">
      <div class="ph"><span style="color:var(--cy)">&#9670;</span> technology forecast</div>
      <div class="detail" id="detail"></div>
      <div id="traj" style="padding:0 14px 14px"></div>
    </div>
    <div class="panel">
      <div class="ph"><span style="color:var(--cy)">&#9670;</span> the radar &mdash; adoption today vs projected growth</div>
      <div class="legend" id="legend"></div>
      <div id="quad"></div>
    </div>
  </div>
</div>

<div class="foot" id="foot"></div>

<script>
const D = window.DATA, M = D.meta, T = D.techs;
const CATS = {language:["lang","#7aa2f7"],web:["web","#9ece6a"],database:["db","#e0af68"],
  cloud:["cloud","#bb9af7"],mlops:["ml","#f7768e"],tool:["tool","#7dcfff"]};
const TCOL = {Rising:"#9ece6a",Stable:"#e0af68",Declining:"#f7768e"};
const TARROW = {Rising:"\\u25B2",Stable:"\\u25AC",Declining:"\\u25BC"};
let mode = "base";
let sel = T[0].tech;
let sortKey = "future_score", sortDir = -1;
const fCats = new Set(Object.keys(CATS));
const fTraj = new Set(["Rising","Stable","Declining"]);
let search = "";

const pct = x => (x*100).toFixed(1)+"%";
function view(t){  // current-mode fields
  if(mode==="news" && t.news) return {proj:t.news.proj_used,gx:t.news.growth_x,pr:t.news.P_rising,
    tg:t.news.trajectory,med:t.news.med,lo:t.news.lo,hi:t.news.hi};
  return {proj:t.proj_used,gx:t.growth_x,pr:t.P_rising,tg:t.trajectory,med:t.med,lo:t.lo,hi:t.hi};
}
function filtered(){
  return T.filter(t=>fCats.has(t.category) && fTraj.has(view(t).tg)
    && t.tech.toLowerCase().includes(search.toLowerCase()));
}

// ---- header / cards ----
document.getElementById("sub").innerHTML =
  "A probabilistic forecast of which programming languages, frameworks, databases and tools are "+
  "rising, plateauing or fading. Stack Overflow Developer Surveys "+(M.last_survey_year-8)+"&ndash;"+
  M.last_survey_year+" + npm/GitHub signals, "+M.n_sims.toLocaleString()+" Monte Carlo simulations to "+
  M.horizon_year+". The leading indicator is the gap between what developers <i>want</i> to use and "+
  "what they use today.";

function cards(){
  const f = filtered();
  const rising = f.filter(t=>view(t).tg==="Rising").length;
  const declining = f.filter(t=>view(t).tg==="Declining").length;
  const big = f.filter(t=>t.used_now>=0.03);
  const riser = big.slice().sort((a,b)=>view(b).gx-view(a).gx)[0];
  const faller = big.slice().sort((a,b)=>view(a).gx-view(b).gx)[0];
  const top = f.slice().sort((a,b)=>view(b).proj-view(a).proj)[0];
  const c = [
    ["technologies", f.length, ""],
    ["rising", rising, "<small>/ "+declining+" declining</small>"],
    ["fastest riser", riser?riser.tech:"-", riser?"<small>"+view(riser).gx.toFixed(2)+"x</small>":""],
    ["sharpest decline", faller?faller.tech:"-", faller?"<small>"+view(faller).gx.toFixed(2)+"x</small>":""],
    ["most used "+M.horizon_year, top?top.tech:"-", top?"<small>"+pct(view(top).proj)+"</small>":""],
  ];
  document.getElementById("cards").innerHTML = c.map(x=>
    "<div class='card'><div class='k'>"+x[0]+"</div><div class='v'>"+x[1]+" "+x[2]+"</div></div>").join("");
}

// ---- filters ----
function chips(){
  document.getElementById("catf").innerHTML =
    Object.entries(CATS).map(([k,v])=>"<div class='chip "+(fCats.has(k)?"on":"")+"' data-cat='"+k+"' "+
      "style='"+(fCats.has(k)?"background:"+v[1]+";border-color:"+v[1]:"")+"'>"+v[0]+"</div>").join("")
    + "<input id='search' placeholder='search...'>";
  document.getElementById("trajf").innerHTML =
    ["Rising","Stable","Declining"].map(k=>"<div class='chip "+(fTraj.has(k)?"on":"")+"' data-traj='"+k+"' "+
      "style='"+(fTraj.has(k)?"background:"+TCOL[k]+";border-color:"+TCOL[k]:"")+"'>"+k+"</div>").join("");
  document.querySelectorAll("[data-cat]").forEach(e=>e.onclick=()=>{
    const k=e.dataset.cat; fCats.has(k)?fCats.delete(k):fCats.add(k); if(!fCats.size)fCats.add(k); redraw();});
  document.querySelectorAll("[data-traj]").forEach(e=>e.onclick=()=>{
    const k=e.dataset.traj; fTraj.has(k)?fTraj.delete(k):fTraj.add(k); if(!fTraj.size)fTraj.add(k); redraw();});
  const s=document.getElementById("search"); s.value=search;
  s.oninput=()=>{search=s.value; renderTable(); cards();};
}

// ---- table ----
const COLS = [["tech","technology","l"],["used_now","now"],["proj","'"+M.horizon_year.toString().slice(2)],
  ["gx","growth"],["pr","P(rise)"],["desire_ratio","desire"],["tg","trend","l"]];
function val(t,k){const v=view(t);
  return {tech:t.tech,used_now:t.used_now,proj:v.proj,gx:v.gx,pr:v.pr,desire_ratio:t.desire_ratio,tg:v.tg}[k];}
function renderTable(){
  const head = "<tr>"+COLS.map(c=>"<th class='"+(c[2]==="l"?"l":"")+"' data-k='"+c[0]+"'>"+c[1]+
    (sortKey===c[0]?(sortDir<0?" \\u25BE":" \\u25B4"):"")+"</th>").join("")+"</tr>";
  document.querySelector("#tbl thead").innerHTML = head;
  let rows = filtered().slice().sort((a,b)=>{
    let x=val(a,sortKey),y=val(b,sortKey);
    if(typeof x==="string")return sortDir*x.localeCompare(y);
    return sortDir*(x-y);});
  document.querySelector("#tbl tbody").innerHTML = rows.map(t=>{
    const v=view(t), cc=CATS[t.category];
    return "<tr class='"+(t.tech===sel?"sel":"")+"' data-t='"+t.tech+"'>"+
      "<td class='l'><span class='nm'>"+t.tech+"</span><span class='cat' style='color:"+cc[1]+
        ";border-color:"+cc[1]+"55'>"+cc[0]+"</span></td>"+
      "<td>"+pct(t.used_now)+"</td>"+
      "<td style='color:"+TCOL[v.tg]+"'>"+pct(v.proj)+"</td>"+
      "<td>"+v.gx.toFixed(2)+"x</td>"+
      "<td style='color:var(--dim)'>"+Math.round(v.pr*100)+"%</td>"+
      "<td>"+t.desire_ratio.toFixed(2)+"</td>"+
      "<td class='l'><span class='tg' style='color:"+TCOL[v.tg]+";background:"+TCOL[v.tg]+"1f'>"+
        TARROW[v.tg]+" "+v.tg+"</span></td></tr>";}).join("");
  document.querySelectorAll("#tbl tbody tr").forEach(r=>r.onclick=()=>{sel=r.dataset.t;renderTable();detail();traj();});
  document.querySelectorAll("#tbl th").forEach(h=>h.onclick=()=>{
    const k=h.dataset.k; if(sortKey===k)sortDir*=-1; else{sortKey=k;sortDir=(k==="tech")?1:-1;} renderTable();});
}

// ---- detail + trajectory ----
function detail(){
  const t=T.find(x=>x.tech===sel), v=view(t), cc=CATS[t.category];
  let html="<h2>"+t.tech+" <span class='cat' style='color:"+cc[1]+";border-color:"+cc[1]+
    "55;font-size:12px'>"+cc[0]+"</span></h2>";
  html+="<div class='metrics'>"+
    "<div class='metric'><div class='k'>now</div><div class='v'>"+pct(t.used_now)+"</div></div>"+
    "<div class='metric'><div class='k'>proj "+M.horizon_year+"</div><div class='v' style='color:"+
      TCOL[v.tg]+"'>"+pct(v.proj)+"</div></div>"+
    "<div class='metric'><div class='k'>growth</div><div class='v'>"+v.gx.toFixed(2)+"x</div></div>"+
    "<div class='metric'><div class='k'>P(rising)</div><div class='v'>"+Math.round(v.pr*100)+"%</div></div>"+
    "</div>";
  html+="<div style='color:var(--dim);font-size:12.5px'>desire ratio <b style='color:#eef3ff'>"+
    t.desire_ratio.toFixed(2)+"</b> (want \\u00F7 use) &middot; 80% interval "+
    pct(mode==="news"&&t.news?t.news.lo[t.news.lo.length-1]:t.lo[t.lo.length-1])+" &ndash; "+
    pct(mode==="news"&&t.news?t.news.hi[t.news.hi.length-1]:t.hi[t.hi.length-1])+"</div>";
  if(mode==="news" && t.news && Math.abs(t.news.delta)>0.0001){
    const up=t.news.delta>0;
    html+="<div class='news'><b>News layer:</b> "+(t.news.rationale||"")+
      " <br>momentum "+(t.news.momentum>0?"+":"")+t.news.momentum+
      " &middot; confidence "+t.news.confidence+
      " &middot; growth nudge <b style='color:"+(up?"#9ece6a":"#f7768e")+"'>"+
      (up?"+":"")+(t.news.delta*100).toFixed(1)+"pp/yr</b></div>";
  }
  document.getElementById("detail").innerHTML=html;
}
function traj(){
  const t=T.find(x=>x.tech===sel), v=view(t), c=CATS[t.category][1];
  const hy=t.hist_years, hu=t.hist_used.map(x=>x===null?null:x*100);
  const cy=[hy[hy.length-1]].concat(t.fcast_years);
  const med=[hu[hu.length-1]].concat(v.med.map(x=>x*100));
  const lo=[hu[hu.length-1]].concat(v.lo.map(x=>x*100));
  const hi=[hu[hu.length-1]].concat(v.hi.map(x=>x*100));
  const band={x:cy.concat(cy.slice().reverse()),y:hi.concat(lo.slice().reverse()),fill:"toself",
    fillcolor:"rgba(125,207,255,.13)",line:{width:0},hoverinfo:"skip",showlegend:false};
  const obs={x:hy,y:hu,mode:"lines+markers",line:{color:c,width:3},name:"observed",
    marker:{size:6}};
  const fc={x:cy,y:med,mode:"lines+markers",line:{color:c,width:3,dash:"dash"},name:"forecast",
    marker:{size:6}};
  Plotly.react("traj",[band,obs,fc],{template:"plotly_dark",height:300,
    paper_bgcolor:"rgba(0,0,0,0)",plot_bgcolor:"rgba(0,0,0,0)",
    margin:{l:42,r:12,t:10,b:32},font:{color:"#6b7694",family:"monospace",size:11},
    yaxis:{title:"% of developers",gridcolor:"#1d2436",zeroline:false},
    xaxis:{gridcolor:"#161c2b",dtick:2},
    legend:{orientation:"h",y:1.13,x:0,font:{size:11}}},{displayModeBar:false,responsive:true});
}

// ---- quadrant ----
function quad(){
  const f=filtered().filter(t=>t.used_now>=0.02);
  const showText = f.length<=42;
  const traces=Object.keys(CATS).map(cat=>{
    const sub=f.filter(t=>t.category===cat);
    return {x:sub.map(t=>t.used_now*100),y:sub.map(t=>view(t).gx),
      text:sub.map(t=>t.tech),name:CATS[cat][0],
      mode:showText?"markers+text":"markers",textposition:"top center",
      textfont:{size:9,color:"#8b97b8"},
      marker:{size:11,color:CATS[cat][1],line:{color:"#0a0e17",width:1}},
      hovertemplate:"<b>%{text}</b><br>now %{x:.1f}%<br>growth %{y:.2f}x<extra></extra>"};
  });
  Plotly.react("quad",traces,{template:"plotly_dark",height:560,
    paper_bgcolor:"rgba(0,0,0,0)",plot_bgcolor:"rgba(0,0,0,0)",
    margin:{l:46,r:14,t:8,b:40},font:{color:"#6b7694",family:"monospace",size:11},
    xaxis:{title:"adoption today (%)",gridcolor:"#161c2b",zeroline:false},
    yaxis:{title:"projected growth (x)",gridcolor:"#1d2436",zeroline:false},
    shapes:[{type:"line",x0:0,x1:1,xref:"paper",y0:1,y1:1,line:{color:"#3a445e",dash:"dot",width:1}}],
    showlegend:false},{displayModeBar:false,responsive:true});
  document.getElementById("quad").on("plotly_click",e=>{
    if(e.points&&e.points[0]){sel=e.points[0].text;renderTable();detail();traj();}});
  document.getElementById("legend").innerHTML=Object.values(CATS).map(v=>
    "<span><span class='sw' style='background:"+v[1]+"'></span>"+v[0]+"</span>").join("")+
    "<span style='margin-left:auto'>dotted line = no change (1.0x); above = growing</span>";
}

// ---- foot ----
document.getElementById("foot").innerHTML =
  "Model: per-tech level &times; damped momentum &times; leading indicator (want\\u00F7use), "+
  M.n_sims.toLocaleString()+" Monte Carlo paths, 80% credible intervals. "+
  (D.has_news?"News-adjusted mode applies a bounded OpenAI momentum nudge from recent headlines. ":"")+
  "Data: Stack Overflow Developer Survey (CC BY-SA), npm, GitHub. Forecasts usage trajectory, not quality or pay.";

function redraw(){chips();renderTable();cards();quad();}
function full(){chips();renderTable();cards();detail();traj();quad();}

if(D.has_news){
  document.getElementById("toggle").style.display="flex";
  document.querySelectorAll("#toggle button").forEach(b=>b.onclick=()=>{
    mode=b.dataset.mode;
    document.querySelectorAll("#toggle button").forEach(x=>x.classList.toggle("on",x===b));
    full();});
}
full();
</script>
</body></html>
"""


if __name__ == "__main__":
    main()
