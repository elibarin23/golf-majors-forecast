"""Download season scoreboards (every event, every player, every round) from ESPN's public golf feed.

Leagues: PGA Tour ("pga"), LIV Golf ("liv"), DP World Tour ("eur").
Raw JSON is cached in data/raw/ so re-runs don't hit the network.
"""
import json
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
URL = "https://site.api.espn.com/apis/site/v2/sports/golf/{league}/scoreboard?dates={year}"

LEAGUES = ["pga", "liv", "eur"]
YEARS = range(2019, 2027)


def fetch(league: str, year: int, refresh: bool = False) -> Path:
    out = RAW / f"{league}_{year}.json"
    if out.exists() and not refresh:
        return out
    # curl uses the OS certificate store (python.org Python on macOS often has none)
    body = subprocess.run(["curl", "-sf", "--max-time", "60", "-A", "golf-majors-model/1.0",
                           URL.format(league=league, year=year)],
                          check=True, capture_output=True).stdout
    data = json.loads(body)
    out.write_text(json.dumps(data))
    time.sleep(0.5)
    return out


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    for league in LEAGUES:
        for year in YEARS:
            if league == "liv" and year < 2022:
                continue  # LIV Golf began in 2022
            p = fetch(league, year, refresh=(year == 2026))
            n = len(json.loads(p.read_text()).get("events", []))
            print(f"{league} {year}: {n} events")


if __name__ == "__main__":
    main()
