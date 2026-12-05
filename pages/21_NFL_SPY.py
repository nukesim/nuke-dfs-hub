import streamlit as st
import pandas as pd
import numpy as np
import hashlib
from datetime import date, timedelta
from default_slate import load_default_slate
from nuke_sim import prepare_slate
from nuke_availability import availability_status
from nuke_field import projection_free_player_ownership
from nuke_football_v21 import simulate_player_matrix_v21
from nuke_spy import build, check, RULES
from dk_export import build_lineup_only_csv, lineup_to_dk_slots, ANALYSIS_ROSTER_HEADERS
from nuke_nav import render_nav

st.set_page_config(page_title="NFL SPY Builder",page_icon="🎯",layout="wide")
render_nav()
st.title("🎯 NFL SPY Builder")
st.caption("DraftKings Classic · $100 single entry · nine-rule construction research")
upload=st.file_uploader("Optional: replace the shared NFL salary CSV",type="csv",key="spy_salary")
try:
    raw=pd.read_csv(upload) if upload is not None else load_default_slate()
    dates=pd.to_datetime(raw["Game Info"].astype(str).str.extract(r"(\d{2}/\d{2}/\d{4})")[0],format="%m/%d/%Y",errors="coerce")
    if dates.isna().any() or dates.nunique()!=1:
        st.error("Expected a single-day NFL main slate."); st.stop()
    slate_date=dates.iloc[0].date()
    today=date.today()
    sunday=today+timedelta(days=(6-today.weekday())%7)
    if slate_date!=sunday:
        st.warning(f"Loaded slate is {slate_date}; upcoming Sunday is {sunday}. Verify the slate before using it.")
        if not st.checkbox("Use this date intentionally",key=f"spy_confirm_{slate_date}"): st.stop()
    p=prepare_slate(raw,site="DK")
    p,_=availability_status(p)
    p=p[~p["Auto Exclude"]].reset_index(drop=True)
    if p.empty or p.ID.duplicated().any() or p.ID.eq("").any():
        raise ValueError("Player IDs must be present and unique.")
except Exception as e:
    st.error(str(e)); st.stop()

@st.cache_data(ttl=900,show_spinner="Preparing player estimates…")
def estimates(p):
    own=projection_free_player_ownership(p)["Field Ownership %"].to_numpy(float)
    matrix=simulate_player_matrix_v21(p,n_sims=500,seed=26,site="DK")
    return own,matrix.mean(axis=0),np.percentile(matrix,95,axis=0)

p["Own"],p["Proj"],p["Ceil"]=estimates(p)
st.caption(f"Slate: {slate_date} · {len(p)} available players · NUKE modeled ownership and simulated points, not verified contest-specific forecasts.")
with st.expander("Player projections / ownership overrides"):
    st.caption("Optional full or partial CSV: ID, Proj, Own (percentage points, e.g. 8.5). All other values remain modeled.")
    override=st.file_uploader("Projection / ownership CSV",type="csv",key="spy_override")
    if override is not None:
        try:
            o=pd.read_csv(override,dtype={"ID":str})
            if not {"ID","Proj","Own"}.issubset(o.columns) or o.ID.duplicated().any(): raise ValueError("Expected unique ID, Proj, Own columns.")
            if not set(o.ID).issubset(set(p.ID)): raise ValueError("Override contains unknown IDs.")
            for col in ["Proj","Own"]:
                o[col]=pd.to_numeric(o[col],errors="raise")
                if not np.isfinite(o[col]).all() or (col=="Own" and not o[col].between(0,100).all()): raise ValueError("Invalid estimates.")
            for col in ["Proj","Own"]:
                p[col]=p.ID.map(o.set_index("ID")[col]).fillna(p[col])
            st.success(f"Applied {len(o)} player overrides.")
        except Exception as e:
            st.error(str(e)); st.stop()
    st.dataframe(p[["Name","Position","Team","Salary","Proj","Own"]],hide_index=True,use_container_width=True)
st.subheader("1 · Choose a quarterback")
qs=p.index[(p.Position=="QB")&(p.Own<10)&p.auto_qb_eligible].tolist()
if not qs:
    st.warning("No eligible QB under 10% ownership."); st.stop()
qs=sorted(qs,key=lambda i:-p.at[i,"Proj"])
def label(i):
    x=p.iloc[i]
    return f"{x.Name} · {x.Team} · ${x.Salary:,} · {x.Proj:.1f} pts · {x.Own:.1f}%"
signature=hashlib.sha256(p[["ID","Proj","Own","Ceil","Salary","Game"]].to_csv(index=False).encode()).hexdigest()[:16]
q=st.selectbox("Quarterback",qs,format_func=label,key=f"spy_q_{signature}")
with st.expander("Optional player locks and fades"):
    options=p.index[p.Position.ne("QB")].tolist()
    locks=st.multiselect("Lock players",options,format_func=label,key=f"spy_lock_{signature}")
    fades=st.multiselect("Exclude players",options,format_func=label,key=f"spy_fade_{signature}")
c1,c2=st.columns([1,2])
count=c1.radio("Candidate lineups",[10,20,40],index=1,horizontal=True)
if c2.button("Refresh candidates",use_container_width=True):
    st.session_state["spy_seed"]=st.session_state.get("spy_seed",26)+1
seed=st.session_state.get("spy_seed",26)
@st.cache_data(max_entries=32,show_spinner=False)
def cached_build(p,q,count,locks,fades,seed):
    return build(p,q,count,locks,fades,seed)
st.subheader("2 · Review rule fit")
with st.spinner("Finding verified lineups…"):
    lineups,note=cached_build(p,q,count,tuple(locks),tuple(fades),seed)
if note: st.warning(note)
if not lineups:
    st.info("No verified candidates found. Change quarterback or player constraints."); st.stop()
rows=[]
for ids in lineups:
    x=p.iloc[list(ids)]
    legal,passed=check(p,q,ids)
    if not legal or not all(passed): continue
    rows.append({"Fit":100,"Projection":x.Proj.sum(),"Salary":int(x.Salary.sum()),"Ownership %":x.Own.sum(),"_indices":ids})
out=pd.DataFrame(rows)
if out.empty: st.stop()
out=out.sort_values("Projection",ascending=False).reset_index(drop=True)
st.caption(f"{len(out)} of {count} requested candidates · 9/9 rules required · fit is not a probability of winning.")
view=out.drop(columns="_indices").round(2)
slots=pd.DataFrame([lineup_to_dk_slots(p,x) for x in out._indices],columns=ANALYSIS_ROSTER_HEADERS)
st.dataframe(pd.concat([view,slots],axis=1),hide_index=True,use_container_width=True)
selected=st.selectbox("Inspect candidate",list(out.index),format_func=lambda i:f"#{i+1} · {out.at[i,'Projection']:.1f} pts · ${out.at[i,'Salary']:,}")
ids=out.at[selected,"_indices"]
st.dataframe(p.iloc[list(ids)][["Position","Name","Team","Salary","Proj","Own"]],hide_index=True,use_container_width=True)
with st.expander("Nine-rule audit",expanded=True):
    for rule,passed in zip(RULES,check(p,q,ids)[1]): st.write(("✅ " if passed else "❌ ")+rule)
st.download_button("Export selected candidate CSV",build_lineup_only_csv(p,out.iloc[[selected]]),"spy_candidate.csv","text/csv")
st.caption("Estimates and rule compliance do not establish an edge or guarantee a payout.")
