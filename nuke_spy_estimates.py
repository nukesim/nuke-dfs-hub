"""Transparent salary/season-average heuristic, not external projections."""
import numpy as np
import pandas as pd
from nuke_spy_news import SPY_RB1, team_key, name_key

def estimate_spy(p, raw, slate_date=None):
    hist = raw.assign(ID=raw.ID.astype(str)).set_index('ID')['AvgPointsPerGame'] if 'AvgPointsPerGame' in raw else pd.Series(dtype=float)
    h = pd.to_numeric(p.ID.map(hist), errors='coerce').fillna(0).clip(lower=0).to_numpy(float)
    sal = p.Salary.to_numpy(float)
    pos = p.Position.to_numpy()
    rb1=SPY_RB1.get(str(slate_date),{})
    floors=np.array([rb1.get((team_key(t),name_key(n)),0.) if k=='RB' else 0. for t,n,k in zip(p.Team,p.Name,pos)],dtype=float)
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
