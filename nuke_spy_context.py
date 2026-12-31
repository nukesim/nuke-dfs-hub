"""Dated, inspectable SPY market/weather context and conservative adjustments."""
from pathlib import Path
import numpy as np
import pandas as pd

PATH=Path(__file__).parent/"data"/"spy_game_context.csv"
ALIASES={"JAC":"JAX","WSH":"WAS","LA":"LAR"}
def key(game):
    parts=str(game).upper().split()[0].split("@") if str(game).strip() else []
    return "@".join(sorted(ALIASES.get(x,x) for x in parts)) if len(parts)==2 else ""

def load_context(players,slate_date,current=None,custom=None):
    columns=["Slate","Game","Opening","Current","Odds checked UTC","Venue","Rain in","Rain %","Wind mph","Gust mph","Weather","Pass weather %","Weather note"]
    saved=pd.read_csv(PATH) if PATH.exists() else pd.DataFrame(columns=columns)
    if custom is not None:
        if not {"Slate","Game"}.issubset(custom.columns): raise ValueError("Context CSV requires Slate and Game.")
        custom=custom.reindex(columns=columns)
        saved=pd.concat([saved,custom],ignore_index=True)
    saved=saved[saved.Slate.astype(str).eq(str(slate_date))].copy()
    saved["_key"]=saved.Game.map(key)
    saved=saved.drop_duplicates("_key",keep="last").set_index("_key")
    rows=[]
    for game in players.Game.dropna().unique():
        k=key(game)
        if not k: continue
        r=saved.loc[k].to_dict() if k in saved.index else {}
        r["Game"]=str(game).split()[0]
        r["Slate"]=str(slate_date)
        r["Odds source"]=("MySportsWeather opener / NUKE consensus" if str(slate_date) in {"2026-12-13","2026-12-20","2026-12-27"} else "MySportsWeather opener / DraftKings via CLEATZ" if str(slate_date) == "2027-01-03" else "Dated MySportsWeather snapshot") if k in saved.index else "Unavailable"
        if custom is not None and k in set(custom[custom.Slate.astype(str).eq(str(slate_date))].Game.map(key)): r["Odds source"]="User context CSV"
        for col in columns: r.setdefault(col,np.nan)
        # Only use shared odds for the matching kickoff date and matchup; never
        # replace a newer snapshot with an older consensus or invent an opener.
        if current is not None and {"Team","Opponent","Commence Time UTC","Snapshot UTC","Game Total"}.issubset(current.columns):
            c=current.copy()
            c["_key"]=[key(f"{a}@{b}") for a,b in zip(c.Team,c.Opponent)]
            c["_date"]=pd.to_datetime(c["Commence Time UTC"],utc=True,errors="coerce").dt.tz_convert("America/Chicago").dt.date.astype(str)
            c["_time"]=pd.to_datetime(c["Snapshot UTC"],utc=True,errors="coerce")
            c["Game Total"]=pd.to_numeric(c["Game Total"],errors="coerce")
            c=c[(c._key==k)&(c._date==str(slate_date))].dropna(subset=["_time","Game Total"])
            if not c.empty:
                latest=c._time.max()
                old=pd.to_datetime(r["Odds checked UTC"],utc=True,errors="coerce")
                if pd.isna(old) or latest>old:
                    r["Current"]=float(c.loc[c._time.eq(latest),"Game Total"].median())
                    r["Odds checked UTC"]=latest.isoformat()
                    r["Odds source"]="NUKE consensus; opener may differ by book"
        rows.append(r)
    out=pd.DataFrame(rows)
    if out.empty: return pd.DataFrame(columns=columns+["Odds source","Move","Move %","Market adj %","Pass adj %","Risk"])
    return recalculate(out)

def recalculate(out):
    out=out.copy()
    for col in ["Opening","Current","Rain in","Rain %","Wind mph","Gust mph","Pass weather %"]:
        out[col]=pd.to_numeric(out[col],errors="coerce")
    if (out[["Opening","Current"]].le(0)).any().any(): raise ValueError("Game totals must be positive.")
    if (out["Rain in"]<0).any() or (out["Rain %"].dropna().between(0,100)==False).any(): raise ValueError("Invalid rain inputs.")
    if (out["Pass weather %"].dropna().between(-25,0)==False).any(): raise ValueError("Weather adjustment must be between -25 and 0.")
    out["Move"]=out.Current-out.Opening
    out["Move %"]=100*out.Move/out.Opening
    # Conservative fraction of the market move, not a calibrated relationship.
    market=(out["Move %"]*.35).clip(-12,12).fillna(0)
    weather=out["Pass weather %"].fillna(0)
    out["Market adj %"]=market
    # Same-direction penalties overlap: take the larger downgrade rather than sum.
    # If market rises and weather is negative, retain the weather downgrade.
    out["Pass adj %"]=np.where(weather<0,np.minimum(market,weather),market)
    out["Risk"]=np.select([weather<=-7,weather<=-3,weather<0],["High","Moderate","Minor"],default="Low")
    out.loc[out["Pass weather %"].isna(),"Risk"]="Unknown"
    return out

def apply_context(p,context):
    out=p.copy()
    if context.empty: return out
    by=context.assign(_key=context.Game.map(key)).set_index("_key")
    k=out.Game.map(key)
    pass_adj=k.map(by["Pass adj %"]).fillna(0)
    market=k.map(by["Market adj %"]).fillna(0)
    # QB includes rushing points: temper the passing-specific adjustment.
    adjust=np.select([out.Position.eq("QB"),out.Position.isin(["WR","TE"]),out.Position.eq("RB")],
                     [.8*pass_adj,pass_adj,.5*market],default=0.)
    out["Context adj %"]=adjust
    for col in ["Proj","Ceil"]: out[col]=out[col]*(1+adjust/100)
    return out
