"""Compares ordinary response models with uplift models on the same customers. The test group stays closed."""
import json

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from targeting.build import ROOT, load
from targeting.evaluate import SHARES, compare, evidence, out_of_fold

if __name__ == "__main__":
    df = load("train", "valid")
    scores, expected = out_of_fold(df)
    proof = evidence(df.offered.to_numpy(), df.bought.to_numpy(), expected)
    table, curves, spans, q = compare(scores, proof)
    table["auc_buying"] = [roc_auc_score(df.bought[df.offered == 1], scores[m][df.offered == 1]) for m in scores]
    out = ROOT / "reports"
    table.to_csv(out / "models.csv", index=False)
    pd.DataFrame({"share": SHARES, "Random": SHARES * next(iter(curves.values()))[-1], **curves}).to_csv(out / "gain_curves.csv", index=False)
    scores.assign(client_id=df.client_id, expected=expected).to_parquet(ROOT / "data" / "scores_stage2.parquet", index=False)
    print(f"{len(df):,} customers. Contacting everyone brings {next(iter(curves.values()))[-1]:.1f} extra purchases per 1,000.\n")
    print(table.round(3).to_string(index=False))
    print("\nExtra purchases per 1,000 customers on the list, by share contacted")
    print(pd.DataFrame(curves, index=[f"{s:.0%}" for s in SHARES]).iloc[[5, 10, 20, 30, 50, 70, 100]].round(1).to_string())
    noisy, clean = evidence(df.offered.to_numpy(), df.bought.to_numpy(), df.bought.mean()).std(), proof.std()
    print(f"\nRemoving expected purchases cut the noise by {1 - (clean / noisy) ** 2:.0%}")
