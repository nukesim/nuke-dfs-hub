"""Refresh the draft lab's factual eligibility and participation snapshot.

Only public PGA Tour pages and the existing leaderboard archive are read.
Probabilities live in the model; this script never labels a forecast a commitment.
Run with --cache-dir to reuse already fetched source pages/results.
"""
import argparse
import ast
import csv
from datetime import date
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
import io
import json
from pathlib import Path
import re
import unicodedata
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
PRIORITY = "https://www.pgatour.com/players/priority-rankings"
QUALIFIERS = "https://www.pgatour.com/article/news/golfbet/major-qualifiers"
ARCHIVE = "https://github.com/array-carpenter/golfastr/releases/download/leaderboards/leaderboards_{year}.csv"
ALIASES = {"krisventura": "kristofferventura", "zacharybauchou": "zachbauchou",
           "eugeniolopezchacarra": "eugeniochacarra", "benjaminjames": "benjames",
           "johnkeefer": "johnnykeefer"}


def words(s):
    return re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()).strip()


def key(s):
    n = words(s).replace(" ", "")
    return ALIASES.get(n, n)


def declaration(source, name):
    match = re.search(r"\b" + name + r"\s*=\s*", source)
    return json.JSONDecoder().raw_decode(source[match.end():])[0]


def next_queries(source):
    m = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', source)
    return json.loads(m[1])["props"]["pageProps"]["dehydratedState"]["queries"]


class Tables(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows, self.row, self.cell = [], None, None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.row = []
        if tag in ("td", "th") and self.row is not None:
            self.cell = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cell is not None:
            self.row.append(" ".join(self.cell).strip())
            self.cell = None
        if tag == "tr" and self.row is not None:
            self.rows.append(self.row)
            self.row = None


def status_kind(category):
    n = int(re.match(r"\d+", category)[0])
    if n <= 13 or n in (20, 21, 22, 29, 30):
        return "full"
    return {33: "101-110", 38: "111-125", 42: "126-150",
            36: "medical", 39: "medical", 40: "medical", 43: "medical"}.get(n, "limited")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache-dir", type=Path, required=True)
    ap.add_argument("--as-of", default=date.today().isoformat())
    args = ap.parse_args()
    cache = args.cache_dir
    cache.mkdir(parents=True, exist_ok=True)

    def get(name, url):
        path = cache / name
        if not path.exists():
            data = urllib.request.urlopen(url, timeout=40).read()
            path.write_bytes(data)
        return path.read_text()

    asset = ROOT / "assets/pga_bestball_2027.html"
    source = asset.read_text()
    players, events = declaration(source, "players"), declaration(source, "events")
    # Explicit aliases only; do not silently fuzzy-match golfer identities.
    by_name = {}
    for p in players:
        by_name.setdefault(key(p["n"]), []).append(p)

    def matched(name):
        matches = by_name.get(key(name), [])
        return matches[0] if len(matches) == 1 else None

    queries = next_queries(get("priority.html", PRIORITY))
    priority = next(q["state"]["data"] for q in queries if q["queryKey"][0] == "priorityRankings")
    if priority["year"] != 2027:
        raise ValueError("Refusing a priority list for a different season")
    directory = next(q["state"]["data"]["players"] for q in queries if q["queryKey"][0] == "playerDirectory")
    lookup = {key(p["displayName"]): {"id": p["id"], "name": p["displayName"]} for p in directory}
    statuses = {}
    for category in priority["categories"]:
        for row in category["players"]:
            p = matched(row["displayName"])
            if not p:
                continue
            # First category is the player's highest priority.
            statuses.setdefault(p["id"], {"category": category["displayName"],
                                         "kind": status_kind(category["displayName"]),
                                         "tourId": row["playerId"]})
            lookup.setdefault(key(row["displayName"]), {"id": row["playerId"], "name": row["displayName"]})
    if len(statuses) < 150:
        raise ValueError("Incomplete priority list")

    tables = Tables()
    tables.feed(get("qualifiers.html", QUALIFIERS))
    sig = [e["id"] for e in events if e["type"] == "Signature"]
    codes = {"SE": sig, "TPC": ["players"], "MAS": ["masters"], "PGA": ["pga"], "US": ["usopen"], "OPEN": ["open"]}
    qualifiers = {}
    for row in tables.rows:
        if len(row) != 2 or not (p := matched(row[0])):
            continue
        code_list = re.findall(r"\b(?:SE|TPC|MAS|PGA|US|OPEN)\b", row[1].split("(")[0])
        if code_list:
            qualifiers[p["id"]] = sorted({event for code in code_list for event in codes[code]})
    if len(qualifiers) < 100:
        raise ValueError("Incomplete qualifier table")

    tree = ast.parse((ROOT / "pga_bestball_history.py").read_text())
    aliases = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "ALIASES" for t in n.targets))

    def event_key(name):
        name = words(name)
        if "dp world" in name:
            return None
        return next((event for event, patterns in aliases.items() if any(pattern in name for pattern in patterns)), None)

    histories = []
    for year in (2025, 2026):
        rows = list(csv.DictReader(io.StringIO(get(f"archive-{year}.csv", ARCHIVE.format(year=year)))))
        fields, attendance = {}, {}
        for r in rows:
            event = event_key(r["tournament_name"])
            pos, score = r["position"].strip().upper(), r["total_score"]
            started = bool(re.fullmatch(r"T?\d+(?:\.0)?", pos) or pos in ("CUT", "MC", "MDF") or (score and float(score) > 0))
            if not event or not started:
                continue
            fields.setdefault(event, set()).add(key(r["player_name"]))
            if p := matched(r["player_name"]):
                attendance.setdefault(p["id"], set()).add(event)
        minimum = {"tour": 25, "bmw": 40, "stjude": 60, "masters": 65, "zurich": 100}
        minimum.update({e: 55 for e in sig})
        available = sorted(e for e, names in fields.items() if len(names) >= minimum.get(e, 85))
        if len(available) < 25:
            raise ValueError(f"Incomplete {year} archive")
        histories.append({"year": year, "available": available, "players": {pid: sorted(es.intersection(available)) for pid, es in attendance.items()}, "source": ARCHIVE.format(year=year)})

    failures = []

    def profile(p):
        who = lookup.get(key(p["n"]))
        if not who:
            return p["id"], None, "No unique official player match"
        slug = words(who["name"]).replace(" ", "-")
        url = f'https://www.pgatour.com/player/{who["id"]}/{slug}/results?season=2026'
        try:
            raw = cache / (who["id"] + ".json")
            if raw.exists():
                result = json.loads(raw.read_text())["results"]
            else:
                qs = next_queries(get(who["id"] + ".html", url))
                results = [q["state"]["data"] for q in qs if q["queryKey"][0] == "playerProfileResults"]
                results = [r for r in results if any(o["value"] == "2026" and o.get("selected") for pill in r.get("resultPills", []) if pill.get("queryArg") == "season" for o in pill["options"])]
                if not results:
                    raise ValueError("No validated 2026 PGA Tour results; rookie history may be unavailable")
                result = results[-1]
                raw.write_text(json.dumps({"results": result}))
            played = set()
            for group in result.get("resultsData", []):
                for r in group.get("data", []):
                    f = r.get("fields", [])
                    if len(f) < 4 or not str(r.get("tournamentId", "")).startswith("R2026"):
                        continue
                    if f[2] in ("WD", "DQ") and not any(str(v).isdigit() and float(v) > 0 for v in f[3:7]):
                        continue
                    if event := event_key(f[1]):
                        played.add(event)
            highlights = result.get("summaryData", {}).get("summaryData", {}).get("careerHighlights", [])
            def number(title):
                value = next((x["data"] for x in highlights if x.get("title") == title), None)
                return int(value.replace(",", "")) if value and value.replace(",", "").isdigit() else None
            return p["id"], {"source": url, "played": sorted(played), "owgr": number("World Rank (OWGR)"), "fallRank": number("FedExCup Fall Standings"), "regularRank": number("FedExCup Standings"), "wins": number("Wins (2026)")}, None
        except Exception as exc:
            return p["id"], None, str(exc)

    profiles = {}
    # Use the currently published market, not the December 7 baseline columns.
    market_start = re.search(r"const publishedADP=\{date:.*?values:\s*", source).end()
    market = json.JSONDecoder().raw_decode(source[market_start:])[0]
    draftable = [p for p in players if isinstance(market.get(p["id"]), (int, float)) and market[p["id"]] > 0]
    with ThreadPoolExecutor(max_workers=8) as pool:
        for pid, data, failure in pool.map(profile, draftable):
            if data:
                profiles[pid] = data
            else:
                failures.append({"id": pid, "reason": failure})
    if len(profiles) < len(draftable) * .9:
        raise ValueError("Too few verified player result pages")
    snapshot = {"asOf": args.as_of, "priorityThrough": priority["throughText"],
                "sources": {"priority": PRIORITY, "qualifiers": QUALIFIERS},
                "statuses": statuses, "qualifiers": qualifiers, "history": histories,
                "profiles": profiles, "failures": failures}
    target = ROOT / "data/pga_bestball_research_2027.json"
    target.write_text(json.dumps(snapshot, ensure_ascii=True, separators=(",", ":")) + "\n")
    marker = "/*NUKE_RESEARCH_2027*/ "
    if marker in source:
        start = source.index(marker) + len(marker)
        _, length = json.JSONDecoder().raw_decode(source[start:])
        source = source[:start] + json.dumps(snapshot, ensure_ascii=True, separators=(",", ":")) + source[start + length:]
        asset.write_text(source)
    print(f"Saved {len(statuses)} status matches, {len(qualifiers)} qualifier matches, {len(profiles)}/{len(draftable)} official 2026 player histories; {len(failures)} explicit gaps.")


if __name__ == "__main__":
    main()
