"""SPY availability: slate-dated snapshot + refreshable ESPN injury feed."""
import re
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd
import requests

ALIASES={"JAX":"JAC","WSH":"WAS","LAR":"LA","LV":"LV","LAC":"LAC"}
ESPN_TEAMS=dict(zip(map(str,[1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,33,34]),"ATL BUF CHI CIN CLE DAL DEN DET GB TEN IND KC LV LA MIA MIN NE NO NYG NYJ PHI ARI PIT LAC SF SEA TB WAS CAR JAC BAL HOU".split()))
def team_key(x): return ALIASES.get(str(x).upper(),str(x).upper())
def name_key(x): return re.sub(r"[^a-z0-9]","",str(x).lower())
def status_key(x):
    s=str(x or "").strip().upper()
    return {"O":"OUT","Q":"QUESTIONABLE","D":"DOUBTFUL","INJURED RESERVE":"IR","SUSPENSION":"SUSPENDED","PHYSICALLY UNABLE TO PERFORM":"PUP"}.get(s,s)
RED={"OUT","IR","INACTIVE","SUSPENDED","PUP","NFI"}
# User-provided game-day assumptions, scoped to this SPY slate only.
SPY_GAME_DAY_OUT={"2026-12-13":{("DET","jahmyrgibbs"),("CHI","dandreswift")}}
SPY_RB1={"2026-12-13":{("DET","sionevaki"):14.0,("CHI","kylemonangai"):17.0}}
YELLOW={"QUESTIONABLE","DOUBTFUL"}
def fetch_injuries():
    try:
        response=requests.get("https://site.api.espn.com/apis/site/v2/sports/football/nfl/injuries",timeout=8)
        response.raise_for_status()
        groups=response.json().get("injuries",[])
        rows={}
        for group in groups:
            team=group.get("team",{})
            if not isinstance(team,dict): team={}
            abbr=team.get("abbreviation") or group.get("abbreviation") or ESPN_TEAMS.get(str(team.get("id") or group.get("id")))
            for injury in group.get("injuries",[]):
                athlete=injury.get("athlete",{})
                name=athlete.get("displayName") or athlete.get("fullName")
                t=abbr or (athlete.get("team") or {}).get("abbreviation")
                status=status_key(injury.get("status"))
                if not status: status=status_key((injury.get("type") or {}).get("description"))
                if name and t and status in RED|YELLOW|{"ACTIVE","HEALTHY"}:
                    rows[(team_key(t),name_key(name))]=(status,injury.get("date",""))
        if not rows: return {}, "Live injury feed returned no usable team/player records"
        return rows, "ESPN retrieved "+datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    except Exception as e:
        return {}, "Live injury refresh unavailable ("+type(e).__name__+")"
def snapshot(slate_date):
    path=Path(__file__).parent/"data"/"spy_weekly_status.csv"
    if not path.exists(): return {},{}
    s=pd.read_csv(path,dtype=str).fillna("")
    s=s[s.Slate==str(slate_date)]
    injuries={}; depth={}
    for row in s.itertuples(index=False):
        key=(team_key(row.Team),name_key(row.Name))
        if row.Status: injuries[key]=status_key(row.Status)
        if row.QBOrder: depth.setdefault(team_key(row.Team),[]).append((int(row.QBOrder),key[1]))
    return injuries,{k:[x[1] for x in sorted(v)] for k,v in depth.items()}
def annotate(p,slate_date,live):
    snap,depth=snapshot(slate_date)
    out=p.copy()
    statuses=[]; sources=[]
    for row in out.itertuples(index=False):
        key=(team_key(row.Team),name_key(row.Name))
        status=status_key(row.Status)
        source="DK salary CSV"
        if key in snap: status=snap[key]; source=f"Slate snapshot {slate_date}"
        if key in live:
            latest,stamp=live[key]
            # Only override weekly data with a dated report close to this slate.
            dt=pd.to_datetime(stamp,utc=True,errors="coerce")
            slate=pd.Timestamp(slate_date,tz="UTC")
            if pd.notna(dt) and slate-pd.Timedelta(days=6)<=dt<=slate+pd.Timedelta(days=1):
                status=latest; source="ESPN injury feed"
        if key in SPY_GAME_DAY_OUT.get(str(slate_date),set()):
            status="OUT"; source="User game-day override (Dec 13)"
        statuses.append(status); sources.append(source)
    out["SPY Status"]=statuses; out["SPY Source"]=sources
    # Preserve explicit exclusions from the shared feed, but a newer live ACTIVE
    # designation can supersede them. The shared feed never promotes a starter.
    red=out["SPY Status"].isin(RED)|(out["Auto Exclude"] & out["SPY Source"].eq("DK salary CSV"))
    out["SPY Excluded"]=red
    return out,depth
def starter_options(p,depth):
    result={}
    for team,g in p[p.Position.eq("QB")].groupby("Team"):
        order=depth.get(team_key(team),[])
        ids=sorted(g.index.tolist(),key=lambda i:(order.index(name_key(p.at[i,"Name"])) if name_key(p.at[i,"Name"]) in order else 999,-p.at[i,"Salary"]))
        result[team]=ids
    return result
