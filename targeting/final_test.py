"""The final test described in FINAL_TEST_PLAN.md: train on 160,031 customers, then score the 40,008 that were set aside."""
import json
import subprocess
import sys

import joblib
import numpy as np
import pandas as pd

from targeting.build import ROOT, feature_names, load
from targeting.decide import Offer, results, top
from targeting.evaluate import SHARES, evidence, gain_curve, qini
from targeting.models import Forest, LikelyBuyersTrees, SLearner, XLearner, chance, classifier
from targeting.stage4 import MODEL, Calibration, plan, prepare

OFFER = Offer(value=150, cashback=10, message=0.25)


def span(draws):
    return [float(v) for v in np.percentile(draws, [2.5, 97.5])]


if __name__ == "__main__":
    df, scores, t, y, proof, _, _ = prepare()
    test = load("test")
    x, new = df[feature_names(df)], test[feature_names(df)]
    print("Training on 160,031 customers", flush=True)
    subprocess.run([sys.executable, "-m", "targeting.network", "test"], check=True, cwd=ROOT)
    network = pd.read_parquet(ROOT / "data" / "scores_network_test.parquet")
    assert (network.client_id == test.client_id).all()
    s = SLearner().fit(x, t, y)
    xl, forest = XLearner().fit(x, t, y), Forest().fit(x, t, y)
    raw = np.mean([s.score(new), xl.score(new), forest.score(new), network.score], axis=0)
    likely = LikelyBuyersTrees().fit(x, t, y).score(new)
    correct = Calibration().fit(scores[MODEL].to_numpy(), proof)
    uplift = correct(raw)
    joblib.dump({"names": list(x), "s": s, "x": xl, "forest": forest, "correct": correct}, ROOT / "data" / "models" / "models.joblib", compress=3)
    buys = chance(s.model, new.assign(offered=1))

    # Only from here on are the test customers' own results used.
    nt, ny = test.offered.to_numpy(), test.bought.to_numpy()
    nproof = evidence(nt, ny, chance(classifier().fit(x, y), new))
    n, rng = len(test), np.random.default_rng(11)
    q, g = [], []
    for _ in range(2000):
        w = rng.poisson(1.0, n).astype(float)
        a, b = gain_curve(raw, nproof, w), gain_curve(likely, nproof, w)
        q.append((qini(a), qini(a) - qini(b)))
        g.append((a[20], a[20] - 0.2 * a[-1], b[20]))
    q, g = np.array(q), np.array(g)
    ours, lb = gain_curve(raw, nproof), gain_curve(likely, nproof)
    chosen = plan(uplift, buys, OFFER)
    share = chosen.mean()
    table, draws = results({"Contact everyone": np.ones(n, bool), "Likely buyers, same number": top(likely, share), "Random, same number": np.full(n, share), "Our plan": chosen}, nt, ny, nproof, buys, OFFER)
    answers = {
        "1a. Ranking beats random (Qini)": [qini(ours), *span(q[:, 0])],
        "1b. Ranking beats likely buyers (Qini)": [qini(ours) - qini(lb), *span(q[:, 1])],
        "2.  Top 20% beats a random 20% (extra purchases per 1,000)": [ours[20] - 0.2 * ours[-1], *span(g[:, 1])],
        "3a. Plan beats contacting everyone (Rs per 1,000)": [table.profit[3] - table.profit[0], *span(draws[:, 3] - draws[:, 0])],
        "3b. Plan beats the same number at random (Rs per 1,000)": [table.profit[3] - table.profit[2], *span(draws[:, 3] - draws[:, 2])],
        "3c. Plan beats doing nothing (Rs per 1,000)": [table.profit[3], *span(draws[:, 3])]}
    print(f"\n{n:,} test customers. Contacting everyone brings {nproof.mean() * 1000:.1f} extra purchases per 1,000.\n")
    for name, (value, low, high) in answers.items():
        print(f"{'YES' if low > 0 else 'NO ':3}  {name}: {value:.1f} ({low:.1f} to {high:.1f})")
    print(f"\nTop 20%: ours {ours[20]:.1f} ({span(g[:, 0])[0]:.1f} to {span(g[:, 0])[1]:.1f}), random {0.2 * ours[-1]:.1f}, likely buyers {lb[20]:.1f}\n")
    print(table.round({"contacted": 3, "extra_purchases": 1, "profit": 0, "low": 0, "high": 0}).to_string(index=False))
    (ROOT / "reports" / "final_test.json").write_text(json.dumps({"customers": n, "answers": answers, "top_20": {"ours": ours[20], "range": span(g[:, 0]), "random": 0.2 * ours[-1], "likely_buyers": lb[20]}, "policies": table.to_dict("records")}, indent=1, default=float))
    pd.DataFrame({"share": SHARES, "Our ranking": ours, "Likely buyers": lb, "Random": SHARES * ours[-1]}).to_csv(ROOT / "reports" / "final_curves.csv", index=False)
    test.assign(uplift=uplift, buy_if_offered=buys, likely=likely, proof=nproof).to_parquet(ROOT / "data" / "final_customers.parquet", index=False)
