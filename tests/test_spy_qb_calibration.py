import pandas as pd
import pytest
from nuke_spy_qb_calibration import calibrate_qb_ownership

def mock_pool():
    names = ["Jameis Winston","Josh Allen","Drew Allar","Spencer Rattler","Dak Prescott","Fernando Mendoza","Shedeur Sanders","Brock Purdy","Caleb Williams","Matthew Stafford","Anthony Richardson Sr.","Daniel Jones","Sam Darnold","Carson Beck","Bryce Young","Kirk Cousins","Jared Goff","Kyle McCord","Baker Mayfield","Geno Smith","Cam Ward","Tanner McKee","Test Runner"]
    teams = ["NYG","BUF","PIT","NO","DAL","LV","CLE","SF","CHI","LAR","IND","ATL","SEA","ARI","CAR","MIN","DET","MIA","TB","NYJ","TEN","PHI","PIT"]
    return pd.DataFrame({"Name":names,"Team":teams,"Position":["QB"]*22+["RB"],"Own":[100/22]*22+[17.],"Proj":[18.]*23})

def test_current_qb_threshold_and_ownership_mass():
    p=mock_pool()
    out,applied=calibrate_qb_ownership(p,"2027-01-03")
    assert applied
    q=out[out.Position.eq("QB")]
    assert q.Own.sum()==pytest.approx(100)
    assert set(q.loc[q.Own>=10,"Name"])=={"Jameis Winston","Josh Allen"}
    assert 3.5<q.loc[q.Name.eq("Drew Allar"),"Own"].item()<4.5
    assert out.iloc[-1].Own==17 and out.Proj.equals(p.Proj)
    assert p.Own.iloc[0]==pytest.approx(100/22)

def test_dated_fallback_and_manual_replacement():
    p=mock_pool()
    out,applied=calibrate_qb_ownership(p,"2027-01-10")
    assert not applied and out.equals(p)
    changed=p[p.Name.ne("Jameis Winston")]
    out,applied=calibrate_qb_ownership(changed,"2027-01-03")
    assert not applied and out.equals(changed)
    changed=p.copy(); changed.loc[changed.Name.eq("Drew Allar"),"Name"]="Will Howard"
    out,applied=calibrate_qb_ownership(changed,"2027-01-03")
    assert applied and "Drew Allar" not in out.Name.tolist()
    assert out.loc[out.Position.eq("QB"),"Own"].sum()==pytest.approx(100)
