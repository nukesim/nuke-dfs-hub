import pandas as pd
import pytest
from nuke_spy_context import key, load_context, apply_context, recalculate

def test_context_adjustments_do_not_double_count():
    p=pd.DataFrame({"Game":["CIN@CLE 12/06/2026 01:00PM ET"]*4,"Position":["QB","WR","RB","DST"],"Proj":[20.]*4,"Ceil":[30.]*4})
    c=load_context(p,"2026-12-06")
    assert len(c)==1
    assert c.iloc[0]["Move"]==-7
    assert c.iloc[0]["Pass adj %"]==pytest.approx(-8)
    a=apply_context(p,c)
    assert a.Proj.iloc[0]==pytest.approx(18.72)
    assert a.Proj.iloc[1]==pytest.approx(18.4)
    assert a.Proj.iloc[2]<20
    assert a.Proj.iloc[3]==20
    assert p.Proj.eq(20).all()

def test_newer_consensus_only_for_matching_slate():
    p=pd.DataFrame({"Game":["JAC@CHI"]})
    c=pd.DataFrame({"Team":["CHI","CHI"],"Opponent":["JAX","JAX"],"Commence Time UTC":["2026-12-06T18:00:00Z","2026-12-13T18:00:00Z"],"Snapshot UTC":["2026-12-06T14:30:00Z","2026-12-06T15:00:00Z"],"Game Total":[41.5,99.]})
    out=load_context(p,"2026-12-06",c)
    assert out.iloc[0]["Current"]==41.5
    assert out.iloc[0]["Opening"]==49.5
    assert key("JAC@CHI")==key("CHI@JAX")
    missing=load_context(p,"2026-12-20",c)
    assert pd.isna(missing.iloc[0]["Current"])
    assert missing.iloc[0]["Risk"]=="Unknown"
