"""Repeats the comparison after shuffling who was offered. There is then nothing to find, so a sound method should score near zero."""
import numpy as np

from targeting.build import load
from targeting.evaluate import evidence, gain_curve, out_of_fold, qini
from targeting.models import MODELS, SEED

if __name__ == "__main__":
    df = load("train", "valid")
    uplift = {m: MODELS[m] for m in ("S-learner", "T-learner", "X-learner")}
    for n in range(3):
        fake = df.assign(offered=np.random.default_rng(SEED + n).permutation(df.offered.to_numpy()))
        scores, expected = out_of_fold(fake, uplift, parts=3)
        proof = evidence(fake.offered.to_numpy(), fake.bought.to_numpy(), expected)
        print(f"Shuffle {n + 1}:", {m: round(qini(gain_curve(scores[m].to_numpy(), proof)), 2) for m in scores}, flush=True)
