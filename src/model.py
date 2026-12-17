"""Player skill ratings, course fit, and tournament simulation.

Skill model (same idea professional golf models use):
    score[player, round] = round_difficulty[round] - skill[player] + noise
Solved by weighted alternating least squares. Because majors mix PGA Tour, LIV and
DP World players, the "connected" players let us compare across tours: a 68 in a
weak field is worth less than a 68 at a major.

skill is in strokes per round better than an average player in the data.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_rounds() -> pd.DataFrame:
    d = pd.read_csv(ROOT / "data" / "rounds.csv", dtype={"major": str, "player_id": str, "event_id": str})
    d["major"] = d["major"].fillna("")
    d["date"] = pd.to_datetime(d["date"])
    d["round_key"] = d["event_id"] + "-" + d["round"].astype(str)
    return d


@dataclass
class Params:
    # Defaults tuned by backtest.py for forecasts made ~5 months ahead (Dec -> Apr-Jul).
    half_life_days: float = 365.0   # how fast old rounds lose weight
    shrink_rounds: float = 8.0      # pseudo-rounds pulling thin samples toward average
    lookback_days: int = 4 * 365
    course_shrink: float = 80.0     # course fit needs a lot of evidence to move
    form_sd: float = 0.8            # week-to-week swing in a player's true level


def fit_ratings(rounds: pd.DataFrame, as_of: pd.Timestamp, p: Params, iters: int = 60):
    """Ratings using only rounds strictly before as_of."""
    d = rounds[(rounds.date < as_of) & (rounds.date >= as_of - pd.Timedelta(days=p.lookback_days))].copy()
    age = (as_of - d.date).dt.days.to_numpy()
    w = 0.5 ** (age / p.half_life_days)

    pl_codes, pl_index = pd.factorize(d.player_id)
    rd_codes, _ = pd.factorize(d.round_key)
    score = d.score.to_numpy(float)
    n_pl, n_rd = len(pl_index), rd_codes.max() + 1

    skill = np.zeros(n_pl)
    w_rd = np.bincount(rd_codes, w, n_rd)
    w_pl = np.bincount(pl_codes, w, n_pl)
    for _ in range(iters):
        diff = np.bincount(rd_codes, w * (score + skill[pl_codes]), n_rd) / w_rd
        skill = np.bincount(pl_codes, w * (diff[rd_codes] - score), n_pl) / (w_pl + p.shrink_rounds)
        skill -= np.average(skill, weights=w_pl)  # anchor: average player = 0

    resid = diff[rd_codes] - score - skill[pl_codes]
    pooled_var = np.average(resid ** 2, weights=w)
    var = (np.bincount(pl_codes, w * resid ** 2, n_pl) + 20 * pooled_var) / (w_pl + 20)

    last_date = d.groupby(pl_codes).date.max().reindex(range(n_pl)).to_numpy()
    recent = d[d.date >= as_of - pd.Timedelta(days=365)]
    n_recent = recent.groupby("player_id").size()
    names = d.groupby("player_id").player.last()

    ratings = pd.DataFrame({
        "player_id": pl_index,
        "player": names.reindex(pl_index).to_numpy(),
        "skill": skill,
        "sd": np.sqrt(var),
        "eff_rounds": w_pl,
        "last_played": last_date,
        "rounds_12m": n_recent.reindex(pl_index).fillna(0).astype(int).to_numpy(),
    }).set_index("player_id")
    d["resid"] = resid
    return ratings, d


# Which past events tell us about each 2027 venue
VENUE_HISTORY = {
    "Masters": lambda d: d.major == "Masters",
    "U.S. Open": lambda d: d.event.str.contains("Pebble Beach") |
                           ((d.major == "U.S. Open") & (d.date.dt.year == 2019)),   # 2019 U.S. Open at Pebble
    "The Open": lambda d: d.event.str.contains("Dunhill Links") |
                          ((d.major == "The Open") & (d.date.dt.year == 2022)),      # 2022 Open at St Andrews
    "PGA Championship": lambda d: pd.Series(False, index=d.index),                   # PGA Frisco: new venue
}


def course_fit(scored: pd.DataFrame, venue: str, p: Params) -> pd.Series:
    """Average strokes a player beats his own rating by at this venue, heavily shrunk."""
    sub = scored[VENUE_HISTORY[venue](scored)]
    g = sub.groupby("player_id").resid
    return g.sum() / (g.size() + p.course_shrink)


CUT = {"Masters": 50, "PGA Championship": 70, "U.S. Open": 60, "The Open": 70}


def simulate(field: pd.DataFrame, n_sims: int, cut_top: int, p: Params, seed: int = 7):
    """field: index player_id, columns skill, sd, fit. Returns win / top-5 / top-10 / made-cut probabilities."""
    rng = np.random.default_rng(seed)
    n = len(field)
    mu = -(field.skill.to_numpy() + field.fit.to_numpy())
    sd = field.sd.to_numpy()
    form = rng.normal(0, p.form_sd, (n_sims, n))                       # this-week form
    scores = mu[None, :, None] + form[:, :, None] + sd[None, :, None] * rng.normal(0, 1, (n_sims, n, 4))
    two = scores[:, :, :2].sum(2)
    cut_line = np.sort(two, 1)[:, min(cut_top, n) - 1][:, None]
    made = two <= cut_line + 1e-9
    total = np.where(made, scores.sum(2), np.inf)
    total = total + rng.uniform(0, 1e-6, total.shape)                  # random playoff tiebreak
    rank = total.argsort(1).argsort(1)
    return pd.DataFrame({
        "win": (rank == 0).mean(0),
        "top5": (rank < 5).mean(0),
        "top10": (rank < 10).mean(0),
        "make_cut": made.mean(0),
    }, index=field.index)
