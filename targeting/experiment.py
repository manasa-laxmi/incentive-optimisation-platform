"""Checks that the experiment was fair, then measures what the offer did on average."""
import json

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from scipy import stats
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import cross_val_predict

from targeting.build import ROOT, SEED, feature_names, load


def group_sizes(df):
    """Were customers split in half as planned? A lopsided split means something went wrong when the offer was sent."""
    n = df.offered.value_counts()
    return {"offered": int(n[1]), "not_offered": int(n[0]), "p_value": float(stats.chisquare(n).pvalue)}


def balance(df):
    """Standardised difference between the groups for each feature. Below 0.1 is usually taken as balanced."""
    a, b = df[df.offered == 1], df[df.offered == 0]
    rows = []
    for f in feature_names(df):
        spread = np.sqrt((a[f].var() + b[f].var()) / 2)
        rows.append({"feature": f, "offered": a[f].mean(), "not_offered": b[f].mean(), "difference": (a[f].mean() - b[f].mean()) / spread if spread else 0.0})
    return pd.DataFrame(rows).sort_values("difference", key=abs, ascending=False)


def can_a_model_tell(df, shuffles=20):
    """Tries to guess who was offered from their features. In a fair experiment it does no better than a coin (0.5).
    The same test on shuffled labels shows how far from 0.5 luck alone can go."""
    x = df[feature_names(df)]
    model = lambda: LGBMClassifier(n_estimators=60, num_leaves=15, learning_rate=0.05, n_jobs=2, verbose=-1, random_state=SEED)
    score = lambda y: roc_auc_score(y, cross_val_predict(model(), x, y, cv=3, method="predict_proba")[:, 1])
    rng = np.random.default_rng(SEED)
    real, luck = score(df.offered.to_numpy()), [score(rng.permutation(df.offered.to_numpy())) for _ in range(shuffles)]
    return {"auc": real, "luck_low": min(luck), "luck_high": max(luck), "p_value": (1 + sum(l >= real for l in luck)) / (1 + shuffles)}


def average_effect(df):
    """Extra purchases per 100 customers, with a 95% range: the plain difference, then adjusted for features to narrow the range."""
    a, b = df.bought[df.offered == 1], df.bought[df.offered == 0]
    diff, se = a.mean() - b.mean(), np.sqrt(a.var() / len(a) + b.var() / len(b))
    x = df[feature_names(df)]
    x = x.fillna(x.median())
    x = (x - x.mean()) / x.std()
    t = df.offered.to_numpy(float)[:, None]
    design = np.hstack([np.ones_like(t), t, x, x * t])           # Lin (2013): features may matter differently in each group
    inverse = np.linalg.pinv(design.T @ design)
    beta = inverse @ design.T @ df.bought.to_numpy(float)
    left = design * (df.bought.to_numpy(float) - design @ beta)[:, None]
    adj_se = np.sqrt((inverse @ (left.T @ left) @ inverse)[1, 1])
    rng = lambda d, s: {"effect": float(d), "low": float(d - 1.96 * s), "high": float(d + 1.96 * s)}
    return {"bought_if_offered": float(a.mean()), "bought_if_not": float(b.mean()), "plain": rng(diff, se), "adjusted": rng(beta[1], adj_se)}


def effect_by(df, feature, bins=5):
    """The effect in groups of customers. Used on training customers only, to see whether anyone reacts differently."""
    g = pd.qcut(df[feature], bins, duplicates="drop")
    out = []
    for name, d in df.groupby(g, observed=True):
        a, b = d.bought[d.offered == 1], d.bought[d.offered == 0]
        out.append({"group": str(name), "customers": len(d), "bought_if_not": b.mean(), "effect": a.mean() - b.mean(), "se": np.sqrt(a.var() / len(a) + b.var() / len(b))})
    t = pd.DataFrame(out)
    centre = np.average(t.effect, weights=1 / t.se**2)
    t.attrs["p_value"] = float(stats.chi2.sf((((t.effect - centre) / t.se) ** 2).sum(), len(t) - 1))
    return t


if __name__ == "__main__":
    df = load()
    table = balance(df)
    result = {"group_sizes": group_sizes(df), "largest_difference": table.iloc[0][["feature", "difference"]].to_dict(), "can_a_model_tell": can_a_model_tell(df), "average_effect": average_effect(df)}
    train = load("train")
    groups = {f: effect_by(train, f) for f in ("visits", "days_since_visit", "points_spent", "age", "card_age_days")}
    result["different_by"] = {f: t.attrs["p_value"] for f, t in groups.items()}
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "experiment.json").write_text(json.dumps(result, indent=1))
    table.to_csv(ROOT / "reports" / "balance.csv", index=False)
    pd.concat({f: t for f, t in groups.items()}, names=["feature"]).to_csv(ROOT / "reports" / "effect_by_group.csv")
    print(json.dumps(result, indent=1))
    print(table.head(6).to_string(index=False))
    for f, t in groups.items():
        print(f"\n{f} (p = {t.attrs['p_value']:.2g})\n{t.round(3).to_string(index=False)}")
