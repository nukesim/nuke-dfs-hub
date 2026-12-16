"""2027 MLB Bestball draft lab — compact PGA-style dashboard."""
from pathlib import Path
import csv
import json
import math
import streamlit as st
import streamlit.components.v1 as components
from nuke_nav import render_nav

st.set_page_config(page_title="MLB Bestball Tool | NUKE", page_icon="⚾", layout="wide", initial_sidebar_state="collapsed")
render_nav()
st.markdown("""
<style>
[data-testid="stMainBlockContainer"], .main .block-container {
    max-width:none!important; padding:3.1rem .45rem .2rem!important;
}
iframe[title="streamlit.components.v1.html"], [data-testid="stIFrame"] iframe {
    width:100%!important; height:calc(100vh - 3.8rem)!important;
    height:calc(100dvh - 3.8rem)!important; min-height:420px; border:0;
}
</style>
""", unsafe_allow_html=True)
root=Path(__file__).resolve().parents[1]/"assets"
def number(x):
    try:
        v=float(x)
        return v if math.isfinite(v) else None
    except (ValueError,TypeError):
        return None
try:
    players=[]
    seen=set()
    with (root/"mlb_bestball_2027.csv").open(encoding="utf-8-sig",newline="") as f:
        for row in csv.DictReader(f):
            name=row["Name"].strip()
            pos=row["Pos"].strip().upper()
            key=name+" | "+pos
            if not name or pos not in ("P","IF","OF") or key in seen:
                continue
            seen.add(key)
            a=number(row["ADP"])
            players.append(dict(key=key,name=name,pos=pos,team=row["Team"].strip(),
                adp=a if a is not None and a>0 else None,pts=max(0,number(row["Points"]) or 0)))
    html=(root/"mlb_bestball_2027.html").read_text(encoding="utf-8")
    marker="/*NUKE_MLB_DATA*/ []"
    if not players or marker not in html:
        raise ValueError("Missing MLB dashboard data or marker.")
    payload=json.dumps(players,ensure_ascii=True,allow_nan=False).replace("<","\\u003c")
    components.html(html.replace(marker,payload,1),height=900,scrolling=True)
except (OSError,ValueError,KeyError) as e:
    st.error("MLB Bestball dashboard could not load its rankings or assets.")
    st.caption(str(e))
