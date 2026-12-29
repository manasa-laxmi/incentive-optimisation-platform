"""Scores a customer on the spot with the four saved models. The same steps as the final test, for people who were not in it."""
import joblib
import numpy as np
import pandas as pd
from pydantic import BaseModel, Field

from targeting.build import ROOT, feature_names, load
from targeting.explain import reasons
from targeting.models import chance


class Customer(BaseModel):
    """What the app asks for. These ten details describe a shopper well enough to find similar ones."""
    days_since_visit: float = Field(ge=0, le=120)
    visits: int = Field(ge=1, le=300)
    visits_30d: int = Field(ge=0, le=150)
    spend_per_visit: float = Field(ge=0, le=20000)
    spend_30d: float = Field(ge=0, le=200000)
    points_spent: float = Field(ge=0, le=50000)
    stores: int = Field(ge=1, le=50)
    age: int | None = Field(None, ge=14, le=100)
    gender: str | None = Field(None, pattern="^(F|M)$")
    card_age_days: int = Field(ge=0, le=5000)


def network(saved, x):
    """The neural network written out: multiply, add, keep what is above zero, repeat. Matches PyTorch's answer."""
    z0 = np.hstack([saved["prepare"].transform(x[saved["names"]]), np.isnan(x[saved["gaps"]].to_numpy(float))]).astype(np.float64)
    relu, chance_of = lambda v: np.maximum(v, 0), lambda v: 1 / (1 + np.exp(-v))
    out = []
    for net in saved["nets"]:
        z = z0
        for w, b in net["shared"]:
            z = relu(z @ w.T + b)
        head = lambda part: (relu(z @ part[0][0].T + part[0][1]) @ part[1][0].T + part[1][1])[:, 0]
        base, lift = head(net["base"]), head(net["lift"])
        out.append(chance_of(base + lift) - chance_of(base))
    return np.mean(out, axis=0)


class Live:
    def __init__(self):
        folder = ROOT / "data" / "models"
        self.saved, self.net = joblib.load(folder / "models.joblib"), joblib.load(folder / "network.joblib")
        self.names = self.saved["names"]
        known = load("train", "valid")
        assert self.names == feature_names(known)
        self.known = known[self.names]
        self.asked = [c for c in Customer.model_fields if c in self.names]
        self.sorted = {c: np.sort(self.known[c].dropna().to_numpy()) for c in self.asked}
        self.places = np.column_stack([self.place(c, self.known[c].to_numpy(float)) for c in self.asked])

    def place(self, column, values):
        """Where a value falls among all customers, from 0 (lowest) to 1 (highest). Unknown counts as the middle."""
        s = self.sorted[column]
        at = (np.searchsorted(s, values, "left") + np.searchsorted(s, values, "right")) / 2 / len(s)
        return np.where(np.isnan(values), 0.5, at)

    def score(self, x):
        """x has one row per customer and all 26 features."""
        s, xl, forest = (self.saved[k] for k in ("s", "x", "forest"))
        views = {"S-learner": s.score(x), "X-learner": xl.score(x), "Causal forest": forest.score(x), "Neural network": network(self.net, x)}
        average = np.mean(list(views.values()), axis=0)
        return views, average, self.saved["correct"](average), chance(s.model, x.assign(offered=1))

    def complete(self, customer):
        """Fills in the features the app doesn't ask for, using the 200 most similar customers."""
        given = {c: np.nan if getattr(customer, c) is None else float(getattr(customer, c)) for c in self.asked}
        here = np.array([self.place(c, np.array([given[c]]))[0] for c in self.asked])
        near = np.argpartition(((self.places - here) ** 2).sum(axis=1), 200)[:200]
        row = self.known.iloc[near].median()
        row["has_redeemed"] = round(row["has_redeemed"])
        for c, v in given.items():
            row[c] = v
        row["is_female"], row["is_male"] = float(customer.gender == "F"), float(customer.gender == "M")
        row["spend"] = max(row["visits"] * row["spend_per_visit"], row["spend_30d"])
        return row.to_frame().T.astype(float)[self.names]

    def many(self, customers):
        """Scores a list in one go. Returns the chance with the offer and the uplift for each."""
        _, _, uplift, buys = self.score(pd.concat([self.complete(c) for c in customers], ignore_index=True))
        return buys, uplift

    def one(self, customer):
        x = self.complete(customer)
        views, average, uplift, buys = self.score(x)
        why = reasons(self.saved["x"], x).iloc[0]
        return {"views": [{"name": k, "points": float(v[0] * 100)} for k, v in views.items()], "average_view": float(average[0] * 100),
                "uplift": float(uplift[0]), "with": float(buys[0]), "without": float(np.clip(buys[0] - uplift[0], 0, 1)),
                "why": [{"name": k, "points": float(v)} for k, v in why.items() if k != "Average customer"], "average": float(why["Average customer"])}
