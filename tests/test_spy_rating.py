import pandas as pd
from nuke_spy_rating import features, reference, rate

def roster():
    return pd.DataFrame({"Position":["QB","RB","RB","WR","WR","WR","TE","WR","DST"],
        "Team":["A","C","D","A","B","E","A","F","G"],"Game":["AB","CD","CD","AB","AB","EF","AB","EF","GH"],
        "Proj":[20,18,14,15,12,12,9,10,7],"Ceil":[29,26,22,24,21,21,16,19,13],
        "Own":[7,25,20,15,10,12,7,10,8],"SPY Status":[""]*9})

def test_score_improves_with_projection_and_penalizes_injuries():
    p=roster(); ids=tuple(range(9)); ref=reference(p,[ids])
    base=rate(p,ids,ref)
    assert 0<=base["SPY Score"]<=100
    assert base["Grade"]=="B"
    more=p.copy(); more["Proj"]+=2; more["Ceil"]+=2
    assert rate(more,ids,ref)["SPY Score"]>base["SPY Score"]
    injured=p.copy(); injured.loc[0,"SPY Status"]="QUESTIONABLE"
    assert rate(injured,ids,ref)["SPY Score"]<base["SPY Score"]
    chalk=p.copy(); chalk["Own"]+=5
    assert rate(chalk,ids,ref)["SPY Score"]<base["SPY Score"]

def test_correlation_changes_upside_proxy():
    p=roster(); ids=tuple(range(9))
    uncorrelated=p.copy(); uncorrelated["Game"]=[str(i) for i in ids]
    assert features(p,ids)["Upside"]>features(uncorrelated,ids)["Upside"]
