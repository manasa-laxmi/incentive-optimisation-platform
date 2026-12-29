"""Adds the uplift tree, the causal forest and the neural network to the comparison. The test group stays closed."""
import subprocess
import sys

import numpy as np
import pandas as pd

from targeting.build import ROOT, feature_names, load
from targeting.evaluate import SHARES, compare, evidence, out_of_fold
from targeting.models import OWN_MODELS, SingleTree

# Four models that work in different ways. Their average is steadier than any one of them.
TEAM = ["S-learner", "X-learner", "Causal forest (own code)", "Neural network (PyTorch)"]

if __name__ == "__main__":
    df, out = load("train", "valid"), ROOT / "reports"
    scores = pd.read_parquet(ROOT / "data" / "scores_stage2.parquet")
    assert (scores.client_id == df.client_id).all(), "Run python -m targeting.stage2 first."
    print("Growing the uplift tree and the causal forest", flush=True)
    own, expected = out_of_fold(df, OWN_MODELS)
    print("Training the neural networks", flush=True)
    subprocess.run([sys.executable, "-m", "targeting.network"], check=True, cwd=ROOT)
    network = pd.read_parquet(ROOT / "data" / "scores_network.parquet").score

    scores = pd.concat([scores.drop(columns=["client_id", "expected"]), own, network.rename("Neural network (PyTorch)")], axis=1)
    scores["Average of four"] = scores[TEAM].mean(axis=1)
    proof = evidence(df.offered.to_numpy(), df.bought.to_numpy(), expected)
    table, curves, _, q = compare(scores, proof)
    best = table.loc[table.qini.idxmax(), "model"]
    table["chance_best_is_better"] = [np.nan if m == best else float((q[best] > q[m]).mean()) for m in scores]
    table.to_csv(out / "models.csv", index=False)
    pd.DataFrame({"share": SHARES, "Random": SHARES * proof.mean() * 1000, **curves}).to_csv(out / "gain_curves.csv", index=False)
    scores.assign(client_id=df.client_id, expected=expected).to_parquet(ROOT / "data" / "scores.parquet", index=False)

    ten = pd.qcut(scores["Average of four"].rank(method="first"), 10, labels=False)
    check = pd.DataFrame({"predicted": scores["Average of four"].groupby(ten).mean() * 100, "measured": pd.Series(proof).groupby(ten).mean() * 100})[::-1]
    check.index = [f"{10 * n}-{10 * n + 10}%" for n in range(10)]
    check.to_csv(out / "predicted_and_measured.csv")

    names = feature_names(df)
    rules = SingleTree().fit(df[names], df.offered, df.bought).model.rules(names)
    (out / "uplift_tree.txt").write_text(rules)

    print("\n" + table.drop(columns="auc_buying", errors="ignore").round(2).to_string(index=False))
    print("\nExtra purchases per 100 contacted, from the highest-ranked tenth of customers to the lowest (average of four)")
    print(check.round(1).to_string())
    print("\nOne uplift tree, in words. Effects are measured on the half of the customers not used to choose the splits.\n" + rules)
