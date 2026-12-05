import pandas as pd
from nuke_spy_news import annotate, starter_options, name_key

def test_week13_injury_snapshot_and_replacement():
    p=pd.DataFrame({"Name":["Michael Penix Jr.","Andy Dalton","Carson Beck","Kedon Slovis","Josh Johnson","Jahan Dotson"],"Team":["ATL","ATL","ARI","ARI","ARI","ATL"],"Position":["QB","QB","QB","QB","QB","WR"],"Salary":[5100,4000,4600,4100,4100,3000],"Status":["","","D","","",""],"Auto Exclude":[False]*6})
    a,depth=annotate(p,"2026-12-06",{})
    assert a.loc[0,"SPY Status"]=="QUESTIONABLE"
    assert a.loc[2,"SPY Excluded"]
    assert a.loc[5,"SPY Excluded"]
    available=a[~a["SPY Excluded"]]
    assert available.loc[starter_options(available,depth)["ARI"][0],"Name"]=="Kedon Slovis"
    assert available.loc[starter_options(available,depth)["ATL"][1],"Name"]=="Andy Dalton"
    a,_=annotate(p,"2026-12-06",{("ATL",name_key("Michael Penix Jr.")):("OUT","2026-12-05T17:00:00Z")})
    assert a.loc[0,"SPY Excluded"]
    a,_=annotate(p,"2026-12-13",{})
    assert not a.loc[5,"SPY Excluded"]
