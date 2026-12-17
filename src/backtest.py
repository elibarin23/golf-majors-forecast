"""Honest test: predict every major 2021-2026 using only data from before it teed off.

Metrics
- log loss: -ln(probability the model gave the actual winner). Lower is better.
- winner's pre-tournament rank in the model.
Compared against a "coin flip" baseline that gives every player in the field equal odds.
"""
import itertools
import json
import sys

import numpy as np
import pandas as pd

from model import CUT, Params, course_fit, fit_ratings, load_rounds, simulate, ROOT


def major_events(rounds):
    m = rounds[(rounds.major != "") & (rounds.date >= "2021-01-01")]
    return m.groupby(["event_id", "major", "event"]).date.min().reset_index().sort_values("date")


def run(rounds, p: Params, n_sims=5000, detail=False, horizon_days=0):
    """horizon_days: pretend we're forecasting this many days before the major."""
    out = []
    for ev in major_events(rounds).itertuples():
        ratings, scored = fit_ratings(rounds, ev.date - pd.Timedelta(days=horizon_days), p)
        er = rounds[rounds.event_id == ev.event_id]
        field_ids = er[er["round"] == 1].player_id.unique()
        totals = er.groupby("player_id").agg(score=("score", "sum"), n=("score", "size"))
        winner = totals[totals.n == 4].score.idxmin()

        field = ratings.reindex(field_ids)
        unknown = field.skill.isna()
        # players with no prior data (amateurs, club pros): rate them as weak, high-variance
        field.loc[unknown, "skill"] = ratings.skill.quantile(0.10)
        field.loc[unknown, "sd"] = ratings.sd.median() + 0.3
        field["fit"] = course_fit(scored, "Masters", p).reindex(field.index).fillna(0) if ev.major == "Masters" else 0.0

        probs = simulate(field, n_sims, CUT[ev.major], p)
        pw = max(probs.win.get(winner, 0), 0.5 / n_sims)
        rank = int((probs.win > probs.win.get(winner, 0)).sum()) + 1
        fav = probs.win.idxmax()
        out.append(dict(
            year=int(ev.date.year), major=ev.major, date=ev.date.date().isoformat(),
            winner=er[er.player_id == winner].player.iloc[0], winner_prob=float(pw), winner_rank=rank,
            field_size=len(field_ids), uniform_prob=1 / len(field_ids),
            favorite=ratings.player.get(fav, "?"), favorite_prob=float(probs.win.max()),
            log_loss=-np.log(pw), uniform_log_loss=np.log(len(field_ids)),
        ))
        if detail:
            print(f"{out[-1]['date']} {ev.major:17s} winner {out[-1]['winner']:22s} "
                  f"p={pw:5.1%} rank={rank:3d} | fav {out[-1]['favorite']} {probs.win.max():.1%}", flush=True)
    return pd.DataFrame(out)


def main():
    rounds = load_rounds()
    if "--grid" in sys.argv:
        for hl, sh, fs in itertools.product([180, 365, 730], [8, 15, 30], [0.4, 0.8]):
            r = run(rounds, Params(half_life_days=hl, shrink_rounds=sh, form_sd=fs))
            print(f"half_life={hl:4d} shrink={sh:3d} form_sd={fs}: log_loss={r.log_loss.mean():.3f} "
                  f"median_rank={r.winner_rank.median():.0f} top10={int((r.winner_rank <= 10).sum())}/{len(r)}",
                  flush=True)
        return
    p = Params()
    horizon = 150  # same lead time as a December forecast of an April-July major
    r = run(rounds, p, n_sims=20000, detail=True, horizon_days=horizon)
    week_of = run(rounds, Params(half_life_days=120, shrink_rounds=8, form_sd=0.4), n_sims=20000)
    summary = dict(
        horizon_days=horizon,
        week_of_log_loss=float(week_of.log_loss.mean()),
        week_of_winners_in_top10=int((week_of.winner_rank <= 10).sum()),
        majors=len(r),
        model_log_loss=float(r.log_loss.mean()), uniform_log_loss=float(r.uniform_log_loss.mean()),
        winners_in_top10=int((r.winner_rank <= 10).sum()), winners_in_top20=int((r.winner_rank <= 20).sum()),
        median_winner_rank=float(r.winner_rank.median()),
        avg_winner_prob=float(r.winner_prob.mean()), avg_uniform_prob=float(r.uniform_prob.mean()),
    )
    print(json.dumps(summary, indent=2))
    (ROOT / "output").mkdir(exist_ok=True)
    (ROOT / "output" / "backtest.json").write_text(json.dumps(
        {"summary": summary, "majors": r.to_dict("records")}, indent=2))


if __name__ == "__main__":
    main()
