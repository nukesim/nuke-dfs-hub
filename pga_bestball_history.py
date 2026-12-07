"""Historical participation evidence for NUKE PGA Bestball.
Source: golfastr's public ESPN leaderboard archives (2025 and 2026).
Only aggregate, matched event attendance is sent to the draft lab.
"""
import io
import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
import requests
import streamlit as st

SOURCE = "https://github.com/array-carpenter/golfastr/releases/download/leaderboards/leaderboards_{year}.csv"
# 2027 event IDs; Sentry is now the Torrey Pines stop, GO is the Wyndham successor.
# Napa is a fall-to-summer venue proxy, handled at reduced weight by the UI model.
ALIASES = {
    "am": ["american express"], "sentry": ["farmers insurance open"],
    "pebble": ["pebble beach pro am"], "phoenix": ["phoenix open"],
    "genesis": ["genesis invitational"], "cognizant": ["cognizant classic"],
    "cadillac": ["cadillac championship"], "players": ["the players championship"],
    "arnold": ["arnold palmer invitational"], "houston": ["houston open"],
    "valero": ["valero texas open"], "masters": ["masters tournament", "the masters"],
    "heritage": ["rbc heritage"], "zurich": ["zurich classic"],
    "cj": ["byron nelson"], "valspar": ["valspar championship"],
    "truist": ["truist championship"], "myrtle": ["myrtle beach classic"],
    "pga": ["pga championship"], "schwab": ["charles schwab challenge"],
    "memorial": ["memorial tournament"], "canadian": ["canadian open"],
    "usopen": ["u s open", "us open"], "travelers": ["travelers championship"],
    "deere": ["john deere classic"], "scottish": ["scottish open"],
    "isco": ["isco championship"], "open": ["the open championship"],
    "corales": ["corales puntacana"], "3m": ["3m open"],
    "sompo": ["procore championship", "fortinet championship", "sompo napa"],
    "go": ["wyndham championship"], "stjude": ["fedex st jude championship"],
    "bmw": ["bmw championship"], "tour": ["tour championship"],
}
def words(x):
    x = unicodedata.normalize("NFKD", str(x)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", x).strip()
def name_key(x):
    return words(x).replace(" ", "")
def event_key(x):
    w = words(x)
    # Avoid treating DP World Tour Championship as the PGA Tour finale.
    if "dp world" in w:
        return None
    for key, patterns in ALIASES.items():
        if any(p in w for p in patterns):
            return key
    return None
def parse_season(frame, year):
    need = {"player_name", "tournament_name", "tournament_id", "position", "total_score"}
    if not need.issubset(frame.columns):
        raise ValueError("Leaderboard schema changed")
    frame = frame.copy()
    frame["event"] = frame["tournament_name"].map(event_key)
    frame["person"] = frame["player_name"].map(name_key)
    frame = frame[frame["person"].ne("") & frame["person"].ne("nan")]
    # Numeric finishing position or missed cut establishes participation.
    # WD/DQ is counted only when a nonzero recorded stroke total establishes a start.
    pos = frame["position"].astype(str).str.strip().str.upper()
    score = pd.to_numeric(frame["total_score"], errors="coerce")
    frame["started"] = (score.gt(0) | pos.str.fullmatch(r"T?\d+(?:\.0)?", na=False) | pos.isin(["CUT", "MC", "MDF"]))
    mapped = frame[frame["event"].notna() & frame["started"]]
    counts = mapped.groupby("event")["person"].nunique().to_dict()
    # Do not infer nonparticipation from incomplete or undersized source fields.
    min_fields = {"tour": 25, "bmw": 40, "stjude": 60, "pebble": 55, "genesis": 55,
                  "cadillac": 55, "arnold": 55, "heritage": 55, "truist": 55,
                  "memorial": 55, "travelers": 55, "masters": 65, "zurich": 100}
    available = sorted(e for e,n in counts.items() if n >= min_fields.get(e, 85))
    if len(available) < 25:
        raise ValueError(f"Only {len(available)} comparable events; refusing incomplete archive")
    # At least one verified start is needed for matching. Zero starts for unmatched names
    # are never inferred from absence. Limit annual starts to recognized comparable events.
    hist = mapped[mapped["event"].isin(available)].groupby("person")["event"].agg(lambda x: sorted(set(x))).to_dict()
    return {"year": year, "available": available, "players": hist, "field_counts": {e:int(counts[e]) for e in available},
            "source": SOURCE.format(year=year)}
def fetch_season(year):
    response = requests.get(SOURCE.format(year=year), timeout=(5, 15))
    response.raise_for_status()
    if len(response.content) < 50_000 or len(response.content) > 5_000_000:
        raise ValueError("Unexpected archive size")
    return parse_season(pd.read_csv(io.BytesIO(response.content)), year)

@st.cache_data(ttl=86400, show_spinner=False)
def historical_payload():
    records, errors = [], []
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = {y:pool.submit(fetch_season,y) for y in (2025,2026)}
        for y,f in futures.items():
            try:
                records.append(f.result())
            except Exception as exc:
                errors.append(f"{y}: {type(exc).__name__}: {str(exc)[:140]}")
    return {"seasons":records,"errors":errors}
