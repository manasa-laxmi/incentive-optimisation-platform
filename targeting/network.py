"""A neural network for uplift, in PyTorch.

Shared layers learn what kind of customer this is. Two heads then answer two separate questions:
  base: how likely are they to buy without the offer?     lift: how much does the offer move that?
The lift head is held back by a stronger penalty, because the offer's effect is far smaller than the difference between customers,
and an unrestrained head would learn noise. It is close to TARNet (Shalit et al., 2017). DragonNet's third head, which guesses
who was given the offer, is left out: the offer was random, so there is nothing to guess.
"""
import sys

import joblib
import numpy as np
import torch
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import QuantileTransformer
from torch import nn

from targeting.build import ROOT, feature_names, folds, load


class UpliftNet(nn.Module):
    def __init__(self, inputs, width=64, dropout=0.1):
        super().__init__()
        self.shared = nn.Sequential(nn.Linear(inputs, width), nn.ReLU(), nn.Dropout(dropout), nn.Linear(width, width), nn.ReLU(), nn.Dropout(dropout))
        self.base = nn.Sequential(nn.Linear(width, 32), nn.ReLU(), nn.Linear(32, 1))
        self.lift = nn.Sequential(nn.Linear(width, 32), nn.ReLU(), nn.Linear(32, 1))

    def forward(self, x):
        z = self.shared(x)
        return self.base(z).squeeze(1), self.lift(z).squeeze(1)


class NetworkUplift:
    """Trains a few networks from different starting points and averages them, which steadies the result."""

    def __init__(self, networks=5, epochs=30, batch=1024, rate=1e-3, patience=4, seed=7):
        self.networks, self.epochs, self.batch, self.rate, self.patience, self.seed = networks, epochs, batch, rate, patience, seed

    def _ready(self, x):
        return torch.tensor(np.hstack([self.prepare.transform(x), np.isnan(x[self.gaps].to_numpy(float))]), dtype=torch.float32)

    def fit(self, x, offered, bought):
        self.gaps = [c for c in x if x[c].isna().any()]
        self.prepare = make_pipeline(SimpleImputer(strategy="median"), QuantileTransformer(output_distribution="normal", subsample=50_000, random_state=self.seed)).fit(x)
        x, t, y = self._ready(x), torch.tensor(np.asarray(offered), dtype=torch.float32), torch.tensor(np.asarray(bought), dtype=torch.float32)
        self.trained, self.history = [], []
        for n in range(self.networks):
            self.trained.append(self._train(x, t, y, self.seed + n))
        return self

    def _train(self, x, t, y, seed):
        torch.manual_seed(seed)
        mixed = torch.randperm(len(y))
        watch, learn = mixed[: len(y) // 10], mixed[len(y) // 10 :]     # a tenth decides when to stop
        net, loss = UpliftNet(x.shape[1]), nn.BCEWithLogitsLoss()
        tuner = torch.optim.AdamW([{"params": [*net.shared.parameters(), *net.base.parameters()], "weight_decay": 1e-3},
                                   {"params": net.lift.parameters(), "weight_decay": 1e-1}], lr=self.rate)
        best, kept, waited, losses = float("inf"), None, 0, []
        for _ in range(self.epochs):
            net.train()
            for rows in learn[torch.randperm(len(learn))].split(self.batch):
                base, lift = net(x[rows])
                tuner.zero_grad()
                loss(base + t[rows] * lift, y[rows]).backward()
                tuner.step()
            net.eval()
            with torch.no_grad():
                base, lift = net(x[watch])
                now = loss(base + t[watch] * lift, y[watch]).item()
            losses.append(now)
            if now < best - 1e-5:
                best, kept, waited = now, {k: v.clone() for k, v in net.state_dict().items()}, 0
            elif (waited := waited + 1) >= self.patience:
                break
        self.history.append(losses)
        net.load_state_dict(kept)
        return net.eval()

    def score(self, x):
        with torch.no_grad():
            out = [net(self._ready(x)) for net in self.trained]
            return np.mean([(torch.sigmoid(b + l) - torch.sigmoid(b)).numpy() for b, l in out], axis=0)


def save(model, names):
    """Keeps the trained networks as plain arrays, so the app can use them without loading PyTorch."""
    layers = lambda part: [(m.weight.numpy().astype(np.float64), m.bias.numpy().astype(np.float64)) for m in part if isinstance(m, nn.Linear)]
    with torch.no_grad():
        nets = [{"shared": layers(n.shared), "base": layers(n.base), "lift": layers(n.lift)} for n in model.trained]
    joblib.dump({"names": names, "gaps": model.gaps, "prepare": model.prepare, "nets": nets}, ROOT / "data" / "models" / "network.joblib")


def score_all(leave_out=(), name="scores_network"):
    """Scores every customer with networks that never saw them, and saves the result.
    This runs as its own program: PyTorch and LightGBM each bring their own threading library, and loading both in one can crash a Mac."""
    df = load("train", "valid")
    x, out = df[[f for f in feature_names(df) if f not in leave_out]], np.zeros(len(df))
    for n, (learn, score) in enumerate(folds(df), 1):
        model = NetworkUplift().fit(x.iloc[learn], df.offered.to_numpy()[learn], df.bought.to_numpy()[learn])
        out[score] = model.score(x.iloc[score])
        print(f"  part {n} of 5: stopped after {[len(h) for h in model.history]} rounds", flush=True)
    df[["client_id"]].assign(score=out).to_parquet(ROOT / "data" / f"{name}.parquet", index=False)


def score_test():
    """Trains on everyone outside the test group, then scores the test group."""
    df, test = load("train", "valid"), load("test")
    names = feature_names(df)
    model = NetworkUplift().fit(df[names], df.offered.to_numpy(), df.bought.to_numpy())
    (ROOT / "data" / "models").mkdir(exist_ok=True)
    save(model, names)
    test[["client_id"]].assign(score=model.score(test[names])).to_parquet(ROOT / "data" / "scores_network_test.parquet", index=False)


def score_emails(step):
    """The same networks on the e-mail experiment, for each e-mail against none. 'learn' scores the 70% five ways, 'test' scores the 30%."""
    from targeting.emails import FEATURES, against_none, load_emails
    for choice in (1, 2):
        d = against_none(load_emails("learn"), choice)
        if step == "learn":
            out = np.zeros(len(d))
            for learn, score in folds(d):
                out[score] = NetworkUplift().fit(d[FEATURES].iloc[learn], d.offered.to_numpy()[learn], d.bought.to_numpy()[learn]).score(d[FEATURES].iloc[score])
        else:
            out = NetworkUplift().fit(d[FEATURES], d.offered.to_numpy(), d.bought.to_numpy()).score(load_emails("test")[FEATURES])
        np.save(ROOT / "data" / "emails" / f"network_{step}_{choice}.npy", out)


if __name__ == "__main__":
    if "emails" in sys.argv[1:]:
        score_emails(sys.argv[2])
    elif "test" in sys.argv[1:]:
        score_test()
    elif "without" in sys.argv[1:]:
        score_all(("age", "is_female", "is_male"), "scores_network_without")
    else:
        score_all()
