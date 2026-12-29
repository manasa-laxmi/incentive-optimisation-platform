"""Chooses who to contact for several offers and tests each choice on customers the models never saw. The test group stays closed."""
import json

import numpy as np
import pandas as pd

from targeting.build import ROOT, feature_names, folds, load
from targeting.decide import Calibration, Offer, plan, results, top
from targeting.evaluate import evidence
from targeting.models import SLearner, chance

MODEL = "Average of four"
OFFERS = {"Message only": Offer(cashback=0), "Rs 10 cashback": Offer(cashback=10), "Rs 25 cashback": Offer(cashback=25)}


def prepare():
    """Corrected uplift and the chance of buying if offered, each worked out without the customer's own result."""
    df = load("train", "valid")
    scores = pd.read_parquet(ROOT / "data" / "scores.parquet")
    assert (scores.client_id == df.client_id).all(), "Run python -m targeting.stage3 first."
    t, y, x = df.offered.to_numpy(), df.bought.to_numpy(), df[feature_names(df)]
    proof = evidence(t, y, scores.expected.to_numpy())
    raw, uplift, buys = scores[MODEL].to_numpy(), np.zeros(len(df)), np.zeros(len(df))
    for learn, score in folds(df):
        uplift[score] = Calibration().fit(raw[learn], proof[learn])(raw[score])
        model = SLearner().fit(x.iloc[learn].reset_index(drop=True), t[learn], y[learn]).model
        buys[score] = chance(model, x.iloc[score].assign(offered=1))
    return df, scores, t, y, proof, uplift, buys


def policies(uplift, buys, likely, offer):
    ours = plan(uplift, buys, offer)
    share = ours.mean()
    return {"Contact everyone": np.ones(len(uplift), bool), "Likely buyers, same number": top(likely, share),
            "Random, same number": np.full(len(uplift), share), "Our plan": ours}


if __name__ == "__main__":
    df, scores, t, y, proof, uplift, buys = prepare()
    out, likely = ROOT / "reports", scores["Likely buyers (trees)"].to_numpy()
    print(f"Chance of buying if offered: predicted {buys[t == 1].mean():.3f}, actual {y[t == 1].mean():.3f}")
    print(f"Average uplift: predicted {uplift.mean():.4f}, measured {proof.mean():.4f}\n")
    tables = []
    for name, offer in OFFERS.items():
        table, _ = results(policies(uplift, buys, likely, offer), t, y, proof, buys, offer)
        tables.append(table.assign(offer=name))
        print(f"{name} (extra purchase worth Rs {offer.value:.0f}, message Rs {offer.message}). Rupees per 1,000 customers on the list")
        print(table.round({"contacted": 3, "extra_purchases": 1, "profit": 0, "low": 0, "high": 0}).to_string(index=False), "\n")
    pd.concat(tables).to_csv(out / "policies.csv", index=False)

    rows = []
    for value in (75, 100, 150, 200, 300):
        for cashback in (0, 5, 10, 25, 50):
            offer = Offer(value, cashback)
            table, draws = results(policies(uplift, buys, likely, offer), t, y, proof, buys, offer, rounds=500)
            rows.append({"value": value, "cashback": cashback, "contact": table.contacted.iloc[3], "our_profit": table.profit.iloc[3], "everyone_profit": table.profit.iloc[0],
                         "sure_it_beats_everyone": (draws[:, 3] > draws[:, 0]).mean()})
    grid = pd.DataFrame(rows)
    grid.to_csv(out / "what_if.csv", index=False)
    for column, title in (("contact", "Share of customers worth contacting"), ("our_profit", "Our plan: Rs per 1,000 customers"), ("everyone_profit", "Contacting everyone: Rs per 1,000 customers")):
        print(title + " (down: value of an extra purchase, across: cashback)")
        print(grid.pivot(index="value", columns="cashback", values=column).round(2 if column == "contact" else 0).to_string(), "\n")
