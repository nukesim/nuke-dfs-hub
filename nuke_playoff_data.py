"""Load only supplied player data and the attributed playoff snapshot."""
from pathlib import Path
import csv
import json
import math


def load_playoff_payload(assets):
    assets = Path(assets)
    payload = json.loads((assets / "nfl_playoff_2026_bracket.json").read_text())
    names = {t["name"]: t["code"] for t in payload["allTeams"]}
    players, seen = [], set()
    def number(value):
        try:
            n = float(value)
            return n if math.isfinite(n) else None
        except (TypeError, ValueError):
            return None
    with (assets / "nfl_playoff_2026_adp.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = csv.DictReader(f)
        required = {"playerId", "firstName", "lastName", "slotName", "teamName", "adp", "projectedPoints"}
        if not required.issubset(rows.fieldnames or []):
            raise ValueError("The playoff ADP file is missing required columns.")
        for row in rows:
            pid, pos = row["playerId"].strip(), row["slotName"].strip()
            name = (row["firstName"] + " " + row["lastName"]).strip()
            if not pid or pid in seen or not name or pos not in ("QB", "RB", "W/T"):
                continue
            seen.add(pid)
            adp, points = number(row["adp"]), number(row["projectedPoints"])
            players.append(dict(id=pid, name=name, pos=pos,
                                team=names.get(row["teamName"].strip(), ""),
                                teamName=row["teamName"],
                                adp=adp if adp is not None and adp > 0 else None,
                                points=max(0, points or 0)))
    if not players:
        raise ValueError("No valid playoff players were loaded.")
    payload["players"] = players
    return payload


def render_playoff_html(assets):
    assets = Path(assets)
    html = (assets / "nfl_playoff_2026.html").read_text(encoding="utf-8")
    engine = (assets / "nfl_playoff_engine.js").read_text(encoding="utf-8")
    data = json.dumps(load_playoff_payload(assets), ensure_ascii=True, allow_nan=False).replace("<", "\\u003c")
    for marker, value in (("/*NUKE_PLAYOFF_ENGINE*/", engine), ("/*NUKE_PLAYOFF_DATA*/ null", data)):
        if html.count(marker) != 1:
            raise ValueError("Missing or duplicate playoff dashboard marker.")
        html = html.replace(marker, value, 1)
    return html
