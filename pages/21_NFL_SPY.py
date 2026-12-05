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
from nuke_spy_estimates import estimate_spy
from nuke_spy_news import annotate, fetch_injuries, starter_options, YELLOW, name_key
from nuke_spy import build, check, masks, RULES
from nuke_spy_rating import rate, reference, WEIGHTS
from dk_export import build_lineup_only_csv, lineup_to_dk_slots, ANALYSIS_ROSTER_HEADERS
from nuke_nav import render_nav

st.set_page_config(page_title="NFL SPY Builder",page_icon="🎯",layout="wide")
render_nav()
st.markdown("""
<style>
.spy-head{border:1px solid #30394b;border-radius:14px;background:#101722;color:#edf2fa;padding:18px 20px;margin-bottom:14px;}
.spy-kicker{font-size:11px;letter-spacing:2px;font-weight:800;color:#a3b1c8}
.spy-title{font-size:30px;font-weight:850;letter-spacing:-1px;margin:3px 0}
.spy-sub{font-size:13px;color:#a3b1c8}
.spy-card{background:#101722;color:#edf2fa;border:1px solid #354157;border-radius:12px;overflow:hidden;font-variant-numeric:tabular-nums;margin-bottom:6px;}
.spy-card-top{padding:12px 13px 10px;display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #2c3648}
.spy-scoreline{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:12px 13px;background:#182337;border-bottom:1px solid #354157}.spy-scoreline b{font-size:29px;line-height:1;letter-spacing:-1px}.spy-scoreline small{display:block;font-size:10px;letter-spacing:.5px;color:#a9b8cb}.spy-grade{font-size:24px;font-weight:800}.spy-breakdown{padding:10px 12px;border-bottom:1px solid #354157;background:#111a28}.spy-metric-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:7px}.spy-metric-tile{padding:8px 9px;border:1px solid #354157;border-left:3px solid var(--tone);border-radius:7px;background:#1a2435;min-width:0}.spy-metric-tile .spy-metric-label{display:block;color:#c1cddd;font-size:11px;font-weight:700;line-height:1.25}.spy-metric-tile .spy-metric-value{display:block;color:var(--tone);font-size:21px;line-height:1.2;font-weight:850;letter-spacing:-.4px;margin:3px 0;white-space:nowrap}.spy-metric-tile .spy-metric-detail{display:block;color:#d0dae8;font-size:12px;line-height:1.35}.spy-metric-tile .spy-metric-detail strong{color:var(--tone);font-size:13px;font-weight:800}.spy-metric-tile .spy-metric-bar{height:4px;border-radius:3px;background:#354157;margin-top:7px;overflow:hidden}.spy-metric-tile .spy-metric-bar i{height:100%;display:block;background:var(--tone);border-radius:3px}.spy-riskline{display:flex;flex-wrap:wrap;gap:5px;margin-top:8px}.spy-riskline span{font-size:11px;font-weight:750;border:1px solid #354157;border-radius:4px;padding:4px 6px;background:#1a2435}.spy-scale{font-size:12px;color:inherit;line-height:1.6;margin:5px 0 12px}.spy-scale strong{font-weight:750}.spy-rank{font-size:15px;font-weight:800}.spy-fit{font-size:12px;font-weight:750;color:#86e7b3;background:#15392e;border-radius:5px;padding:4px 7px}
.spy-metrics{display:grid;grid-template-columns:repeat(3,1fr);gap:4px;padding:12px 10px;background:#151f2e;border-bottom:1px solid #2c3648;}
.spy-metrics div{min-width:0;text-align:center}.spy-metrics b{display:block;font-size:18px;letter-spacing:-.6px;white-space:nowrap}
.spy-metrics small{display:block;font-size:10px;color:#a9b8cb;text-transform:uppercase;letter-spacing:.3px}
.spy-row{display:grid;grid-template-columns:32px minmax(0,1fr) 52px 37px 40px;align-items:center;gap:5px;padding:8px 10px;border-bottom:1px solid #283244;font-size:12px}
.spy-row:last-child{border-bottom:0}.spy-row.spy-stack{background:#172c35;border-left:3px solid #4fbda8;padding-left:7px}.spy-row.spy-back{background:#26243a;border-left:3px solid #ad9beb;padding-left:7px}
.spy-colhead{font-size:9px;text-transform:uppercase;color:#9eafc4;background:#101722;padding-top:7px;padding-bottom:7px}
.spy-pos{font-weight:800;color:#aab9cf;font-size:11px}.spy-player{font-weight:700;overflow-wrap:anywhere;line-height:1.2}
.spy-player small{display:block;font-size:10px;color:#a3b1c8;font-weight:500;margin-top:3px}.spy-num{text-align:right;white-space:nowrap}.spy-low{color:#f1c779}
.spy-foot{padding:9px 12px;font-size:11px;color:#a9b8cb;display:flex;justify-content:space-between;gap:5px;background:#151f2e;}
.spy-legend{font-size:12px;color:inherit;margin:8px 0 13px;}
@media(max-width:1150px){.spy-row{grid-template-columns:26px minmax(0,1fr) 46px 32px 34px;gap:3px;padding-right:7px;font-size:11px}.spy-metrics b{font-size:15px}}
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
def estimates(p,raw):
    return estimate_spy(p,raw)

p["Own"],p["Proj"],p["Ceil"]=estimates(p,raw)
p["auto_qb_eligible"]=p.groupby(["Team","Position"]).Salary.rank(method="first",ascending=False).eq(1)
st.caption(f"{slate_date:%b %d, %Y} · DraftKings main slate · {len(p)} available players · modeled ownership and points")
st.caption(f"Injuries: {news_note} · {len(removed)} excluded · {len(qb_ids)} assumed starters. Weekly snapshot dated Dec 5 applies to Week 13 only.")
with st.sidebar.expander("SPY · projections / ownership"):
    st.caption("Default estimates blend season FPPG, salary and role; ownership is a modeled prior, not SPY-specific. Optional CSV: ID, Proj, Own (percentage points, e.g. 8.5).")
    override=st.file_uploader("Projection / ownership CSV",type="csv",key="spy_override")
    if override is not None:
        try:
            o=pd.read_csv(override,dtype={"ID":str})
            if not {"ID","Proj","Own"}.issubset(o.columns) or o.ID.duplicated().any(): raise ValueError("Expected unique ID, Proj, Own columns.")
            if not set(o.ID).issubset(set(raw.ID.astype(str))): raise ValueError("Override contains unknown slate IDs.")
            for col in ["Proj","Own"]:
                o[col]=pd.to_numeric(o[col],errors="raise")
                if not np.isfinite(o[col]).all() or (col=="Own" and not o[col].between(0,100).all()): raise ValueError("Invalid estimates.")
            old_proj=p.Proj.copy()
            for col in ["Proj","Own"]:
                p[col]=p.ID.map(o.set_index("ID")[col]).fillna(p[col])
            p["Ceil"]+=p.Proj-old_proj
            st.success(f"Applied {len(o)} player overrides.")
        except Exception as e:
            st.error(str(e)); st.stop()
st.subheader("Choose your QB")
all_qs=p.index[(p.Position=="QB")&p.auto_qb_eligible].tolist()
@st.cache_data(max_entries=16,show_spinner=False)
def qb_feasibility(p,qbs):
    good=[]; blocked=[]; benchmarks={}
    for q in qbs:
        _,_,partners,backs,_=masks(p,q)
        name=p.at[q,"Name"]
        if p.at[q,"Own"]>=10:
            reason="QB ownership is 10% or higher"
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
    st.caption(f"{qb.Name} · ${qb.Salary:,} · {qb.Proj:.1f} modeled pts · {qb.Own:.1f}% modeled ownership · {int(partner_mask.sum())} eligible partners · {int(bring_mask.sum())} eligible bring-backs")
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

def metric_tile(label,value,detail,percentile,health=None):
    tone,tier=metric_color(percentile)
    if health is not None:
        # Health is also an absolute safety signal: a questionable player should
        # not look green just because other lineups have even more injuries.
        tone,tier=("#72e8a7","Clear") if health==100 else ("#f2d66b","Caution") if health>=85 else ("#ffb36b","Risk") if health>=55 else ("#ff8b91","High risk")
    return (f'<div class="spy-metric-tile" style="--tone:{tone}"><span class="spy-metric-label">{label}</span>'
            f'<span class="spy-metric-value">{value}</span><span class="spy-metric-detail"><strong>{detail}</strong><br>{tier} · P{percentile:.0f}</span>'
            f'<div class="spy-metric-bar"><i style="width:{max(0,min(100,percentile)):.1f}%"></i></div></div>')

def metric_breakdown(row):
    tiles=[
        metric_tile("UPSIDE PROXY",f'{row["Upside"]:.1f} pts',f'Upside score {row["Upside score"]:.0f}/100',row["Upside percentile"]),
        metric_tile("PROJECTION",f'{row["Projection"]:.1f} pts',f'Points score {row["Projection score"]:.0f}/100',row["Projection percentile"]),
        metric_tile("OWNERSHIP LEVERAGE",f'{row["Ownership score"]:.0f}/100','Rarity score',row["Ownership percentile"]),
        metric_tile("HEALTH",f'{row["Availability score"]:.0f}/100','Availability score',row["Availability percentile"],health=row["Availability score"]),
    ]
    risk=[]
    for label,value in [("Questionable",row["Questionable"]),("Doubtful",row["Doubtful"]),("DST conflicts",row["DST conflicts"])]:
        tone="#72e8a7" if value==0 else "#f2d66b" if label=="Questionable" else "#ff8b91"
        risk.append(f'<span style="color:{tone}">{label}: {value}</span>')
    return '<div class="spy-breakdown"><div class="spy-metric-grid">'+''.join(tiles)+'</div><div class="spy-riskline">'+''.join(risk)+'</div></div>'

st.markdown('<div class="spy-scale"><strong>Metric ranks:</strong> P = percentile against the same slate-wide sample. <strong style="color:#72e8a7">Green ≥85</strong> · <strong style="color:#b1e88d">Light green ≥65</strong> · <strong style="color:#f2d66b">Yellow ≥40</strong> · <strong style="color:#ffb36b">Orange ≥20</strong> · <strong style="color:#ff8b91">Red &lt;20</strong>. Health colors reflect absolute injury risk.</div>',unsafe_allow_html=True)
def card(rank,row):
    ids=row["_indices"]
    qb=p.iloc[int(row["_qb"])]
    roster=p.iloc[list(ids)]
    refs=lineup_to_dk_slots(p,ids)
    lookup={f"{x.Name} ({x.ID})":x for x in roster.itertuples(index=False)}
    color="#86e7b3" if row["Grade"] in ("A+","A","B+") else "#f1c779" if row["Grade"] in ("B","C") else "#a9b8cb"
    parts=[f'<div class="spy-card"><div class="spy-card-top"><span class="spy-rank">{rank:02d} · {escape(str(qb.Name))}</span><span class="spy-fit">9/9 PASS</span></div>',
        f'<div class="spy-scoreline"><div><small>SPY SCORE / 100</small><b style="color:{color}">{row["SPY Score"]:.1f}</b></div><div class="spy-grade" style="color:{color}">{row["Grade"]}<small>{row["Slate percentile"]:.0f}th percentile</small></div></div>',
        metric_breakdown(row),
        f'<div class="spy-metrics"><div><b>{row["Projection"]:.1f}</b><small>Points</small></div><div><b>{row["Ownership %"]:.1f}%</b><small>Own sum</small></div><div><b>${row["Salary"]:,}</b><small>Salary</small></div></div>',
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
