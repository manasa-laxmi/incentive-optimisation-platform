"""Measures how many extra purchases each ranking of customers would bring.

No customer is seen both with and without the offer, so a single uplift can never be checked. A group's can: among customers
ranked in the top 20%, some were offered at random and some were not, and the gap between them is the real effect there.
"""
import numpy as np
import pandas as pd

from targeting.build import feature_names, folds
from targeting.models import MODELS, OFFER_SHARE, SEED, chance, classifier

SHARES = np.linspace(0, 1, 101)


def out_of_fold(df, models=MODELS, parts=5):
    """Scores every customer with models that never saw them. Also returns each one's expected purchase, used to cut noise."""
    x, t, y = df[feature_names(df)], df.offered.to_numpy(), df.bought.to_numpy()
    scores, expected = {m: np.zeros(len(df)) for m in models}, np.zeros(len(df))
    for learn, score in folds(df, parts):
        expected[score] = chance(classifier().fit(x.iloc[learn], y[learn]), x.iloc[score])
        for name, model in models.items():
            scores[name][score] = model().fit(x.iloc[learn].reset_index(drop=True), t[learn], y[learn]).score(x.iloc[score])
    return pd.DataFrame(scores), expected


def evidence(offered, bought, expected):
    """One number per customer whose average over any group is that group's true effect, because the offer was random.
    Subtracting the expected purchase removes noise without changing the average."""
    return (bought - expected) * np.where(offered == 1, 1 / OFFER_SHARE, -1 / (1 - OFFER_SHARE))


def gain_curve(score, proof, weights=None):
    """Extra purchases per 1,000 customers on the list when the best x% by score are contacted, for x from 0 to 100."""
    order = np.argsort(-score, kind="stable")
    w = np.ones(len(score)) if weights is None else weights[order]
    seen, gained = np.cumsum(w) / w.sum(), np.cumsum(w * proof[order]) / w.sum() * 1000
    return np.interp(SHARES, np.r_[0, seen], np.r_[0, gained])


def qini(curve):
    """Average height of the curve above contacting people at random. Zero is no better than random."""
    return float(np.mean(curve - SHARES * curve[-1]))


def compare(scores, proof, rounds=1000, baseline="Likely buyers (trees)", at=20):
    """Scores every model on the same customers. Ranges come from redrawing the customers many times."""
    rng = np.random.default_rng(SEED)
    curves = {m: gain_curve(scores[m].to_numpy(), proof) for m in scores}
    draws = {m: np.zeros((rounds, len(SHARES))) for m in scores}
    for r in range(rounds):
        w = rng.poisson(1.0, len(proof)).astype(float)
        for m in scores:
            draws[m][r] = gain_curve(scores[m].to_numpy(), proof, w)
    span = lambda v: np.percentile(v, [2.5, 97.5])
    q = {m: np.array([qini(c) for c in draws[m]]) for m in scores}
    rows = []
    for m in scores:
        gain, over_random = draws[m][:, at], draws[m][:, at] - at / 100 * draws[m][:, -1]
        rows.append({"model": m, "qini": qini(curves[m]), "qini_low": span(q[m])[0], "qini_high": span(q[m])[1],
                     f"gain_{at}": curves[m][at], f"gain_{at}_low": span(gain)[0], f"gain_{at}_high": span(gain)[1],
                     "beats_random": float((over_random > 0).mean()), "beats_likely_buyers": float((q[m] > q[baseline]).mean()) if m != baseline else np.nan})
    return pd.DataFrame(rows), curves, {m: span_curve(draws[m]) for m in scores}, q


def span_curve(d):
    return np.percentile(d, [2.5, 97.5], axis=0)
