import itertools
import numpy as np
from nuke_pga_portfolio import generate_pga_candidates, automatic_exposure_caps

def test_hero_small_pool():
    sal=np.array([14200,10000,9500,9300,8900,8700,8500,8200,8000,7800,7700,7500,7400,7300,7100,6800,6500,6400,6200,6000])
    own=np.full(20,30.)
    ids=np.arange(20)
    candidates=generate_pga_candidates(ids,sal,sal/100,own,5000,49600,42)
    assert len(candidates)==1356
    assert len({tuple(sorted(c["idx"])) for c in candidates})==1356
    assert all(49600<=c["salary"]<=50000 for c in candidates)
    locked=generate_pga_candidates(ids,sal,sal/100,own,5000,49600,42,locked_ids=[0],excluded_ids=[19])
    assert all(0 in c["idx"] and 19 not in c["idx"] for c in locked)
    assert sum(automatic_exposure_caps(sal,sal/100,np.ones(20),own))>=600
