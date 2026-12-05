"""Slate-relative SPY research rating. Not calibrated to contest win odds."""
import numpy as np

WEIGHTS={"Upside":40,"Projection":30,"Ownership":20,"Availability":10}

def features(p,ids):
    x=p.iloc[list(ids)]
    mu=x.Proj.to_numpy(float)
    # Ceil is a heuristic upside input, not a measured 95th percentile.
    spread=np.maximum(1.,(x.Ceil.to_numpy(float)-mu)/1.645)
    pos=x.Position.to_numpy(str); team=x.Team.to_numpy(str); game=x.Game.to_numpy(str)
    var=float(spread@spread)
    for i in range(len(x)):
        for j in range(i+1,len(x)):
            rho=0.
            if game[i] and game[i]==game[j]:
                same=team[i]==team[j]
                pair={pos[i],pos[j]}
                if "DST" in pair and not same: rho=-.20
                elif "QB" in pair and pair & {"WR","TE"}: rho=.35 if same else .15
                elif pos[i] in ("WR","TE") and pos[j] in ("WR","TE"): rho=.08 if same else .12
                elif not same and "DST" not in pair: rho=.06
            var+=2*rho*spread[i]*spread[j]
    own=np.clip(x.Own.to_numpy(float)/100,.005,.995)
    statuses=x.get("SPY Status",x.get("Status")).fillna("").astype(str).str.upper() if ("SPY Status" in x or "Status" in x) else []
    q=sum(s in ("Q","QUESTIONABLE") for s in statuses)
    d=sum(s in ("D","DOUBTFUL") for s in statuses)
    return {"Projection":float(mu.sum()),"Upside":float(mu.sum()+2.326*np.sqrt(max(1.,var))),
            "Log ownership":float(np.log(own).sum()),"Questionable":int(q),"Doubtful":int(d)}

def reference(p,lineups):
    rows=[features(p,ids) for ids in lineups]
    if not rows: raise ValueError("No slate benchmark lineups.")
    out={}
    for key,floor in [("Projection",4.),("Upside",5.),("Log ownership",1.0)]:
        v=np.array([r[key] for r in rows])
        out[key]=(float(np.median(v)),max(floor,float(np.std(v))))
    return out

def rate(p,ids,ref):
    f=features(p,ids)
    def scale(key,reverse=False):
        center,spread=ref[key]
        z=np.clip((f[key]-center)/spread,-8,8)
        if reverse: z=-z
        return float(100/(1+np.exp(-z)))
    components={"Upside":scale("Upside"),"Projection":scale("Projection"),
        "Ownership":scale("Log ownership",True),
        "Availability":max(0.,100.-15*f["Questionable"]-45*f["Doubtful"])}
    score=sum(WEIGHTS[k]*v/100 for k,v in components.items())
    grade=next(g for t,g in [(85,"A+"),(75,"A"),(65,"B+"),(55,"B"),(45,"C"),(0,"D")] if score>=t)
    return {**f,"SPY Score":round(score,1),"Grade":grade,**{k+" score":round(v,1) for k,v in components.items()}}
