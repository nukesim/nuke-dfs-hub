"""Slate-relative SPY research rating. Not calibrated to contest win odds."""
import numpy as np

WEIGHTS={"Upside":40,"Projection":30,"Ownership":20,"Availability":10}
DST_CONFLICT_PENALTY=3.0

def features(p,ids):
    x=p.iloc[list(ids)]
    mu=x.Proj.to_numpy(float)
    # Ceil is a heuristic upside input, not a measured 95th percentile.
    spread=np.maximum(1.,(x.Ceil.to_numpy(float)-mu)/1.645)
    pos=x.Position.to_numpy(str); team=x.Team.to_numpy(str); game=x.Game.to_numpy(str)
    var=float(spread@spread)
    dst_conflicts=0
    for i in range(len(x)):
        for j in range(i+1,len(x)):
            rho=0.
            if game[i] and game[i]==game[j]:
                same=team[i]==team[j]
                pair={pos[i],pos[j]}
                if "DST" in pair and not same:
                    rho=-.20
                    if pos[i]!=pos[j]: dst_conflicts+=1
                elif "QB" in pair and pair & {"WR","TE"}: rho=.35 if same else .15
                elif pos[i] in ("WR","TE") and pos[j] in ("WR","TE"): rho=.08 if same else .12
                elif not same and "DST" not in pair: rho=.06
            var+=2*rho*spread[i]*spread[j]
    own=np.clip(x.Own.to_numpy(float)/100,.005,.995)
    statuses=x.get("SPY Status",x.get("Status")).fillna("").astype(str).str.upper() if ("SPY Status" in x or "Status" in x) else []
    q=sum(s in ("Q","QUESTIONABLE") for s in statuses)
    d=sum(s in ("D","DOUBTFUL") for s in statuses)
    return {"Projection":float(mu.sum()),"Upside":float(mu.sum()+2.326*np.sqrt(max(1.,var))),
            "Log ownership":float(np.log(own).sum()),"Questionable":int(q),"Doubtful":int(d),"DST conflicts":int(dst_conflicts)}

def reference(p,lineups):
    unique=list(dict.fromkeys(tuple(sorted(ids)) for ids in lineups))
    rows=[features(p,ids) for ids in unique]
    if not rows: raise ValueError("No slate benchmark lineups.")
    out={}
    for key,floor in [("Projection",4.),("Upside",5.),("Log ownership",1.0)]:
        v=np.array([r[key] for r in rows])
        out[key]=(float(np.median(v)),max(floor,float(np.std(v))))
    out["scores"]=tuple(sorted(_raw(f,out)[0] for f in rows))
    out["metric_samples"]={k:tuple(sorted(_raw(f,out)[1][k] for f in rows)) for k in WEIGHTS}
    return out

def _raw(f,ref):
    def scale(key,reverse=False):
        center,spread=ref[key]
        z=np.clip((f[key]-center)/spread,-8,8)
        if reverse: z=-z
        return float(100/(1+np.exp(-z)))
    components={"Upside":scale("Upside"),"Projection":scale("Projection"),
        "Ownership":scale("Log ownership",True),
        "Availability":max(0.,100.-15*f["Questionable"]-45*f["Doubtful"])}
    score=np.clip(sum(WEIGHTS[k]*v/100 for k,v in components.items())-DST_CONFLICT_PENALTY*f["DST conflicts"],0,100)
    return float(score),components

def midrank_percentile(score, sample):
    values=np.asarray(sample,dtype=float)
    equal=np.isclose(values,score,rtol=0,atol=1e-7)
    below=(values<score)&~equal
    return float(100*(below.sum()+.5*equal.sum())/len(values))

def grade_percentile(score,ref):
    # Midrank: equal scores receive the same grade. No per-QB curve or forced A grades.
    percentile=midrank_percentile(score,ref["scores"])
    grade=next(g for t,g in [(95,"A+"),(85,"A"),(70,"B+"),(40,"B"),(15,"C"),(0,"D")] if percentile>=t)
    return float(percentile),grade

def rate(p,ids,ref):
    f=features(p,ids)
    score,components=_raw(f,ref)
    percentile,grade=grade_percentile(score,ref)
    metric_ranks={k+" percentile":round(midrank_percentile(v,ref["metric_samples"][k]),1) for k,v in components.items()}
    return {**f,"SPY Score":round(score,1),"Grade":grade,"Slate percentile":round(percentile,1),**{k+" score":round(v,1) for k,v in components.items()},**metric_ranks}
