import streamlit as st
import pandas as pd
import numpy as np
import hashlib
from html import escape
from time import perf_counter
from zoneinfo import ZoneInfo
from datetime import datetime
from datetime import date, timedelta
from default_slate import load_default_slate
from nuke_sim import prepare_slate
from nuke_availability import availability_status
from nuke_spy_context import load_context, apply_context, recalculate, key as context_key
from nuke_odds import load_current_odds
from nuke_spy_news import annotate, fetch_injuries, starter_options, YELLOW, name_key
from nuke_spy import build, check, masks, RULES
from nuke_spy_rating import rate, reference, WEIGHTS
from nuke_spy_reference import read_reference, blend_reference
from nuke_spy_qb_calibration import calibrate_qb_ownership
from dk_export import build_lineup_only_csv, lineup_to_dk_slots, ANALYSIS_ROSTER_HEADERS
from nuke_nav import render_nav

# Keep this slate's overrides and estimator together in the page, avoiding
# imports of new symbols from potentially cached Streamlit modules.
SPY_GAME_DAY_OUT={"2026-12-13":{("DET","jahmyrgibbs"),("CHI","dandreswift"),("CAR","darrenwaller")}}
SPY_RB1={"2026-12-13":{("DET","sionevaki"):14.0,("CHI","kylemonangai"):17.0}}

def _estimate_spy_local(p, raw, slate_date=None):
    hist = raw.assign(ID=raw.ID.astype(str)).set_index('ID')['AvgPointsPerGame'] if 'AvgPointsPerGame' in raw else pd.Series(dtype=float)
    h = pd.to_numeric(p.ID.map(hist), errors='coerce').fillna(0).clip(lower=0).to_numpy(float)
    sal = p.Salary.to_numpy(float)
    pos = p.Position.to_numpy()
    rb1=SPY_RB1.get(str(slate_date),{})
    floors=np.array([rb1.get((str(t).upper(),name_key(n)),0.) if k=='RB' else 0. for t,n,k in zip(p.Team,p.Name,pos)],dtype=float)
    # Lead-back override outranks salary, including a higher-priced backup.
    role_salary=p.Salary.astype(float).where(floors==0,p.Salary.max()+1)
    rank=role_salary.groupby([p.Team,p.Position]).rank(method='first',ascending=False).to_numpy(float)
    prior = np.select([pos=='QB',pos=='RB',pos=='WR',pos=='TE'], [11+sal*.0015, 3+sal*.0019, 2+sal*.00185, 1+sal*.0019], default=4+sal*.001)
    role = np.select([pos=='QB',pos=='RB',pos=='WR',pos=='TE'], [np.where(rank==1,1,.12),np.select([rank==1,rank==2,rank==3],[1,.65,.32],default=.12),np.select([rank==1,rank==2,rank==3],[1,.9,.65],default=.22),np.select([rank==1,rank==2],[1,.55],default=.15)],default=1.)
    proj = np.where(h>0,.65*h+.35*prior*role,prior*role*.65)
    proj = np.where((pos=='QB')&(rank==1),.25*h+.75*prior,proj)
    # Workload changes make season averages stale; floors are explicit modeled
    # full-role assumptions, not imported projections or guaranteed outcomes.
    proj=np.maximum(proj,floors)
    ceil=proj+np.select([pos=='QB',pos=='RB',pos=='WR',pos=='TE'],[9,8,9,7],default=6)*np.sqrt(np.clip(role,.1,1))
    own=np.zeros(len(p))
    for k,slots in {'QB':1,'RB':2.35,'WR':3.5,'TE':1.15,'DST':1}.items():
        ix=np.flatnonzero(pos==k)
        if not len(ix): continue
        value=proj[ix]/(sal[ix]/1000)
        z=lambda a:(a-a.mean())/max(a.std(),.1)
        w=np.exp(np.clip(.50*z(proj[ix])+.18*z(value)+.18*z(sal[ix]),-9,9))*role[ix]**1.2
        if k=='QB': w=np.where(rank[ix]==1,w,0)
        target=slots*100
        for _ in range(len(ix)):
            free=(w>0)&(own[ix]==0)
            if not free.any(): break
            new=w[free]/w[free].sum()*target
            if (new>95).any():
                j=ix[free][new>95]; own[j]=95; target-=95*len(j)
            else:
                own[ix[free]]=new; break
    return own,proj,ceil

st.set_page_config(page_title="NFL SPY Builder",page_icon="🎯",layout="wide")
render_nav()
st.markdown("""
<style>
.spy-head{border:1px solid #30394b;border-radius:14px;background:#101722;color:#edf2fa;padding:18px 20px;margin-bottom:14px;}
.spy-kicker{font-size:11px;letter-spacing:2px;font-weight:800;color:#a3b1c8}
.spy-title{font-size:30px;font-weight:850;letter-spacing:-1px;margin:3px 0}
.spy-sub{font-size:13px;color:#a3b1c8}
.spy-card{background:#101722;color:#edf2fa;border:1px solid #354157;border-radius:12px;overflow:hidden;font-variant-numeric:tabular-nums;margin-bottom:6px;}
.spy-card-top{padding:8px 10px;display:flex;justify-content:space-between;align-items:center;gap:8px;border-bottom:1px solid #2c3648}
.spy-rank{font-size:14px;font-weight:800;line-height:1.2;min-width:0;overflow-wrap:anywhere}
.spy-fit{font-size:10px;font-weight:700;color:#86e7b3;white-space:nowrap}
.spy-scoreline{display:flex;align-items:baseline;gap:7px;padding:7px 10px;background:#182337;border-bottom:1px solid #354157;line-height:1.2}
.spy-scoreline .spy-score{font-size:23px;font-weight:850;letter-spacing:-.6px}
.spy-scoreline .spy-score-label{font-size:10px;color:#a9b8cb}
.spy-grade{margin-left:auto;font-size:21px;font-weight:850;white-space:nowrap}
.spy-pctl{font-size:11px;color:#b8c5d8;white-space:nowrap}
.spy-breakdown{padding:6px 10px 7px;border-bottom:1px solid #354157;background:#111a28}
.spy-stat-row{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:4px}
.spy-stat-row+.spy-stat-row{margin-top:6px;padding-top:6px;border-top:1px solid #2c3648}
.spy-stat{min-width:0;white-space:nowrap;line-height:1.15}
.spy-stat:not(:first-child){text-align:center}
.spy-stat .spy-stat-label{display:block;font-size:10px;font-weight:650;color:#a9b8cb;margin-bottom:3px}
.spy-stat .spy-stat-value{display:block;font-size:15px;font-weight:800;letter-spacing:-.3px;color:var(--tone,#edf2fa)}
.spy-riskline{display:flex;flex-wrap:wrap;gap:7px;line-height:1.2;margin-top:6px;font-size:10px;font-weight:700}
.spy-scale{font-size:11px;color:inherit;line-height:1.4;margin:3px 0 8px}
.spy-scale strong{font-weight:750}
.spy-row{display:grid;grid-template-columns:32px minmax(0,1fr) 52px 37px 40px;align-items:center;gap:5px;padding:5px 10px;border-bottom:1px solid #283244;font-size:12px}
.spy-row:last-child{border-bottom:0}.spy-row.spy-stack{background:#172c35;border-left:3px solid #4fbda8;padding-left:7px}.spy-row.spy-back{background:#26243a;border-left:3px solid #ad9beb;padding-left:7px}
.spy-colhead{font-size:9px;text-transform:uppercase;color:#9eafc4;background:#101722;padding-top:5px;padding-bottom:5px}
.spy-pos{font-weight:800;color:#aab9cf;font-size:11px}.spy-player{font-weight:700;overflow-wrap:anywhere;line-height:1.2}
.spy-player small{display:block;font-size:10px;color:#a3b1c8;font-weight:500;margin-top:2px}.spy-num{text-align:right;white-space:nowrap}.spy-low{color:#f1c779}
.spy-foot{padding:6px 10px;font-size:11px;color:#a9b8cb;display:flex;justify-content:space-between;gap:5px;background:#151f2e;}
.spy-legend{font-size:12px;color:inherit;margin:8px 0 13px;}
@media(max-width:1150px){.spy-row{grid-template-columns:26px minmax(0,1fr) 46px 32px 34px;gap:3px;padding-right:7px;font-size:11px}.spy-stat .spy-stat-value{font-size:13px}.spy-stat .spy-stat-label{font-size:9px}}
</style>
<div class="spy-head"><div class="spy-kicker">NUKE / NFL / DRAFTKINGS</div><div class="spy-title">SPY Builder</div><div class="spy-sub">Select a quarterback. Compare rule-compliant lineups. Choose one.</div></div>
""",unsafe_allow_html=True)
with st.sidebar.expander("SPY · data settings"):
    upload=st.file_uploader("Optional salary CSV",type="csv",key="spy_salary")
try:
    raw=pd.read_csv(upload) if upload is not None else load_default_slate()
    dates=pd.to_datetime(raw["Game Info"].astype(str).str.extract(r"(\d{2}/\d{2}/\d{4})")[0],format="%m/%d/%Y",errors="coerce")
    if dates.isna().any() or dates.nunique()!=1:
        st.error("Expected a single-day NFL main slate."); st.stop()
    slate_date=dates.iloc[0].date()
    today=datetime.now(ZoneInfo('America/Chicago')).date()
    sunday=today+timedelta(days=(6-today.weekday())%7)
    if slate_date!=sunday:
        st.warning(f"Loaded slate is {slate_date}; upcoming Sunday is {sunday}. Verify the slate before using it.")
        if not st.checkbox("Use this date intentionally",key=f"spy_confirm_{slate_date}"): st.stop()
    p=prepare_slate(raw,site="DK")
    p,_=availability_status(p)
    @st.cache_data(ttl=300,show_spinner=False)
    def live_news():
        return fetch_injuries()
    with st.sidebar.expander("SPY · injuries / starting QBs",expanded=True):
        if st.button("Refresh injury news",key="spy_news_refresh",use_container_width=True):
            live_news.clear()
        live,news_note=live_news()
        st.caption(news_note)
        exclude_doubtful=st.checkbox("Exclude doubtful players",value=True,key="spy_exclude_doubtful")
        p,depth=annotate(p,slate_date,live)
        forced_out=SPY_GAME_DAY_OUT.get(str(slate_date),set())
        if forced_out:
            mask=pd.Series([(str(t).upper(),name_key(n)) in forced_out for t,n in zip(p.Team,p.Name)],index=p.index,dtype=bool)
            p.loc[mask,'SPY Status']='OUT'
            p.loc[mask,'SPY Source']='User game-day override (Dec 13)'
            p.loc[mask,'SPY Excluded']=True
        if not depth:
            st.warning("No dated QB depth chart for this slate. Review starting QBs manually.")
        removed=p[p["SPY Excluded"] | (p["SPY Status"].eq("DOUBTFUL") & exclude_doubtful)]
        p=p.drop(index=removed.index).reset_index(drop=True)
        if len(removed):
            st.caption(f"{len(removed)} unavailable/doubtful players removed.")
        with st.popover("Review excluded players",use_container_width=True):
            st.dataframe(removed[["Name","Team","Position","SPY Status","SPY Source"]],hide_index=True)
        qb_ids=[]
        qb_options=starter_options(p,depth)
        if depth and str(slate_date)=="2027-01-03":
            st.caption("PIT: Drew Allar named starter, Will Howard backup (Steelers report Dec 30). NYG: Winston expected starter. Other teams use salary order unless a dated depth chart is available.")
            st.markdown("[PIT starter report](https://www.steelers.com/news/week-17-injury-report-titans) · [NYG starter report](https://www.nfl.com/news/nfl-fantasy-2026-start-em-sit-em-quarterbacks-for-week-17)")
        with st.popover("Review / change starting QBs",use_container_width=True):
            st.caption("One assumed starter per team. Questionable QBs are not confirmed inactive. Salary-order fallback is unverified.")
            for team,ids in qb_options.items():
                default=0
                if str(slate_date)=="2026-12-06" and team=="ATL" and p.at[ids[0],"SPY Status"] in YELLOW:
                    default=next((j for j,i in enumerate(ids) if name_key(p.at[i,"Name"])=="andydalton"),0)
                # Key includes the available options and default, so an inactive
                # selection cannot persist after a refresh changes the roster.
                token=hashlib.sha1(str((str(slate_date),team,tuple(p.at[i,"ID"] for i in ids),default)).encode()).hexdigest()[:12]
                i=st.selectbox(team,ids,index=default,format_func=lambda i:f"{p.at[i,'Name']} · {p.at[i,'SPY Status'] or 'no designation'}",key=f"spy_starter_{token}")
                qb_ids.append(i)
        if str(slate_date)=="2026-12-06" and any(name_key(p.at[i,"Name"])=="andydalton" for i in qb_ids):
            st.caption("ATL: Andy Dalton assumed starter; Penix officially questionable in the weekly report. Switch scenario if needed.")
        p=p[p.Position.ne("QB") | p.index.isin(qb_ids)].reset_index(drop=True)
    if p.empty or p.ID.duplicated().any() or p.ID.eq("").any():
        raise ValueError("Player IDs must be present and unique.")
except Exception as e:
    st.error(str(e)); st.stop()

@st.cache_data(ttl=900,show_spinner=False)
def estimates(p,raw,slate_date):
    return _estimate_spy_local(p,raw,slate_date)

p["Own"],p["Proj"],p["Ceil"]=estimates(p,raw,slate_date)
p,qb_calibrated=calibrate_qb_ownership(p,slate_date)
if str(slate_date)=="2027-01-03" and not qb_calibrated:
    st.warning("The early-week QB calibration is no longer applicable to the available starters. Review the QB pool or upload an updated reference.")
if str(slate_date) in SPY_RB1:
    expected=SPY_RB1[str(slate_date)]
    available={(str(t).upper(),name_key(n)) for t,n in zip(p.Team,p.Name)}
    st.caption("Dec 13 user game-day override: Gibbs, Swift and Waller OUT; Vaki and Monangai modeled as RB1 with updated points, ceiling and ownership. Imported projections still take precedence.")
    if set(expected)-available:
        st.warning("A designated replacement RB is absent from the available pool; review injury status and salary data.")
with st.expander("Vegas & Weather · game environment",expanded=True):
    st.caption("Opening vs latest available total · rainfall expected during game · kickoff wind / gusts. Click any column to sort.")
    use_context=st.toggle("Apply market / weather to modeled projections",value=True,key="spy_apply_context")
    with st.popover("Update context / sources"):
        context_upload=st.file_uploader("Optional updated game context CSV",type="csv",key="spy_context_csv")
        if str(slate_date) == "2027-01-03":
            st.caption("Jan 3: MySportsWeather opening lines and kickoff wind, gusts and rain probability; DraftKings current totals via CLEATZ Dec 31 5:26 PM ET. KrashBoard Dec 30 8:52 AM ET game-window amounts where supported. Atlanta, Dallas and Arizona show outdoor forecasts if roofs open; roof positions unconfirmed. Early forecast, recheck before lock.")
        elif str(slate_date) == "2026-12-27":
            st.caption("Dec 27: MySportsWeather opening totals and Sunday kickoff wind/gusts and rain probability; latest matching NUKE consensus current totals; KrashBoard Dec 27 9:33 AM ET game-window rainfall. Atlanta fields show outdoor conditions if the roof opens; roof position is unconfirmed. Weather checked at 17:17 UTC. Light rain is possible in Baltimore, Pittsburgh and Miami; no automatic passing weather penalty.")
        elif str(slate_date) == "2026-12-20":
            st.caption("Week 15 (Dec 20): MySportsWeather opening totals and Sunday kickoff forecasts; latest matching NUKE consensus current totals; KrashBoard Dec 19 11:23 PM ET game-window precipitation estimates. Houston and Arizona weather is the outside forecast if the roof opens. Roof status is unconfirmed.")
        elif str(slate_date) == "2026-12-13":
            st.caption("Week 14 (Dec 13): MySportsWeather opening totals and Sunday kickoff forecasts; NUKE consensus current totals; KrashBoard Dec 10 9:07 AM ET game-window rain estimates.")
        else:
            st.caption("Dated game context (when available); latest matching NUKE consensus current totals.")
        st.caption("Opening and current may differ by book. Rainfall is a forecast, not an observation. Weather does not refresh automatically.")
        st.markdown("[MySportsWeather](https://mysportsweather.com/nfl) · [KrashBoard](https://www.krashboard.app/nfl/weather-report) · [CLEATZ](https://cleatz.com/nfl/weather-report/)")
        st.caption("Passing weather inputs are manually selected research assumptions; rain probability alone does not imply heavy rain.")
    try:
        context=load_context(p,slate_date,load_current_odds(),pd.read_csv(context_upload) if context_upload else None)
        if context.empty: st.info("No game context available.")
        else:
            with st.popover("Edit weather / total assumptions"):
                edited=st.data_editor(context[["Game","Opening","Current","Pass weather %"]],hide_index=True,disabled=["Game"],key=f"spy_context_edit_{hashlib.sha1(context.to_csv(index=False).encode()).hexdigest()[:12]}",use_container_width=True)
                for col in ["Opening","Current","Pass weather %"]: context[col]=edited[col].to_numpy()
                context=recalculate(context)
            view=context.sort_values("Move",na_position="last").copy()
            view["Game"]=view.Game.str.replace("@"," @ ",regex=False)
            view["Wind / gust"]=view.apply(lambda x: "Indoor" if x.Venue=="Dome" else ("—" if pd.isna(x["Wind mph"]) else f'{x["Wind mph"]:.0f}'+(f' / {x["Gust mph"]:.0f}' if pd.notna(x["Gust mph"]) else "")),axis=1)
            view["Weather"]=view.Weather.fillna("Unknown")
            show=["Game","Opening","Current","Move","Move %","Rain in","Rain %","Wind / gust","Weather","Risk","Pass adj %"]
            def move_color(v):
                if pd.isna(v): return ""
                return "color: #ff8b91; font-weight: 750" if v<0 else "color: #72e8a7; font-weight: 750" if v>0 else "color: #a9b8cb"
            def risk_color(v):
                return "color: "+{"High":"#ff8b91","Moderate":"#ffb36b","Minor":"#f2d66b","Low":"#72e8a7","Unknown":"#a9b8cb"}.get(v,"#a9b8cb")+"; font-weight: 750"
            styled=view[show].style.format({"Opening":"{:.1f}","Current":"{:.1f}","Move":"{:+.1f}","Move %":"{:+.1f}%","Rain in":"{:.2f}","Rain %":"{:.0f}%","Pass adj %":"{:+.1f}%"},na_rep="—").map(move_color,subset=["Move","Move %","Pass adj %"]).map(risk_color,subset=["Risk"])
            st.dataframe(styled,hide_index=True,height=38+35*len(view),use_container_width=True,column_config={"Wind / gust":st.column_config.TextColumn("Wind/gust mph"),"Pass adj %":st.column_config.NumberColumn("WR/TE adj %",help="Combined market and weather adjustment; QB uses 80% of this, RB uses half the market component only.")})
            with st.popover("Forecast notes / data timestamps"):
                st.dataframe(view[["Game","Venue","Odds checked UTC","Odds source","Weather note"]],hide_index=True,use_container_width=True)
                st.caption("Blank rainfall or gusts means unknown/not supplied, not zero. Rain % is kickoff precipitation probability; Rain in is the older game-window forecast, not a measured amount. Snow probability is included in the precipitation column. Roof position not independently confirmed.")
            st.caption("Market adjustment = 35% of total's percentage move (capped ±12%). Passing uses the larger downside of market or weather, not both added. RBs get no automatic rain boost. DST unchanged. Imported player projections override these adjustments.")
    except Exception as e:
        st.warning(f"Game context unavailable: {e}")
        context=pd.DataFrame()
if use_context and not context.empty:
    p=apply_context(p,context)

p["auto_qb_eligible"]=p.groupby(["Team","Position"]).Salary.rank(method="first",ascending=False).eq(1)
st.caption(f"{slate_date:%b %d, %Y} · DraftKings main slate · {len(p)} available players · ownership and points are estimated")
st.caption(f"Injuries: {news_note} · {len(removed)} excluded · {len(qb_ids)} assumed starters. Dated starter assumptions apply only to the matching slate.")
with st.sidebar.expander("SPY · projections / ownership"):
    st.caption("Default estimates blend season FPPG, salary and role. Jan 3 QB ownership uses early-week calibrated tiers when the two chalk starters are present. Upload a private reference file (ID/Proj/Own or Id/ProjPts/ProjOwn). Ownership is in percentage points.")
    override=st.file_uploader("Projection / ownership CSV",type="csv",key="spy_override")
    if override is not None:
        try:
            ref_data,alternate=read_reference(override,raw.ID.astype(str))
            token=hashlib.sha1((str(slate_date)+str(alternate)).encode()).hexdigest()[:12]
            own_weight=st.slider("Reference ownership weight (%)",0,100,70 if alternate else 100,5,key=f"spy_own_weight_{token}") if "Own" in ref_data else 0
            proj_weight=st.slider("Reference points weight (%)",0,100,0 if alternate else 100,5,key=f"spy_proj_weight_{token}") if "Proj" in ref_data else 0
            p,matched=blend_reference(p,ref_data,own_weight/100,proj_weight/100)
            if not matched:
                st.warning("No available players match the reference; NUKE estimates unchanged.")
            else:
                st.success(f"Matched {matched} available players · ownership {own_weight}% reference · points {proj_weight}% reference")
            st.caption("Reference blends are session-only; unmatched players retain NUKE estimates. Injury exclusions and starter selections still apply. Ownership can change before lock.")
        except Exception as e:
            st.error(str(e)); st.stop()
st.subheader("Choose your QB")
all_qs=p.index[(p.Position=="QB")&p.auto_qb_eligible].tolist()
blocked_ownership=int(p.loc[all_qs,"Own"].ge(10).sum())
with st.expander(f"Review QB ownership · {blocked_ownership} blocked at 10%+",expanded=False):
    qb_view=p.loc[all_qs,["Name","Team","Salary","Proj","Own"]].sort_values("Own",ascending=False).copy()
    qb_view["Ownership gate"]=np.where(qb_view.Own>=10,"Blocked (10%+)","Pass (<10%)")
    st.caption(f"{int(qb_view.Own.ge(10).sum())} starters blocked by ownership alone. Passing the ownership gate does not guarantee a qualifying nine-rule lineup.")
    if qb_calibrated:
        st.caption("Jan 3 early-week calibrated QB tiers; uploaded references can revise these estimates.")
    st.dataframe(qb_view,hide_index=True,use_container_width=True,column_config={"Own":st.column_config.NumberColumn("Ownership %",format="%.2f%%"),"Proj":st.column_config.NumberColumn("Points",format="%.2f")})
@st.cache_data(max_entries=16,show_spinner=False)
def qb_feasibility(p,qbs):
    good=[]; blocked=[]; benchmarks={}
    for q in qbs:
        _,_,partners,backs,_=masks(p,q)
        name=p.at[q,"Name"]
        if p.at[q,"Own"]>=10:
            reason=f"QB ownership {p.at[q,'Own']:.1f}% is 10% or higher"
        elif partners.sum()<2:
            reason=f"Only {int(partners.sum())} qualifying stack partners (need 2)"
        elif not backs.any():
            reason="No qualifying opposing pass catcher"
        elif p.at[q,"Own"]<5 and not (partners&(p.Own.to_numpy()>=5)).any():
            reason="QB and all qualifying partners are below 5%"
        else:
            results,note=build(p,q,count=10,time_budget=1.8)
            if results:
                good.append(q); benchmarks[q]=results; continue
            reason=note or "No verified lineup found"
        blocked.append({"Quarterback":name,"Reason":reason})
    return good,blocked,benchmarks
with st.spinner("Checking which quarterbacks can produce a valid lineup…"):
    qs,blocked,benchmarks=qb_feasibility(p,tuple(all_qs))
with st.expander(f"Why {len(blocked)} other quarterbacks are not selectable"):
    if blocked: st.dataframe(pd.DataFrame(blocked),hide_index=True,use_container_width=True)
    else: st.caption("Every starting quarterback has at least one verified candidate.")
if not qs:
    st.warning("No quarterback currently produces a verified nine-rule lineup. Check the modeled estimates or import your own."); st.stop()
benchmark_lineups=[ids for group in benchmarks.values() for ids in group]
rating_ref=reference(p,benchmark_lineups)
qb_ratings={i:max(rate(p,ids,rating_ref)["SPY Score"] for ids in group) for i,group in benchmarks.items()}
qs=sorted(qs,key=lambda i:-qb_ratings[i])
def label(i):
    x=p.iloc[i]
    return f"{x.Name} · {x.Team} · ${x.Salary:,} · {x.Proj:.1f} pts · {x.Own:.1f}%"
signature=hashlib.sha256(p[["ID","Proj","Own","Ceil","Salary","Game"]].to_csv(index=False).encode()).hexdigest()[:16]
def qb_label(i):
    x=p.iloc[i]
    return f"{x.Name} · {x.Team} · {x.Own:.1f}% · {qb_ratings[i]:.0f}" + (" · Q" if x["SPY Status"]=="QUESTIONABLE" else " · D" if x["SPY Status"]=="DOUBTFUL" else "")
st.caption("Numbers at the end of QB buttons show the best sampled benchmark lineup for that QB, not the player alone.")
q=st.pills("Quarterback",[-1]+qs,format_func=lambda i:"ALL QBs · compare" if i==-1 else qb_label(i),default=qs[0],selection_mode="single",key=f"spy_q_score_{signature}",label_visibility="collapsed")
if q is None: st.info("Choose a quarterback to display candidates."); st.stop()
with st.sidebar.expander("SPY · lock / exclude players"):
    options=p.index[p.Position.ne("QB")].tolist()
    locks=st.multiselect("Lock players",options,format_func=label,key=f"spy_lock_{signature}")
    fades=st.multiselect("Exclude players",options,format_func=label,key=f"spy_fade_{signature}")
with st.sidebar.expander("SPY · rulebook"):
    for rule in RULES: st.write("✓ "+rule)
if q!=-1:
    qb=p.iloc[q]
    _,_,partner_mask,bring_mask,_=masks(p,q)
    st.caption(f"{qb.Name} · ${qb.Salary:,} · {qb.Proj:.1f} estimated pts · {qb.Own:.1f}% estimated ownership · {int(partner_mask.sum())} eligible partners · {int(bring_mask.sum())} eligible bring-backs")
else:
    st.caption("All-QB comparison: up to ten baseline candidates per eligible QB, plus targeted searches when refreshed or constrained.")
@st.cache_data(max_entries=64,show_spinner=False)
def cached_build(p,q,count,locks,fades,seed,rating_ref,budget):
    start=perf_counter()
    lineups,note=build(p,q,count,locks,fades,seed,rating_ref=rating_ref,time_budget=budget)
    return lineups,note,perf_counter()-start
a,b,c0=st.columns([1.2,1.5,1])
count=a.segmented_control("Candidates",[6,12,24],default=6,key="spy_card_count",label_visibility="collapsed") or 6
sort=b.selectbox("Sort candidates",["SPY Score","Upside","Projection","Ownership (low first)","Salary (high first)"],label_visibility="collapsed",key="spy_rating_sort")
if c0.button("↻ New candidates",use_container_width=True):
    st.session_state["spy_seed"]=st.session_state.get("spy_seed",26)+1
seed=st.session_state.get("spy_seed",26)
with st.spinner("Finding rule-compliant candidates…"):
    start=perf_counter()
    rows=[]
    notes=[]
    for qi in (qs if q==-1 else [q]):
        baseline=benchmarks[qi] if not locks and not fades else []
        if q==-1 and seed==26 and not locks and not fades:
            lineups,note=baseline,""
        else:
            target=10 if q==-1 else min(48,max(18,count*3))
            generated,note,_=cached_build(p,qi,target,tuple(locks),tuple(fades),seed,rating_ref,1.8 if q==-1 else 4.0)
            lineups=list(dict.fromkeys(tuple(sorted(ids)) for ids in baseline+generated))
        if note: notes.append(note)
        for ids in lineups:
            legal,passed=check(p,qi,ids)
            if not legal or not all(passed): continue
            x=p.iloc[list(ids)]
            rows.append({**rate(p,ids,rating_ref),"Salary":int(x.Salary.sum()),"Ownership %":x.Own.sum(),"_indices":ids,"_qb":qi})
    elapsed=perf_counter()-start
if not rows:
    st.warning("No verified candidates found. "+(notes[0] if notes else "Try another QB or remove player locks/exclusions."))
    st.stop()
out=pd.DataFrame(rows)
sort_col,asc={"SPY Score":("SPY Score",False),"Upside":("Upside",False),"Projection":("Projection",False),"Ownership (low first)":("Ownership %",True),"Salary (high first)":("Salary",False)}[sort]
out=out.sort_values([sort_col,"SPY Score"],ascending=[asc,False]).reset_index(drop=True) if sort_col!="SPY Score" else out.sort_values(["SPY Score","Upside"],ascending=False).reset_index(drop=True)
total=len(out)
out=out.head(count)
st.markdown(f"**{len(out)} of {total} verified candidates shown** · {elapsed:.2f}s · all pass 9/9 rules")
with st.expander("How the SPY Score works"):
    st.write("Raw score combines correlated upside (40%), projected points (30%), ownership rarity proxy (20%) and injury availability (10%), minus 3 points per offensive player facing the lineup DST. Search uses a score-aware approximation; the full score ranks verified candidates.")
    st.caption(f"Fixed slate benchmark: {len(rating_ref['scores'])} unique valid candidates across {len(benchmarks)} eligible QBs. Raw score and percentile are distinct. Grades use slate percentiles: A+ 95+, A 85+, B+ 70+, B 40+, C 15+, D otherwise. Ties share a grade. No grade is a win probability.")
    if len(rating_ref["scores"])<20: st.warning("Small benchmark: relative grades are provisional.")
    st.caption("Grades compare to the same fixed sample, not the displayed cards. Only a bounded subset of possible lineups is searched. The upside and ownership metrics are heuristics, not calibrated probabilities.")
if notes and q!=-1: st.caption(notes[0])
st.markdown('<div class="spy-legend"><span style="color:#4fbda8;font-weight:700">■</span> QB stack &nbsp; <span style="color:#ad9beb;font-weight:700">■</span> Bring-back &nbsp; <span style="color:#c79a32;font-weight:700">■</span> Under 5% ownership</div>',unsafe_allow_html=True)
def metric_color(percentile):
    if percentile>=85: return "#72e8a7","Elite"
    if percentile>=65: return "#b1e88d","Strong"
    if percentile>=40: return "#f2d66b","Middle"
    if percentile>=20: return "#ffb36b","Low"
    return "#ff8b91","Weak"

def compact_stat(label,value,tone="#edf2fa",detail=""):
    return (f'<div class="spy-stat" style="--tone:{tone}" title="{escape(detail,quote=True)}">'
            f'<span class="spy-stat-label">{label}</span><span class="spy-stat-value">{value}</span></div>')

def ranked_stat(label,value,percentile,detail="",health=None):
    tone,tier=metric_color(percentile)
    if health is not None:
        tone,tier=("#72e8a7","Clear") if health==100 else ("#f2d66b","Caution") if health>=85 else ("#ffb36b","Risk") if health>=55 else ("#ff8b91","High risk")
    return compact_stat(label,value,tone,f"{detail} · {tier} · slate percentile {percentile:.1f}")

def metric_breakdown(row):
    up=row["Upside percentile"]
    pr=row["Projection percentile"]
    ow=row["Ownership percentile"]
    hp=row["Availability percentile"]
    h=row["Availability score"]
    summary=[
        ranked_stat("PROJ",f'{row["Projection"]:.1f}',pr,"Projected points"),
        ranked_stat("UPSIDE",f'{row["Upside"]:.1f}',up,"Estimated upside points"),
        compact_stat("OWN SUM",f'{row["Ownership %"]:.1f}%',detail="Total projected ownership"),
        compact_stat("SALARY",f'${row["Salary"]:,}',detail="DraftKings salary"),
    ]
    scores=[
        ranked_stat("UPSIDE /100",f'{row["Upside score"]:.0f}',up,"Upside score"),
        ranked_stat("PTS /100",f'{row["Projection score"]:.0f}',pr,"Projection score"),
        ranked_stat("LEV /100",f'{row["Ownership score"]:.0f}',ow,"Ownership leverage score"),
        ranked_stat("HEALTH /100",f'{h:.0f}',hp,"Availability score",health=h),
    ]
    risk=[]
    for label,value in [("Q",row["Questionable"]),("D",row["Doubtful"]),("DST conflict",row["DST conflicts"])]:
        if value:
            tone="#f2d66b" if label=="Q" else "#ff8b91"
            risk.append(f'<span style="color:{tone}">{label}: {value}</span>')
    if not risk: risk.append('<span style="color:#72e8a7">No flagged injury / DST conflicts</span>')
    return ('<div class="spy-breakdown"><div class="spy-stat-row">'+''.join(summary)
            +'</div><div class="spy-stat-row">'+''.join(scores)
            +'</div><div class="spy-riskline">'+''.join(risk)+'</div></div>')

st.markdown('<div class="spy-scale"><strong>Metric colors:</strong> <strong style="color:#72e8a7">Elite</strong> · <strong style="color:#b1e88d">Strong</strong> · <strong style="color:#f2d66b">Average</strong> · <strong style="color:#ffb36b">Low</strong> · <strong style="color:#ff8b91">Weak</strong> · Hover for percentile. Health colors reflect injury risk.</div>',unsafe_allow_html=True)
def card(rank,row):
    ids=row["_indices"]
    qb=p.iloc[int(row["_qb"])]
    roster=p.iloc[list(ids)]
    refs=lineup_to_dk_slots(p,ids)
    lookup={f"{x.Name} ({x.ID})":x for x in roster.itertuples(index=False)}
    color="#86e7b3" if row["Grade"] in ("A+","A","B+") else "#f1c779" if row["Grade"] in ("B","C") else "#a9b8cb"
    parts=[f'<div class="spy-card"><div class="spy-card-top"><span class="spy-rank">{rank:02d} · {escape(str(qb.Name))}</span><span class="spy-fit">9/9 PASS</span></div>',
        f'<div class="spy-scoreline"><span class="spy-score-label">SPY</span><span class="spy-score" style="color:{color}">{row["SPY Score"]:.1f}</span><span class="spy-grade" style="color:{color}">{row["Grade"]}</span><span class="spy-pctl">P{row["Slate percentile"]:.0f}</span></div>',
        metric_breakdown(row),
        '<div class="spy-row spy-colhead"><span>POS</span><span>PLAYER</span><span class="spy-num">SAL</span><span class="spy-num">PTS</span><span class="spy-num">OWN</span></div>']
    for slot,ref in zip(ANALYSIS_ROSTER_HEADERS,refs):
        x=lookup[ref]
        is_stack=x.Team==qb.Team and x.Position in ("QB","WR","TE")
        is_back=x.Team!=qb.Team and x.Game==qb.Game and ((x.Position=="WR" and x.Proj>=8) or (x.Position=="TE" and x.Proj>=7))
        cls="spy-stack" if is_stack else "spy-back" if is_back else ""
        tag=" · STACK" if is_stack else " · BACK" if is_back else ""
        injury=p.loc[p.ID.eq(str(x.ID)),"SPY Status"].iloc[0]
        if injury in YELLOW: tag+=" · "+injury
        own_class="spy-low" if x.Own<5 else ""
        parts.append(f'<div class="spy-row {cls}"><span class="spy-pos">{slot.rstrip("123")}</span><span class="spy-player">{escape(str(x.Name))}<small>{escape(str(x.Team))}{tag}</small></span><span class="spy-num">${x.Salary:,}</span><span class="spy-num">{x.Proj:.1f}</span><span class="spy-num {own_class}">{x.Own:.1f}%</span></div>')
    flex=refs[7]; flex_pos=lookup[flex].Position
    parts.append(f'<div class="spy-foot"><span>${50000-row["Salary"]:,} remaining</span><span>{flex_pos} FLEX</span></div></div>')
    return "".join(parts)
cols=st.columns(3,gap="small")
for i,row in out.iterrows():
    with cols[i%3]:
        st.markdown(card(i+1,row),unsafe_allow_html=True)
        key=hashlib.sha1(str(tuple(sorted(row["_indices"]))).encode()).hexdigest()[:12]
        st.download_button("Export lineup CSV",build_lineup_only_csv(p,out.iloc[[i]]),f"spy_lineup_{i+1}.csv","text/csv",key=f"spy_card_{signature}_{key}",use_container_width=True,on_click="ignore")
st.caption("All candidates pass the same nine rules using salary/season-average estimates or your overrides. The SPY Score is a relative heuristic, not a probability of winning or an expected payout.")
