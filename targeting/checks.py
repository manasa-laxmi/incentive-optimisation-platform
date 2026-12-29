"""Two questions a sceptic would ask. The test group is not used, because it has already answered its six questions.

1. Would a simple rule do as well as the models?
2. Do the models need age and gender, and who is contacted with and without them?
"""
import json
import subprocess
import sys

import numpy as np
import pandas as pd

from targeting.build import ROOT, feature_names, folds
from targeting.decide import Calibration, Offer, expected_profit, measured_profit, plan
from targeting.evaluate import gain_curve, out_of_fold, qini
from targeting.models import Forest, SLearner, XLearner, chance
from targeting.stage4 import MODEL, prepare

PERSONAL = ["age", "is_female", "is_male"]
OFFER = Offer(value=150, cashback=10, message=0.25)


def segments(df, proof, by=("visits", "spend_30d"), parts=5):
    """The strongest simple method: put customers in 25 boxes by visits and recent spending, and use each box's measured effect.
    A box's effect comes only from customers in the other parts, like the models' predictions."""
    box = sum(pd.qcut(df[c].rank(method="first"), parts, labels=False) * parts**i for i, c in enumerate(by)).to_numpy()
    out = np.zeros(len(df))
    for learn, score in folds(df):
        out[score] = pd.Series(proof[learn]).groupby(box[learn]).mean().reindex(box[score]).to_numpy()
    return out


def compare_with(scores, main, proof, earned, share, rounds=1000, seed=7):
    """Each ranking's results, and how far the main one is ahead. Every ranking contacts the same number of people."""
    rng, names = np.random.default_rng(seed), list(scores)
    # Ties are common in simple rules, so they are broken at random.
    ranks = {m: np.asarray(v, float) + rng.random(len(proof)) * 1e-9 for m, v in scores.items()}
    top = {m: np.argsort(np.argsort(-v)) < share * len(v) for m, v in ranks.items()}
    def measure(w):
        curves = {m: gain_curve(v, proof, w) for m, v in ranks.items()}
        w = np.ones(len(proof)) if w is None else w
        return np.array([[qini(curves[m]), curves[m][20], (w * top[m] * earned).sum() / w.sum() * 1000] for m in names])
    now, draws = measure(None), np.array([measure(rng.poisson(1.0, len(proof)).astype(float)) for _ in range(rounds)])
    lead, k = draws[:, [names.index(main)]] - draws, now[names.index(main)]
    low, high = np.percentile(lead, [2.5, 97.5], axis=0)
    rows = [{"ranking": m, "qini": now[i, 0], "top_20": now[i, 1], "profit": now[i, 2], "top_20_lead": k[1] - now[i, 1], "top_20_lead_low": low[i, 1], "top_20_lead_high": high[i, 1],
             "profit_lead": k[2] - now[i, 2], "profit_lead_low": low[i, 2], "profit_lead_high": high[i, 2]} for i, m in enumerate(names)]
    return pd.DataFrame(rows)


def ahead(ours, other, earned):
    """How much more one plan earns than another per 1,000 customers, with its 95% range."""
    gap = (np.asarray(ours, float) - np.asarray(other, float)) * earned
    middle, error = gap.mean() * 1000, 1.96 * gap.std() / np.sqrt(len(gap)) * 1000
    return {"lead": float(middle), "low": float(middle - error), "high": float(middle + error)}


if __name__ == "__main__":
    df, saved, t, y, proof, uplift, buys = prepare()
    earned, chosen = measured_profit(t, y, proof, buys, OFFER), plan(uplift, buys, OFFER)
    share = chosen.mean()

    print("1. Would a simple rule do as well?")
    rules = {"Our model": saved[MODEL].to_numpy(), "25 boxes by visits and spending": segments(df, proof), "Lowest spending in 30 days": -df.spend_30d.to_numpy(),
             "Fewest visits in 30 days": -df.visits_30d.to_numpy(float), "Fewest visits in four months": -df.visits.to_numpy(float), "Longest since last visit": df.days_since_visit.to_numpy()}
    simple = compare_with(rules, "Our model", proof, earned, share)
    print(simple.round(1).to_string(index=False), "\n")

    # Our plan decides with the profit rule, so it is also compared with each simple rule contacting the same number of people.
    rng, real = np.random.default_rng(7), {}
    for name, value in list(rules.items())[1:]:
        picked = np.argsort(np.argsort(-(np.asarray(value, float) + rng.random(len(df)) * 1e-9))) < chosen.sum()
        real[name] = {"profit": float((picked * earned).mean() * 1000), **ahead(chosen, picked, earned)}
    print("Our plan against each rule, contacting the same number (Rs per 1,000)")
    print(pd.DataFrame(real).T.round(0).to_string(), "\n")

    # The boxes with the same profit rule as the models, so each method also decides for itself how many to contact.
    boxes = expected_profit(rules["25 boxes by visits and spending"], buys, OFFER) > 0
    own = {"model_share": float(share), "model_profit": float((chosen * earned).mean() * 1000), "boxes_share": float(boxes.mean()), "boxes_profit": float((boxes * earned).mean() * 1000),
           "against_boxes": ahead(chosen, boxes, earned), "against_rules": real}
    print(f"Each with the profit rule: our plan Rs {own['model_profit']:.0f} per 1,000 ({share:.1%} contacted), boxes Rs {own['boxes_profit']:.0f} ({boxes.mean():.1%}). Lead {own['against_boxes']['lead']:.0f} ({own['against_boxes']['low']:.0f} to {own['against_boxes']['high']:.0f})\n")

    print("2. Do the models need age and gender?", flush=True)
    less = df.drop(columns=PERSONAL)
    scores, _ = out_of_fold(less, {"S-learner": SLearner, "X-learner": XLearner, "Causal forest": Forest})
    subprocess.run([sys.executable, "-m", "targeting.network", "without"], check=True, cwd=ROOT)
    scores["Neural network"] = pd.read_parquet(ROOT / "data" / "scores_network_without.parquet").score
    raw, new_uplift, new_buys = scores.mean(axis=1).to_numpy(), np.zeros(len(df)), np.zeros(len(df))
    names = feature_names(less)
    for learn, score in folds(df):
        new_uplift[score] = Calibration().fit(raw[learn], proof[learn])(raw[score])
        model = SLearner().fit(less[names].iloc[learn].reset_index(drop=True), t[learn], y[learn]).model
        new_buys[score] = chance(model, less[names].iloc[score].assign(offered=1))
    without = compare_with({"With age and gender": rules["Our model"], "Without them": raw}, "With age and gender", proof, earned, share)
    print(without.round(1).to_string(index=False), "\n")

    new = plan(new_uplift, new_buys, OFFER)
    who = pd.DataFrame({"group": np.select([df.is_female == 1, df.is_male == 1], ["Women", "Men"], "Gender not known")})
    ages = pd.cut(df.age, [0, 25, 40, 55, 70, 101], labels=["Under 26", "26 to 40", "41 to 55", "56 to 70", "Over 70"]).astype(object).fillna("Age not known")
    rows = []
    for kind, g in (("Gender", who.group), ("Age", ages)):
        for name in sorted(g.unique(), key=lambda n: (n.endswith("known"), n != "Under 26", n)):
            m = (g == name).to_numpy()
            rows.append({"kind": kind, "group": name, "customers": int(m.sum()), "effect": proof[m].mean() * 100, "effect_error": 1.96 * proof[m].std() / np.sqrt(m.sum()) * 100, "buy_anyway": (buys - uplift)[m].mean() * 100,
                         "contacted_with": chosen[m].mean() * 100, "contacted_without": new[m].mean() * 100})
    people = pd.DataFrame(rows)
    print("Share of each group contacted, with the effect measured in the experiment (per 100)")
    print(people.round(1).to_string(index=False))
    print(f"\nPlan without age and gender: Rs {(new * earned).mean() * 1000:.0f} per 1,000, {new.mean():.1%} contacted. The two plans agree on {(new == chosen).mean():.1%} of customers.")
    own |= {"without_profit": float((new * earned).mean() * 1000), "without_share": float(new.mean()), "agree": float((new == chosen).mean()), "cost_of_leaving_out": ahead(chosen, new, earned)}
    print("Profit given up by leaving them out:", {k: round(v) for k, v in own["cost_of_leaving_out"].items()})
    simple.to_csv(ROOT / "reports" / "simple_rules.csv", index=False)
    without.to_csv(ROOT / "reports" / "without_personal.csv", index=False)
    people.to_csv(ROOT / "reports" / "who_is_contacted.csv", index=False)
    (ROOT / "reports" / "checks.json").write_text(json.dumps(own, indent=1))
