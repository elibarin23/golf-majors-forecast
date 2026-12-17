"""Turn output/predictions.json into the dashboard's data files: output/dash/*.json, each {rows, meta}."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = Path(__file__).resolve().parent
OUT = ROOT / "output" / "dash"


def code(*names):
    return [dict(label=n, value=(SRC / n).read_text(), type="code", lang="python") for n in names]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    pred = json.loads((ROOT / "output" / "predictions.json").read_text())
    d = pred["data"]
    data_note = dict(label="Input", value=f"ESPN public golf scoreboards (PGA Tour, LIV, DP World Tour), "
                                          f"{d['first']} to {d['last']}: {d['rounds']:,} player-rounds, "
                                          f"{d['events']} events, {d['players']:,} players")
    common = [data_note, dict(label="Rated as of", value=pred["as_of"]),
              dict(label="Simulations per major", value=str(pred["n_sims"]))]

    forecast, majors = [], []
    for m in pred["majors"]:
        for i, p in enumerate(m["players"], 1):
            forecast.append(dict(major=m["major"], rank=i, **p))
        fav = m["players"][0]
        majors.append(dict(major=m["major"], course=m["course"], location=m["location"], dates=m["dates"],
                           field_size=m["field_size"], course_history=m["history"],
                           favorite=fav["player"], favorite_win=fav["win"]))

    traj = [dict(date=dt, player=p["player"], tour=p["tour"], skill=s)
            for p in pred["trajectory"]["players"][:6]
            for dt, s in zip(pred["trajectory"]["dates"], p["skill"]) if s == s]

    bt = pred["backtest"]
    bt_rows = [dict(date=r["date"], year=r["year"], major=r["major"], winner=r["winner"],
                    winner_prob=round(r["winner_prob"], 4), winner_rank=r["winner_rank"],
                    equal_odds=round(r["uniform_prob"], 4), field_size=r["field_size"],
                    favorite=r["favorite"], favorite_prob=round(r["favorite_prob"], 4))
               for r in bt["majors"]]
    s = bt["summary"]
    bt_summary = [dict(majors=s["majors"], winners_in_top10=s["winners_in_top10"],
                       winners_in_top20=s["winners_in_top20"], median_winner_rank=s["median_winner_rank"],
                       avg_winner_prob=round(s["avg_winner_prob"], 4), avg_equal_odds=round(s["avg_uniform_prob"], 4),
                       forecast_lead_days=s["horizon_days"])]

    files = {
        "forecast": (forecast, code("predict.py", "model.py")),
        "majors": (majors, code("predict.py")),
        "ratings": (pred["ratings"], code("model.py", "predict.py")),
        "trajectory": (traj, code("predict.py", "model.py")),
        "backtest": (bt_rows, code("backtest.py", "model.py")),
        "backtest_summary": (bt_summary, code("backtest.py")),
    }
    for name, (rows, meta) in files.items():
        (OUT / f"{name}.json").write_text(json.dumps({"rows": rows, "meta": common + meta + code("export_dash.py")}))
        print(f"{name}: {len(rows)} rows")


if __name__ == "__main__":
    main()
