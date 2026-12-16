"""MLB best ball draft companion — session-private, no automated entry."""
from pathlib import Path
import io
import numpy as np
import pandas as pd
import streamlit as st
from nuke_nav import render_nav

st.set_page_config(page_title="MLB Bestball Tool | NUKE",page_icon="⚾",layout="wide")
render_nav()
st.title("⚾ MLB Bestball Tool")
st.caption("2027 Bullpen • 12 teams • 20 rounds • 2/12 → 2/10 → 2/10 → 112-seat final")
st.caption("Decision-support heuristics, not a calibrated win-probability simulation. Team and position tags are from the Underdog export.")
BASE=Path(__file__).resolve().parents[1]/"assets"/"mlb_bestball_2027.csv"
POS=["P","IF","OF"]
S=st.session_state
for key,value in {"mlb_picks":[],"mlb_gone":[],"mlb_history":[],"mlb_pool":None,"mlb_slot":1}.items():
    if key not in S: S[key]=value

def normalize(raw):
    if {"firstName","lastName","slotName","teamName","adp","projectedPoints"}.issubset(raw.columns):
        raw=raw.assign(Name=raw.firstName.fillna("")+" "+raw.lastName.fillna("")).rename(columns={"slotName":"Pos","teamName":"Team","adp":"ADP","projectedPoints":"Points"})
    required=["Name","Pos","Team","ADP","Points"]
    if not set(required).issubset(raw.columns): raise ValueError("Upload an Underdog rankings CSV.")
    d=raw[required].copy()
    d["Name"]=d.Name.astype(str).str.strip()
    d["Pos"]=d.Pos.astype(str).str.upper().str.strip()
    d["Team"]=d.Team.fillna("").astype(str).str.strip()
    abbreviations=dict(zip(["Arizona Diamondbacks","Athletics","Atlanta Braves","Baltimore Orioles","Boston Red Sox","Chicago Cubs","Chicago White Sox","Cincinnati Reds","Cleveland Guardians","Colorado Rockies","Detroit Tigers","Houston Astros","Kansas City Royals","Los Angeles Angels","Los Angeles Dodgers","Miami Marlins","Milwaukee Brewers","Minnesota Twins","New York Mets","New York Yankees","Philadelphia Phillies","Pittsburgh Pirates","San Diego Padres","San Francisco Giants","Seattle Mariners","St. Louis Cardinals","Tampa Bay Rays","Texas Rangers","Toronto Blue Jays","Washington Nationals"],"ARI ATH ATL BAL BOS CHC CWS CIN CLE COL DET HOU KC LAA LAD MIA MIL MIN NYM NYY PHI PIT SD SF SEA STL TB TEX TOR WSH".split()))
    d.Team=d.Team.replace(abbreviations)
    d.ADP=pd.to_numeric(d.ADP,errors="coerce").where(lambda x:x>0)
    d.Points=pd.to_numeric(d.Points,errors="coerce").fillna(0).clip(lower=0)
    d=d[d.Pos.isin(POS)&d.Name.ne("")].sort_values("ADP",na_position="last")
    d["Key"]=d.Name+" | "+d.Pos
    return d.drop_duplicates("Key").reset_index(drop=True)

base=normalize(pd.read_csv(BASE))
with st.expander("Rankings & draft settings",expanded=False):
    upload=st.file_uploader("New Underdog rankings CSV",type=["csv"],key="mlb_upload")
    if st.button("Apply rankings",key="mlb_apply",disabled=upload is None):
        try:
            fresh=normalize(pd.read_csv(io.BytesIO(upload.getvalue())))
            if fresh.empty: raise ValueError("No valid player rows.")
            S.mlb_pool=fresh
            st.success("Rankings applied.")
        except Exception as e: st.error(str(e))
    if st.button("Restore Dec 16 snapshot",key="mlb_restore"):
        S.mlb_pool=None
    st.caption("New ADP is compared with the original Dec 16 snapshot. Missing teams never create stacks.")
pool=S.mlb_pool if S.mlb_pool is not None else base
original=base.set_index("Key").ADP
pool=pool.copy()
pool["Start ADP"]=pool.Key.map(original)
pool["Rise"]=pool["Start ADP"]-pool.ADP
lookup=pool.set_index("Key",drop=False)
picks=S.mlb_picks
gone=S.mlb_gone
counts={p:sum(x["Pos"]==p for x in picks) for p in POS}
tabs=st.tabs(["Draft Room","My roster","Stack board","Portfolio (session)"])
with tabs[0]:
    settings=st.columns([1,1,1,1])
    slot=settings[0].number_input("Draft slot",1,12,key="mlb_slot",disabled=bool(picks))
    targets=settings[1].selectbox("Build P–IF–OF",["7-7-6","7-6-7","8-6-6","6-7-7"],key="mlb_target")
    mode=settings[2].selectbox("Rank by",["NUKE Fit","ADP","Projection","Projection value","Rise"],key="mlb_sort")
    deep=settings[3].checkbox("Include unranked",key="mlb_deep")
    target=dict(zip(POS,map(int,targets.split("-"))))
    n=len(picks)
    rnd=min(n+1,20)
    pick=(rnd-1)*12+(slot if rnd%2 else 13-slot)
    nextpick=(rnd)*12+(slot if (rnd+1)%2 else 13-slot) if rnd<20 else 241
    need={p:max(0,target[p]-counts[p]) for p in POS}
    feasible=sum(need.values())<=20-n
    metrics=st.columns(5)
    metrics[0].metric("Your pick",f"{pick} / R{rnd}" if n<20 else "Complete")
    for j,p in enumerate(POS,1): metrics[j].metric(p,f"{counts[p]} / {target[p]}")
    metrics[4].metric("ADP CLV",f"{sum(x['Pick']-x['ADP'] for x in picks if pd.notna(x['ADP'])):+.1f}")
    if not feasible: st.warning("Selected target is no longer achievable; switch builds or prioritize minimum positional depth.")
    used={x["Key"] for x in picks}|set(gone)
    available=pool[~pool.Key.isin(used)].copy()
    if not deep: available=available[available.ADP.notna()].copy()
    hitters=pd.DataFrame([x for x in picks if x["Pos"]!="P" and x["Team"]])
    stack=hitters.Team.value_counts().to_dict() if not hitters.empty else {}
    ranked=pool[pool.ADP.notna()].copy()
    # Position-specific projected points relative to players in a nearby ADP band.
    def score(row):
        a=row.ADP if pd.notna(row.ADP) else 260
        peers=ranked[(ranked.Pos==row.Pos)&(ranked.ADP.sub(a).abs()<=30)]
        baseline=peers.Points.median() if len(peers) else ranked[ranked.Pos==row.Pos].Points.median()
        baseline=max(1,float(baseline)) if pd.notna(baseline) else 1
        value=100*(row.Points/baseline-1)
        clv=pick-a
        # ADP remains the anchor. Avoid recommending huge reaches solely from projection ratios.
        market=100-max(0,a-pick)*0.95+min(30,max(0,clv))*0.65
        pressure=need[row.Pos]/max(1,20-n)
        fit=pressure*27
        if counts[row.Pos]>=target[row.Pos]: fit-=40
        if rnd<=5 and row.Pos=="P": fit-=12
        if rnd>=6 and row.Pos=="P" and counts["P"]<max(0,round((rnd-5)*7/15)): fit+=9
        if rnd<=5 and row.Pos=="OF": fit+=5
        if feasible and need[row.Pos]==0 and sum(need.values())==20-n: fit-=100
        teammates=stack.get(row.Team,0) if row.Pos!="P" and row.Team else 0
        correlation=min(2,teammates)*4 if teammates<4 else -5
        scarcity=0
        if need[row.Pos]>0 and row.Points>0:
            future=available[(available.Pos==row.Pos)&(available.ADP>=nextpick)&(available.ADP<=nextpick+25)]
            if len(future): scarcity=float(np.clip((row.Points-future.Points.nlargest(min(3,len(future))).mean())/baseline*30,-8,10))
        adjusted=market+0.32*np.clip(value,-100,75)+fit+correlation+scarcity
        if row.Points<=0: adjusted-=25
        return pd.Series({"NUKE Fit":round(adjusted,1),"Projection value":round(value,1),"CLV":round(clv,1) if pd.notna(row.ADP) else np.nan,"Stack":teammates,"Need":need[row.Pos]})
    if not available.empty:
        available=available.join(available.apply(score,axis=1))
        sortcol={"Projection":"Points"}.get(mode,mode)
        available=available.sort_values([sortcol,"ADP"],ascending=[mode=="ADP",True],na_position="last")
    c=st.columns([2,1,1])
    search=c[0].text_input("Search player / team",key="mlb_search")
    pos=c[1].selectbox("Position",["All"]+POS,key="mlb_filter")
    show=c[2].selectbox("Rows",[30,60,120,300],key="mlb_rows")
    view=available.copy()
    if pos!="All": view=view[view.Pos==pos]
    if search: view=view[(view.Name+" "+view.Team).str.contains(search,case=False,regex=False)]
    displaycols=["Name","Pos","Team","ADP","Start ADP","Rise","Points","Projection value","CLV","Stack","Need","NUKE Fit"]
    view=view.head(show).reset_index(drop=True)
    if not view.empty:
        styled=view[displaycols].style.format({"ADP":"{:.1f}","Start ADP":"{:.1f}","Rise":"{:+.1f}","CLV":"{:+.1f}","Points":"{:.0f}","Projection value":"{:+.1f}","NUKE Fit":"{:.1f}"},na_rep="—")
        for col in ["Rise","CLV","Projection value"]:
            styled=styled.map(lambda x:"color: #20b86b; font-weight:600" if pd.notna(x) and x>0 else ("color: #e85b60" if pd.notna(x) and x<0 else ""),subset=[col])
        st.dataframe(styled,hide_index=True,use_container_width=True,height=440)
        options=view.Key.tolist()
        selected=st.selectbox("Select player",options,key="mlb_selected",format_func=lambda k:k.replace(" | "," · "))
        a,b,c=st.columns(3)
        if a.button("＋ Draft to my team",disabled=n>=20,use_container_width=True,key="mlb_draft"):
            row=lookup.loc[selected]
            picks.append({"Key":selected,"Name":row.Name,"Pos":row.Pos,"Team":row.Team,"ADP":float(row.ADP),"Points":float(row.Points),"Pick":pick})
            S.mlb_gone=[x for x in gone if x!=selected]
            S.pop("mlb_selected",None)
            st.rerun()
        if b.button("Mark opponent drafted",use_container_width=True,key="mlb_opp"):
            gone.append(selected)
            S.pop("mlb_selected",None)
            st.rerun()
        if c.button("Undo my last pick",disabled=not picks,use_container_width=True,key="mlb_undo"):
            picks.pop()
            st.rerun()
    else: st.info("No available players match the filters.")
    with st.expander("Opponent picks / draft controls"):
        restore=st.multiselect("Restore unavailable players",gone,key="mlb_restore_opp")
        if st.button("Restore selected",key="mlb_opp_restore"):
            S.mlb_gone=[x for x in gone if x not in restore]
            S.pop("mlb_restore_opp",None)
            st.rerun()
        if st.button("Clear opponent picks",key="mlb_opp_clear"):
            S.mlb_gone=[]
            S.pop("mlb_restore_opp",None)
            st.rerun()
        if st.button("Reset current draft",key="mlb_reset"):
            S.mlb_picks=[]
            S.mlb_gone=[]
            S.pop("mlb_selected",None)
            S.pop("mlb_restore_opp",None)
            st.rerun()
    st.caption("NUKE Fit combines ADP anchor, position-relative projection value, roster need, hitter correlation and next-pick scarcity. Positive CLV means you drafted later than ADP. Rise = original ADP minus new ADP. No ADP is not a projected draft price.")

with tabs[1]:
    if picks:
        roster=pd.DataFrame(picks)
        roster["CLV"]=roster.Pick-roster.ADP
        st.dataframe(roster[["Pick","Name","Pos","Team","ADP","CLV","Points"]],hide_index=True,use_container_width=True)
        st.metric("Total projected season points (not best ball score)",f"{roster.Points.sum():,.0f}")
        st.write("Build: "+"–".join(str(counts[p]) for p in POS))
        st.download_button("Export roster CSV",roster.to_csv(index=False),"mlb_roster.csv","text/csv",key="mlb_export")
        if len(picks)==20 and st.button("Save completed draft to session portfolio",key="mlb_save"):
            signature=tuple(x["Key"] for x in picks)
            if not any(tuple(x["Key"] for x in d)==signature for d in S.mlb_history):
                S.mlb_history.append([dict(x) for x in picks])
                st.success("Saved.")
            else: st.info("Already saved.")
    else: st.info("Your roster is empty.")
with tabs[2]:
    h=pool[(pool.Pos!="P")&pool.Team.ne("")&pool.ADP.notna()].copy()
    h["On roster"]=h.Key.isin([x["Key"] for x in picks])
    h["Available"]=~h.Key.isin(used)
    h["Reachable"]=h.Available & h.ADP.between(pick-24,nextpick+24)
    summary=h.groupby("Team").agg(Owned=("On roster","sum"),Available=("Available","sum"),Near_ADP=("Reachable","sum"))
    st.dataframe(summary.sort_values(["Owned","Near_ADP"],ascending=False),use_container_width=True)
    club=st.selectbox("Explore hitters",sorted(h.Team.unique()),key="mlb_club")
    st.dataframe(h[h.Team.eq(club)][["Name","Pos","ADP","Points","On roster","Available"]].sort_values("ADP"),hide_index=True,use_container_width=True)
with tabs[3]:
    history=S.mlb_history
    st.metric("Completed drafts",len(history))
    st.caption("Private to this Streamlit session. No shared portfolio or cloud persistence; export before closing.")
    if history:
        allp=pd.DataFrame([dict(x,Draft=j+1) for j,d in enumerate(history) for x in d])
        exposure=allp.groupby(["Name","Pos","Team"]).agg(Drafts=("Draft","nunique"),Avg_pick=("Pick","mean"),Avg_ADP=("ADP","mean")).reset_index()
        exposure["Exposure %"]=100*exposure.Drafts/len(history)
        exposure["CLV"]=exposure.Avg_pick-exposure.Avg_ADP
        st.dataframe(exposure.sort_values(["Exposure %","Avg_pick"],ascending=[False,True]),hide_index=True,use_container_width=True)
        from itertools import combinations
        from collections import Counter
        combos=Counter(pair for d in history for pair in combinations(sorted({x["Name"] for x in d}),2))
        if combos:
            combo=pd.DataFrame([(a,b,c,100*c/len(history)) for (a,b),c in combos.items()],columns=["Player 1","Player 2","Drafts","Combo %"])
            st.dataframe(combo.sort_values("Drafts",ascending=False).head(100),hide_index=True,use_container_width=True)
        st.download_button("Export portfolio CSV",allp.to_csv(index=False),"mlb_portfolio.csv","text/csv",key="mlb_portfolio_export")
    else: st.info("No completed drafts yet.")
