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


def test_jan3_pittsburgh_starter_order_and_manual_alternatives():
    p=pd.DataFrame({"Name":["Will Howard","Drew Allar","Cooper Rush","Jameis Winston","J.J. McCarthy"],"Team":["PIT"]*3+["NYG"]*2,"Position":["QB"]*5,"Salary":[4800,4500,4000,4300,5000],"Status":[""]*5,"Auto Exclude":[False]*5})
    a,depth=annotate(p,"2027-01-03",{})
    options=starter_options(a,depth)
    assert a.loc[options["PIT"][0],"Name"]=="Drew Allar"
    assert a.loc[options["PIT"][1],"Name"]=="Will Howard"
    assert a.loc[options["NYG"][0],"Name"]=="Jameis Winston"
    available=a[a.Name.ne("Drew Allar")]
    assert available.loc[starter_options(available,depth)["PIT"][0],"Name"]=="Will Howard"
    _,other=annotate(p,"2027-01-10",{})
    assert not other
