"""Does the method work on a second experiment? The same four models with the same settings, on the e-mail data.
'python -m targeting.second' compares models on the 70% used for learning. The other 30% is opened only by second_test.py."""
import subprocess
import sys

import numpy as np
import pandas as pd

from targeting.build import ROOT
from targeting.emails import CHOICES, FEATURES, against_none, load_emails
from targeting.evaluate import evidence, gain_curve, out_of_fold, qini
from targeting.models import Forest, LikelyBuyersTrees, SLearner, XLearner

TEAM = {"S-learner": SLearner, "X-learner": XLearner, "Causal forest": Forest}


def spread(score, proof, against=None, rounds=1000, at=20, seed=11):
    """Qini and the gain from the top 20% over a random 20%, each with its 95% range. With `against`, the lead over that ranking too."""
    rng = np.random.default_rng(seed)
    def one(w=None):
        a = gain_curve(score, proof, w)
        b = gain_curve(against, proof, w) if against is not None else a * 0
        return [qini(a), a[at] - at / 100 * a[-1], qini(a) - qini(b), a[at] - b[at]]
    draws = np.array([one(rng.poisson(1.0, len(proof)).astype(float)) for _ in range(rounds)])
    return [(float(v), *(float(q) for q in np.percentile(d, [2.5, 97.5]))) for v, d in zip(one(), draws.T)]


if __name__ == "__main__":
    learn = load_emails("learn")
    subprocess.run([sys.executable, "-m", "targeting.network", "emails", "learn"], check=True, cwd=ROOT)
    for choice in (1, 2):
        d = against_none(learn, choice)
        scores, expected = out_of_fold(d, TEAM | {"Likely visitors": LikelyBuyersTrees})
        scores["Neural network"] = np.load(ROOT / "data" / "emails" / f"network_learn_{choice}.npy")
        scores["Average of four"] = scores[[*TEAM, "Neural network"]].mean(axis=1)
        proof = evidence(d.offered.to_numpy(), d.bought.to_numpy(), expected)
        simple = {"Bought women's items": d.womens.to_numpy() + d.history.to_numpy() * 1e-6, "Spent most last year": d.history.to_numpy()}
        print(f"\n{CHOICES[choice]} against none: {len(d):,} customers, {proof.mean() * 1000:.0f} extra visits per 1,000 when everyone is sent one")
        rows = []
        for name, v in {**{c: scores[c].to_numpy() for c in scores}, **simple}.items():
            q, top, *_ = spread(np.asarray(v) + np.random.default_rng(3).random(len(d)) * 1e-9, proof)
            rows.append({"ranking": name, "qini": q[0], "qini_low": q[1], "qini_high": q[2], "top 20% over random": top[0], "low": top[1], "high": top[2]})
        print(pd.DataFrame(rows).round(2).to_string(index=False), flush=True)
