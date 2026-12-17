"""Flatten raw ESPN scoreboards into one row per player-round: data/rounds.csv

Cleaning rules (each is a talking point about messy data):
- Skip team events (Zurich Classic, Ryder Cup, etc.): their scores aren't individual.
- Keep only rounds 1-4; ESPN stores playoff holes as a 5th "round".
- Keep only plausible 18-hole scores (55-95); unplayed rounds show up as 0.
- Majors appear in both the PGA Tour and DP World Tour feeds, so dedupe on
  (player, event week, round): nobody plays two events in the same week.
"""
import csv
import re
import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "rounds.csv"

TEAM_EVENTS = ("zurich", "ryder cup", "presidents cup", "grant thornton", "qbe shootout",
               "pnc championship", "hero cup", "team cup", "world cup")
MAJORS = {"masters tournament": "Masters", "pga championship": "PGA Championship",
          "u.s. open": "U.S. Open", "the open": "The Open"}
LEAGUE_PRIORITY = {"pga": 0, "liv": 1, "eur": 2}


def major_of(name: str, league: str):
    n = re.sub(r"^\d{4}\s+", "", name.lower().strip())  # "2019 Masters Tournament"
    if league == "pga" and n in MAJORS:
        return MAJORS[n]
    if league == "pga" and n.startswith("the open"):
        return "The Open"
    return ""


def main():
    seen = {}
    for path in sorted(RAW.glob("*.json"), key=lambda p: LEAGUE_PRIORITY[p.stem.split("_")[0]]):
        league = path.stem.split("_")[0]
        for ev in json.loads(path.read_text()).get("events", []):
            name = ev.get("name", "")
            if not ev.get("competitions"):
                continue
            if any(t in name.lower() for t in TEAM_EVENTS):
                continue
            if ev.get("status", {}).get("type", {}).get("name") != "STATUS_FINAL":
                continue
            comp = ev["competitions"][0]
            players = comp.get("competitors") or []
            if len(players) < 20 or any(c.get("type") != "athlete" for c in players):
                continue
            start = date.fromisoformat(ev["date"][:10])
            week = start.isocalendar()[:2]
            for c in players:
                pid = c.get("id")
                if not pid:
                    continue  # some older DP World events have no player IDs or round scores
                pname = c["athlete"]["displayName"]
                for ls in c.get("linescores", []):
                    rnd, val = ls.get("period"), ls.get("value")
                    if rnd not in (1, 2, 3, 4) or val is None or not 55 <= val <= 95:
                        continue
                    key = (pid, week, rnd)
                    if key in seen:
                        continue
                    seen[key] = dict(player_id=pid, player=pname, league=league, event_id=ev["id"],
                                     event=name, major=major_of(name, league),
                                     date=start.isoformat(), round=rnd, score=int(val))
    rows = sorted(seen.values(), key=lambda r: (r["date"], r["event_id"], r["round"]))
    with OUT.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    events = {r["event_id"] for r in rows}
    print(f"{len(rows):,} player-rounds, {len(events)} events, "
          f"{len({r['player_id'] for r in rows}):,} players -> {OUT}")


if __name__ == "__main__":
    main()
