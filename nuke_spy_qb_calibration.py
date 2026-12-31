"""Early-week, slate-scoped QB ownership calibration for SPY.

The inputs are rounded NUKE modeling tiers, not a stored external projection file.
New salary slates and changed chalk-QB starter scenarios fall back to the model.
"""
import re
import numpy as np

DATE = "2027-01-03"
CHALK = {("NYG", "jameiswinston"): 33.0, ("BUF", "joshallen"): 11.0}
CAP = 9.8
# Broad field-interest tiers based on this week's benchmark and current starter roles.
# The non-chalk tier weights are normalized to the remaining QB ownership mass.
TIERS = (
    (9.0, {"spencerrattler", "dakprescott"}),
    (6.0, {"fernandomendoza"}),
    (4.5, {"shedeursanders"}),
    (4.0, {"drewallar"}),
    (3.0, {"brockpurdy", "calebwilliams", "matthewstafford", "anthonyrichardsonsr", "danieljones"}),
    (1.25, {"samdarnold", "carsonbeck", "bryceyoung"}),
    (0.7, {"kirkcousins", "jaredgoff", "kylemccord", "bakermayfield", "genosmith", "camward", "tannermckee"}),
)
WEIGHTS = {name: weight for weight, names in TIERS for name in names}


def _key(name):
    return re.sub(r"[^a-z0-9]", "", str(name).lower())


def calibrate_qb_ownership(players, slate_date):
    """Return (players, applied). Never change points, non-QBs, or another slate."""
    if str(slate_date) != DATE:
        return players, False
    out = players.copy()
    q = out.loc[out.Position.eq("QB")]
    keys = list(zip(q.Team.astype(str).str.upper(), q.Name.map(_key)))
    if any(key not in keys for key in CHALK):
        # A missing chalk starter makes the dated ownership assumptions stale.
        return players, False
    anchors = np.array([CHALK.get(k, 0.0) for k in keys], dtype=float)
    rest = np.flatnonzero(anchors == 0)
    budget = 100.0 - anchors.sum()
    if len(rest)*CAP < budget:
        return players, False
    baseline = q.Own.to_numpy(float)
    weights = np.array([WEIGHTS.get(k[1], np.clip(baseline[i], .25, 5.0)) for i,k in enumerate(keys)])
    # Cap the non-chalk distribution without losing total ownership mass.
    allocation = anchors.copy()
    free = rest.copy()
    while len(free):
        shares = weights[free]/weights[free].sum()*budget
        clipped = shares > CAP
        if not clipped.any():
            allocation[free] = shares
            break
        capped = free[clipped]
        allocation[capped] = CAP
        budget -= CAP*len(capped)
        free = free[~clipped]
    out.loc[q.index, "Own"] = allocation
    return out, True
