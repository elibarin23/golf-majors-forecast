# 2027 Golf Majors Forecast

A model that rates every professional golfer from their past rounds and simulates the four 2027 men's majors to estimate each player's chance of winning.

**Live dashboard:** https://claude.ai/artifact/YVD1SpJAa3KWHT8iUV4kQq

## Results (as of Dec 17, 2026)

| Major | Course | Favorite | Win chance |
|---|---|---|---|
| Masters | Augusta National | Scottie Scheffler | 11.6% |
| PGA Championship | Fields Ranch East, PGA Frisco | Scottie Scheffler | 8.6% |
| U.S. Open | Pebble Beach | Scottie Scheffler | 8.5% |
| The Open | Old Course, St Andrews | Scottie Scheffler | 8.5% |

**Does it work?** I reran the model on all 24 majors from 2021 to 2026, using only data from 150 days before each one (the same lead time as this forecast):
- It gave the eventual winner an average **2.6%** chance, versus **0.76%** if every player had equal odds. That's about **3.4× better than random**.
- **11 of 24** winners were in the model's pre-tournament top 10.

## How it works

1. **Data:** 240,000+ rounds from the PGA Tour, LIV Golf and DP World Tour (2019–2026), pulled from ESPN's public scoreboards. ([src/fetch.py](src/fetch.py), [src/rounds.py](src/rounds.py))
2. **Skill ratings:** each round's score = how hard the course played that day − the player's skill + noise. This is solved with weighted alternating least squares. Players who meet at the majors connect the three tours, so a LIV player can be compared with a PGA Tour player. ([src/model.py](src/model.py))
3. **Course fit:** players get a small adjustment for past results at Augusta, Pebble Beach and St Andrews.
4. **Simulation:** each major is played 50,000 times, with each player's own consistency, a random "form this week," a cut and a playoff.
5. **Backtest and tuning:** settings were chosen by how well they predicted past majors. ([src/backtest.py](src/backtest.py))

## Interesting findings

- **Recent form matters less the further ahead you forecast.** For a major next week, a 4-month memory of form predicts best. For a major 5–7 months away, a 1-year memory is better, because hot streaks fade.
- **Course history is mostly noise.** Even at Augusta it improved predictions only slightly, so it's heavily dampened.
- **Streaky players win more than their average suggests.** A player whose scores swing more has more great weeks, and great weeks are what win majors.

## Data-cleaning problems solved

- Majors appear in both the PGA Tour and DP World Tour feeds, so rounds are de-duplicated by player, week and round.
- Playoff holes are stored as a fake "5th round," and unplayed rounds show up as 0. Both are removed.
- Team events (Zurich Classic, Ryder Cup) have team scores, not individual ones, so they are excluded.
- Older Masters are named "2019 Masters Tournament," so the major matching strips the year.
- Some older DP World events have no player IDs, so those records are skipped.

## Run it

```bash
python3 -m venv .venv && .venv/bin/pip install numpy pandas
cd src
../.venv/bin/python fetch.py        # download raw data (cached in data/raw/)
../.venv/bin/python rounds.py       # build data/rounds.csv
../.venv/bin/python backtest.py     # test on 2021-2026 majors -> output/backtest.json
../.venv/bin/python predict.py      # 2027 forecast -> output/predictions.json
../.venv/bin/python export_dash.py  # dashboard data files -> output/dash/
```

Or run all of them with `./run_all.sh`.

## Limitations

- The 2027 fields aren't set yet, so the model uses the top 90 (Masters) or top 156 (other majors) active players.
- It uses only score data, not shot-level stats like driving distance or putting.
- Multi-course events (Pebble Beach Pro-Am, Dunhill Links) mix courses within a round, which adds some noise.
