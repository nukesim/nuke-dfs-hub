"""Strict nine-rule DK classic lineup search."""
import numpy as np
from time import perf_counter
from nuke_spy_rating import WEIGHTS, DST_CONFLICT_PENALTY
from scipy.optimize import milp, Bounds, LinearConstraint

RULES = ("QB under 10% owned", "Exactly two qualifying QB teammates",
    "No QB-team RB", "Qualifying opposing WR/TE bring-back",
    "At most one sub-5% player outside stack", "Total ownership >= 100%",
    "QB and both partners not all sub-5%", "No DST facing QB",
    "Less than $1,000 left")

def masks(p,q):
    pos=p.Position.to_numpy(); own=p.Own.to_numpy(float); pts=p.Proj.to_numpy(float)
    same=p.Team.to_numpy()==p.iloc[q].Team
    opp=(p.Game.to_numpy()==p.iloc[q].Game)&~same
    eligible=((pos=="WR")&(pts>=8))|((pos=="TE")&(pts>=7))
    partners=same&eligible; bring=opp&eligible
    low=(own<5)&~(partners|bring); low[q]=False
    return same,opp,partners,bring,low

def check(p,q,ids):
    ids=np.asarray(ids,dtype=int); r=p.iloc[ids]
    same,opp,partners,bring,low=masks(p,q)
    own=p.Own.to_numpy(float); pos=p.Position.to_numpy()
    c=r.Position.value_counts(); salary=r.Salary.sum()
    legal=(len(ids)==9 and len(set(ids))==9 and q in ids and c.get("QB",0)==1
        and c.get("DST",0)==1 and c.get("RB",0)>=2 and c.get("WR",0)>=3
        and c.get("TE",0)>=1 and salary<=50000)
    return legal, (own[q]<10,
        partners[ids].sum()==2 and (same&np.isin(pos,["WR","TE"]))[ids].sum()==2,
        not (same&(pos=="RB"))[ids].any(), bring[ids].any(), low[ids].sum()<=1,
        own[ids].sum()>=100-1e-7,
        own[q]>=5 or (partners&(own>=5))[ids].any(),
        not (opp&(pos=="DST"))[ids].any(), 49000<salary<=50000)

def build(p,q,count=20,locks=(),fades=(),seed=26,rating_ref=None,time_budget=3.0):
    n=len(p); pos=p.Position.to_numpy(); own=p.Own.to_numpy(float)
    same,opp,partners,bring,low=masks(p,q)
    if own[q]>=10: return [], "QB ownership is 10% or higher."
    if partners.sum()<2: return [], f"Only {int(partners.sum())} qualifying QB teammates; two required."
    if not bring.any(): return [], "No qualifying opposing WR or TE."
    dst=np.flatnonzero((pos=="DST")&~opp)
    nv=n+len(dst)
    lo=np.zeros(nv); hi=np.r_[np.ones(n),np.full(len(dst),8.)]
    hi[:n][(pos=="QB")|(same&(pos=="RB"))|(opp&(pos=="DST"))]=0
    hi[:n][same&np.isin(pos,["WR","TE"])&~partners]=0
    hi[q]=lo[q]=1
    for i in fades: hi[i]=0
    for i in locks: lo[i]=1
    if (lo>hi).any(): return [], "A lock conflicts with the QB or rules."
    rows=[]; lower=[]; upper=[]
    def add(v,a,b):
        v=np.asarray(v,dtype=float)
        if len(v)==n: v=np.pad(v,(0,nv-n))
        rows.append(v); lower.append(a); upper.append(b)
    add(np.ones(n),9,9)
    for k,a,b in (("QB",1,1),("RB",2,3),("WR",3,4),("TE",1,2),("DST",1,1)):
        add(pos==k,a,b)
    add(p.Salary,49001,50000); add(partners,2,2); add(bring,1,np.inf)
    add(low,0,1); add(own,100,np.inf)
    if own[q]<5: add(partners&(own>=5),1,np.inf)
    # Continuous auxiliaries count offensive opponents only when that DST is selected.
    # z >= number of opposing offensive players - 8 * (1 - DST selected).
    teams=p.Team.to_numpy(); games=p.Game.to_numpy()
    for j,i in enumerate(dst):
        v=np.zeros(nv)
        v[:n]=(games==games[i])&(teams!=teams[i])&(pos!="DST")&(games[i]!="")
        v[i]=8
        v[n+j]=-1
        add(v,-np.inf,8)
    rng=np.random.default_rng(seed)
    mu=p.Proj.to_numpy(float)
    sigma=np.maximum(1.,(p.Ceil.to_numpy(float)-mu)/1.645)
    # First-order approximation to correlated upside and the score's logistic
    # components. The fixed-QB covariance term favors compatible pass catchers.
    rho=np.where(partners,.35,np.where(bring,.15,0.))
    sigma_total=max(1.,3*float(np.median(sigma)))
    upside=mu+2.326*(sigma*sigma+2*rho*sigma[q]*sigma)/(2*sigma_total)
    logown=np.log(np.clip(own/100,.005,.995))
    status=p.get("SPY Status",p.get("Status"))
    status=status.fillna("").astype(str).str.upper().to_numpy() if status is not None else np.full(n,"")
    injury=np.where(np.isin(status,["Q","QUESTIONABLE"]),1.5,np.where(np.isin(status,["D","DOUBTFUL"]),4.5,0.))
    ref=rating_ref or {"Projection":(0,4.),"Upside":(0,5.),"Log ownership":(0,1.)}
    a=WEIGHTS["Projection"]/100/ref["Projection"][1]
    b=WEIGHTS["Upside"]/100/ref["Upside"][1]
    c=WEIGHTS["Ownership"]/100/ref["Log ownership"][1]
    integrality=np.r_[np.ones(n),np.zeros(len(dst))]
    results=[]; start=perf_counter()
    for k in range(int(count)):
        remaining=time_budget-(perf_counter()-start)
        if k and remaining<=0: return results,"Candidate search reached its time budget."
        # Cycle scoring/leverage tradeoffs to explore distinct constructions,
        # then apply the full nonlinear score to all verified candidates.
        tilt=[1.,.65,1.45,1.9,.35][k%5]
        obj=(a*mu+b*upside-c*tilt*logown-injury/25)/(a+b)
        if k: obj=obj+rng.normal(0,.85,n)
        obj=np.r_[obj,np.full(len(dst),-DST_CONFLICT_PENALTY/25/(a+b))]
        sol=milp(-obj,integrality=integrality,bounds=Bounds(lo,hi),
            constraints=LinearConstraint(np.array(rows),lower,upper),
            options={"time_limit":min(.55,max(.05,remaining)),"mip_rel_gap":.02})
        if sol.x is None:
            if sol.status==2: return results,"No further lineup satisfies all nine rules with these inputs." if results else "No lineup satisfies all nine rules with these inputs."
            return results,"Search reached its time limit without finding another verified lineup."
        ids=tuple(map(int,np.flatnonzero(sol.x[:n]>.5)))
        legal,passed=check(p,q,ids)
        if not legal or not all(passed) or not set(locks).issubset(ids) or set(fades).intersection(ids):
            return results,"Solver did not produce a verified candidate."
        results.append(ids)
        cut=np.zeros(n); cut[list(ids)]=1; add(cut,0,8)
    return results,""

