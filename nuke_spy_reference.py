"""Session-only player reference parsing and blending for SPY."""
import numpy as np
import pandas as pd


def read_reference(source, slate_ids):
    """Accept canonical ID/Proj/Own and alternate Id/ProjPts/ProjOwn."""
    raw = pd.read_csv(source, dtype=str, encoding="utf-8-sig")
    aliases = {"id": "ID", "proj": "Proj", "projpts": "Proj",
               "own": "Own", "projown": "Own"}
    normalized = {}
    alternate = False
    for column in raw.columns:
        key = str(column).strip().lower()
        if key not in aliases:
            continue
        target = aliases[key]
        if target in normalized:
            raise ValueError(f"Multiple columns map to {target}.")
        normalized[target] = raw[column]
        alternate |= key in {"projpts", "projown"}
    ref = pd.DataFrame(normalized)
    if "ID" not in ref or not {"Proj", "Own"}.intersection(ref.columns):
        raise ValueError("Expected ID and at least one of Proj/ProjPts or Own/ProjOwn.")
    ref["ID"] = ref.ID.fillna("").str.strip()
    if ref.empty or ref.ID.eq("").any() or ref.ID.duplicated().any():
        raise ValueError("Expected nonempty, unique player IDs.")
    if not set(ref.ID).issubset(set(map(str, slate_ids))):
        raise ValueError("Reference contains IDs from another slate.")
    for col in ("Proj", "Own"):
        if col not in ref:
            continue
        ref[col] = pd.to_numeric(ref[col], errors="raise")
        if not np.isfinite(ref[col]).all() or (col == "Own" and not ref[col].between(0, 100).all()):
            raise ValueError(f"Invalid {col}; ownership must be in percentage points (0–100).")
    return ref.set_index("ID"), alternate


def blend_reference(players, reference, own_weight=0.7, proj_weight=0.0):
    """Blend by DraftKings ID, leaving unmatched rows and inactive filtering untouched."""
    if not 0 <= own_weight <= 1 or not 0 <= proj_weight <= 1:
        raise ValueError("Reference weights must be between zero and one.")
    out = players.copy()
    ids = out.ID.astype(str)
    old_proj = out.Proj.copy()
    for col, weight in (("Own", own_weight), ("Proj", proj_weight)):
        if col not in reference or weight == 0:
            continue
        values = ids.map(reference[col])
        present = values.notna()
        out.loc[present, col] = ((1-weight)*out.loc[present, col] + weight*values[present])
    out["Ceil"] += out.Proj - old_proj
    return out, int(ids.isin(reference.index).sum())
