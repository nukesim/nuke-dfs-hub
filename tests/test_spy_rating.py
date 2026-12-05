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

def test_percentile_grade_ties_and_top_tail():
    from nuke_spy_rating import grade_percentile
    ref={"scores":tuple(range(100))}
    assert grade_percentile(99,ref)[1]=="A+"
    assert grade_percentile(90,ref)[1]=="A"
    assert grade_percentile(50,ref)[1]=="B"
    assert grade_percentile(5,ref)[1]=="D"
    assert grade_percentile(50,{"scores":(50,)*100})==(50.,"B")

def test_dst_conflict_lowers_score():
    p=roster(); ids=tuple(range(9)); ref=reference(p,[ids])
    conflict=p.copy()
    conflict.loc[8,"Game"]="EF"
    assert features(conflict,ids)["DST conflicts"]==2
    assert rate(conflict,ids,ref)["SPY Score"]<rate(p,ids,ref)["SPY Score"]

def test_score_aware_solver_preserves_nine_rules():
    from nuke_spy import build, check
    p=roster()
    p["Salary"]=[6000,7000,6000,7000,5000,5000,4000,6500,3000]
    assert p.Salary.sum()==49500
    result,note=build(p,0,count=1,time_budget=2)
    assert result, note
    assert check(p,0,result[0])[0] and all(check(p,0,result[0])[1])
    assert not build(p,0,count=1,fades=[3])[0]


def test_metric_percentiles_use_common_reference_and_direction():
    from nuke_spy_rating import midrank_percentile
    p=roster()
    ids=tuple(range(9))
    ref=reference(p,[ids])
    base=rate(p,ids,ref)
    assert base["Upside percentile"]==50
    assert base["Projection percentile"]==50
    assert base["Ownership percentile"]==50
    assert base["Availability percentile"]==50
    improved=p.copy()
    improved["Proj"]+=2
    improved["Ceil"]+=2
    improved["Own"]*=.8
    improved.loc[0,"SPY Status"]="QUESTIONABLE"
    score=rate(improved,ids,ref)
    assert score["Upside percentile"]==100
    assert score["Projection percentile"]==100
    assert score["Ownership percentile"]==100
    assert score["Availability percentile"]==0
    assert midrank_percentile(100,[100]*20)==50
