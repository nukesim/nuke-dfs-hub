"""Strict nine-rule DK classic lineup search."""
import numpy as np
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

def build(p,q,count=20,locks=(),fades=(),seed=26):
    n=len(p); pos=p.Position.to_numpy(); own=p.Own.to_numpy(float)
    same,opp,partners,bring,low=masks(p,q)
    if own[q]>=10: return [], "QB ownership is 10% or higher."
    if partners.sum()<2: return [], f"Only {int(partners.sum())} qualifying QB teammates; two required."
    if not bring.any(): return [], "No qualifying opposing WR or TE."
    lo=np.zeros(n); hi=np.ones(n)
    hi[(pos=="QB")|(same&(pos=="RB"))|(opp&(pos=="DST"))]=0
    hi[same&np.isin(pos,["WR","TE"])&~partners]=0
    hi[q]=lo[q]=1
    for i in fades: hi[i]=0
    for i in locks: lo[i]=1
    if (lo>hi).any(): return [], "A lock conflicts with the QB or rules."
    rows=[]; lower=[]; upper=[]
    def add(v,a,b):
        rows.append(np.asarray(v,dtype=float)); lower.append(a); upper.append(b)
    add(np.ones(n),9,9)
    for k,a,b in (("QB",1,1),("RB",2,3),("WR",3,4),("TE",1,2),("DST",1,1)):
        add(pos==k,a,b)
    add(p.Salary,49001,50000); add(partners,2,2); add(bring,1,np.inf)
    add(low,0,1); add(own,100,np.inf)
    if own[q]<5: add(partners&(own>=5),1,np.inf)
    rng=np.random.default_rng(seed)
    base=p.Proj.to_numpy(float)+.20*(p.Ceil.to_numpy(float)-p.Proj.to_numpy(float))
    results=[]
    for k in range(int(count)):
        obj=base if k==0 else base+rng.normal(0,1.3,n)
        sol=milp(-obj,integrality=np.ones(n),bounds=Bounds(lo,hi),
            constraints=LinearConstraint(np.array(rows),lower,upper),
            options={"time_limit":.55,"mip_rel_gap":.025})
        if sol.x is None:
            if sol.status==2: return results,"No further lineup satisfies all nine rules with these inputs." if results else "No lineup satisfies all nine rules with these inputs."
            return results,"Search reached its time limit without finding another verified lineup."
        ids=tuple(map(int,np.flatnonzero(sol.x>.5)))
        legal,passed=check(p,q,ids)
        if not legal or not all(passed) or not set(locks).issubset(ids) or set(fades).intersection(ids):
            return results,"Solver did not produce a verified candidate."
        results.append(ids)
        cut=np.zeros(n); cut[list(ids)]=1; add(cut,0,8)
    return results,""

