"""Models that score customers. Each has fit(x, offered, bought) and score(x), where a higher score means contact sooner."""
import numpy as np
from lightgbm import LGBMClassifier, LGBMRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import QuantileTransformer

from targeting.tree import CausalForest, UpliftTree

SEED = 7
OFFER_SHARE = 0.5                       # the experiment gave the offer to half the customers, by design
TREES = dict(n_estimators=150, learning_rate=0.03, num_leaves=15, min_child_samples=400, subsample=0.8, subsample_freq=1,
             colsample_bytree=0.7, reg_lambda=10.0, n_jobs=2, verbose=-1, random_state=SEED)


def classifier(**changes):
    return LGBMClassifier(**(TREES | changes))


def regressor(**changes):
    return LGBMRegressor(**(TREES | changes))


def chance(model, x):
    return model.predict_proba(x)[:, 1]


class LikelyBuyersLogistic:
    """Ordinary response model: how likely is this customer to buy if contacted? It never asks what would happen without the offer."""

    def fit(self, x, offered, bought):
        self.model = make_pipeline(SimpleImputer(strategy="median"), QuantileTransformer(output_distribution="normal", random_state=SEED), LogisticRegression(max_iter=2000))
        self.model.fit(x[offered == 1], bought[offered == 1])
        return self

    def score(self, x):
        return chance(self.model, x)


class LikelyBuyersTrees(LikelyBuyersLogistic):
    """The same question, answered by boosted trees."""

    def fit(self, x, offered, bought):
        self.model = classifier().fit(x[offered == 1], bought[offered == 1])
        return self


class SLearner:
    """One model with the offer as an extra feature. Uplift = prediction with the offer switched on, minus switched off."""

    def fit(self, x, offered, bought):
        self.model = classifier().fit(x.assign(offered=offered), bought)
        return self

    def score(self, x):
        return chance(self.model, x.assign(offered=1)) - chance(self.model, x.assign(offered=0))


class TLearner:
    """Two models, one for each group. Uplift = the difference between their predictions."""

    def fit(self, x, offered, bought):
        self.with_offer = classifier().fit(x[offered == 1], bought[offered == 1])
        self.without = classifier().fit(x[offered == 0], bought[offered == 0])
        return self

    def score(self, x):
        return chance(self.with_offer, x) - chance(self.without, x)


class XLearner(TLearner):
    """Starts from the two models, guesses each customer's own uplift, then learns that guess directly (Kuenzel et al., 2019)."""

    def fit(self, x, offered, bought):
        super().fit(x, offered, bought)
        a, b = offered == 1, offered == 0
        self.from_offered = regressor().fit(x[a], bought[a] - chance(self.without, x[a]))
        self.from_others = regressor().fit(x[b], chance(self.with_offer, x[b]) - bought[b])
        return self

    def score(self, x):
        return OFFER_SHARE * self.from_others.predict(x) + (1 - OFFER_SHARE) * self.from_offered.predict(x)


MODELS = {"Likely buyers (logistic)": LikelyBuyersLogistic, "Likely buyers (trees)": LikelyBuyersTrees,
          "S-learner": SLearner, "T-learner": TLearner, "X-learner": XLearner}


class SingleTree:
    """One uplift tree from tree.py. The easiest model to read."""

    def fit(self, x, offered, bought):
        self.model = UpliftTree(depth=4, smallest=2000, seed=SEED).fit(x, offered, bought)
        return self

    def score(self, x):
        return self.model.predict(x)


class Forest(SingleTree):
    """The causal forest from tree.py. It learns from surprises (bought, minus the chance expected from the customer's features),
    so that its splits follow the offer and not ordinary buying habits."""

    def fit(self, x, offered, bought):
        expected = cross_val_predict(classifier(), x, bought, cv=3, method="predict_proba")[:, 1]
        self.model = CausalForest(seed=SEED).fit(x, offered, bought - expected)
        return self


OWN_MODELS = {"Uplift tree (own code)": SingleTree, "Causal forest (own code)": Forest}
