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

def test_week15_main_slate_context():
    games = ["DAL@LAR","CIN@CAR","ATL@WAS","MIA@GB","BAL@PIT","IND@TEN","JAX@HOU","CLE@NYG","NYJ@ARI","NO@TB","DEN@LV"]
    p = pd.DataFrame({"Game": games, "Position": ["WR"]*len(games), "Proj":[20.]*len(games), "Ceil":[30.]*len(games)})
    c = load_context(p, "2026-12-20").set_index("Game")
    assert len(c) == 11
    assert not c[["Opening", "Current", "Rain in", "Rain %", "Wind mph", "Gust mph", "Weather", "Risk", "Pass adj %"]].isna().any().any()
    assert c.at["CIN@CAR", "Move"] == 5.5
    assert c.at["JAX@HOU", "Move"] == -7
    assert c.at["JAX@HOU", "Pass weather %"] == 0
    assert c.at["MIA@GB", "Rain in"] == pytest.approx(0.01)
    assert c.at["MIA@GB", "Pass adj %"] == -2
    assert c.at["DEN@LV", "Pass weather %"] == 0
    a = apply_context(p, c.reset_index()).set_index("Game")
    assert a.at["MIA@GB", "Proj"] == pytest.approx(19.6)
    assert a.at["CIN@CAR", "Proj"] > 20
    assert a.at["JAX@HOU", "Proj"] < 20
    assert c.at["MIA@GB", "Odds source"] == "MySportsWeather opener / NUKE consensus"


def test_january_3_main_slate_context():
    games = ["DET@CHI","SEA@CAR","NYG@DAL","PHI@SF","BUF@MIA","NO@ATL","PIT@TEN","LAR@TB","LV@ARI","IND@CLE","MIN@NYJ"]
    p = pd.DataFrame({"Game": games})
    c = load_context(p, "2027-01-03").set_index("Game")
    assert len(c) == 11
    assert not c[["Opening", "Current", "Rain %", "Wind mph", "Gust mph", "Weather", "Risk", "Pass adj %"]].isna().any().any()
    assert c.at["PHI@SF", "Move"] == -5
    assert c.at["PHI@SF", "Pass adj %"] == pytest.approx(-5/46.5*35)
    assert pd.isna(c.at["PHI@SF", "Rain in"])
    assert c.at["NYG@DAL", "Pass weather %"] == 0
    assert c.at["DET@CHI", "Move"] == -3
    assert c.at["NO@ATL", "Odds source"] == "MySportsWeather opener / DraftKings via CLEATZ"
