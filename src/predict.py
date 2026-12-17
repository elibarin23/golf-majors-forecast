"""2027 major championship forecast -> output/predictions.json"""
import json

import pandas as pd

from model import CUT, Params, ROOT, course_fit, fit_ratings, load_rounds, simulate

MAJORS_2027 = [
    dict(major="Masters", course="Augusta National", location="Augusta, GA", dates="Apr 8–11, 2027",
         field_size=90, history="Every Masters since 2019"),
    dict(major="PGA Championship", course="Fields Ranch East, PGA Frisco", location="Frisco, TX",
         dates="May 20–23, 2027", field_size=156, history="None — first major at this course"),
    dict(major="U.S. Open", course="Pebble Beach Golf Links", location="Pebble Beach, CA",
         dates="Jun 17–20, 2027", field_size=156, history="AT&T Pebble Beach Pro-Am + 2019 U.S. Open"),
    dict(major="The Open", course="Old Course, St Andrews", location="St Andrews, Scotland",
         dates="July 2027", field_size=156, history="Dunhill Links + 2022 Open at St Andrews"),
]
N_SIMS = 50_000


def main():
    rounds = load_rounds()
    as_of = rounds.date.max() + pd.Timedelta(days=1)
    p = Params()
    ratings, scored = fit_ratings(rounds, as_of, p)

    # Who's realistically in a 2027 major field: active in the last 12 months
    recent = rounds[rounds.date >= as_of - pd.Timedelta(days=365)]
    tour = recent.groupby("player_id").league.agg(lambda s: s.value_counts().idxmax())
    ratings["tour"] = tour.reindex(ratings.index).map({"pga": "PGA Tour", "liv": "LIV", "eur": "DP World"})
    pool = ratings[(ratings.rounds_12m >= 16)].sort_values("skill", ascending=False)

    out = {"as_of": as_of.date().isoformat(), "n_sims": N_SIMS,
           "data": {"rounds": int(len(rounds)), "events": int(rounds.event_id.nunique()),
                    "players": int(rounds.player_id.nunique()),
                    "first": rounds.date.min().date().isoformat(), "last": rounds.date.max().date().isoformat()},
           "majors": []}

    for m in MAJORS_2027:
        field = pool.head(m["field_size"]).copy()
        field["fit"] = course_fit(scored, m["major"], p).reindex(field.index).fillna(0)
        probs = simulate(field, N_SIMS, CUT[m["major"]], p).join(field)
        probs = probs.sort_values("win", ascending=False)
        top = probs.head(25)
        out["majors"].append({**m, "players": [
            dict(player=r.player, tour=r.tour, win=round(r.win, 4), top5=round(r.top5, 4),
                 top10=round(r.top10, 4), make_cut=round(r.make_cut, 4),
                 skill=round(r.skill, 2), fit=round(r.fit, 2))
            for r in top.itertuples()]})
        print(f"\n{m['major']} @ {m['course']}")
        for r in top.head(10).itertuples():
            print(f"  {r.player:24s} {r.tour:9s} win {r.win:5.1%}  top10 {r.top10:5.1%}  skill {r.skill:+.2f}  fit {r.fit:+.2f}")

    out["ratings"] = [dict(player=r.player, tour=r.tour, skill=round(r.skill, 2), sd=round(r.sd, 2),
                           rounds_12m=int(r.rounds_12m)) for r in pool.head(40).itertuples()]

    # Skill trajectories for the current top 8, rated at the start of each quarter
    top_ids = list(pool.head(8).index)
    dates = pd.date_range("2022-01-01", as_of, freq="QS")
    traj = {pid: [] for pid in top_ids}
    for d in list(dates) + [as_of]:
        r, _ = fit_ratings(rounds, d, p)
        for pid in top_ids:
            traj[pid].append(round(float(r.skill.get(pid, float("nan"))), 2))
    out["trajectory"] = {"dates": [d.date().isoformat() for d in list(dates) + [as_of]],
                         "players": [dict(player=pool.player[pid], tour=pool.tour[pid], skill=traj[pid])
                                     for pid in top_ids]}

    out["backtest"] = json.loads((ROOT / "output" / "backtest.json").read_text())
    (ROOT / "output" / "predictions.json").write_text(json.dumps(out, indent=1))
    print("\n->", ROOT / "output" / "predictions.json")


if __name__ == "__main__":
    main()
