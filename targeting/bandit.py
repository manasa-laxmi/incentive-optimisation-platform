"""Learning which offer to send while a campaign is running.

An A/B test splits customers evenly until the end, so many receive the weaker offer. A bandit starts evenly, then sends more of
what works. A contextual bandit also looks at who the customer is, so different people can get different offers.

Every method here uses Thompson sampling: keep a range of belief about each offer, draw one value from each range, and send the
offer whose draw is highest. Uncertain offers still get tried, and poor ones fade away.

How it is tested fairly (replay; Li et al., 2011): the real e-mails were sent at random. Customers arrive in a random order and the
bandit chooses for each. If its choice is what the customer really received, the real result counts and the bandit learns from it.
If not, the customer is skipped, because nobody knows what would have happened.
"""
import numpy as np


class Evenly:
    """An ordinary A/B test: every offer is equally likely, all the way through."""

    def __init__(self, runs, choices, inputs, rng):
        self.runs, self.choices, self.rng = runs, choices, rng

    def choose(self, x):
        return self.rng.integers(self.choices, size=self.runs)

    def learn(self, who, x, choice, result):
        pass


class Bandit(Evenly):
    """Thompson sampling without looking at the customer. Belief about each offer: a Beta range from successes and failures."""

    def __init__(self, runs, choices, inputs, rng):
        super().__init__(runs, choices, inputs, rng)
        self.good, self.bad = np.ones((runs, choices)), np.ones((runs, choices))

    def choose(self, x):
        return self.rng.beta(self.good, self.bad).argmax(axis=1)

    def learn(self, who, x, choice, result):
        self.good[who, choice] += result
        self.bad[who, choice] += 1 - result


class ContextualBandit(Evenly):
    """Thompson sampling with a small linear model per offer: result = customer details x weights. The belief is a normal range around
    the weights, and shrinks as results arrive. `caution` widens it, so more is tried before settling."""

    def __init__(self, runs, choices, inputs, rng, caution=0.3, prior=1.0):
        super().__init__(runs, choices, inputs, rng)
        self.caution = caution
        self.spread = np.tile(np.eye(inputs) / prior, (runs, choices, 1, 1))        # inverse of (prior + sum of x x')
        self.sums, self.weights = np.zeros((runs, choices, inputs)), np.zeros((runs, choices, inputs))

    def choose(self, x):
        middle = np.einsum("rad,rd->ra", self.weights, x)
        width = np.sqrt(np.einsum("rd,rade,re->ra", x, self.spread, x))
        return (middle + self.caution * width * self.rng.standard_normal(middle.shape)).argmax(axis=1)

    def learn(self, who, x, choice, result):
        s, v = self.spread[who, choice], x[who]
        sv = np.einsum("nde,ne->nd", s, v)
        s = s - np.einsum("nd,ne->nde", sv, sv) / (1 + np.einsum("nd,nd->n", v, sv))[:, None, None]     # updates the inverse directly
        self.spread[who, choice] = s
        self.sums[who, choice] += v * result[:, None]
        self.weights[who, choice] = np.einsum("nde,ne->nd", s, self.sums[who, choice])


def replay(method, x, sent, result, choices, runs=200, seed=7, keep=None, worth=None, resample=False, **settings):
    """Runs a method many times on different orders of the same customers, all at once. Returns each run's results per customer counted,
    the share of each offer sent, and the average path over time.

    With resample, each run draws its customers afresh, so the runs also show how much luck in the customers matters.
    worth (optional) gives each customer's measured profit from being contacted, as in decide.measured_profit. The choice made for every
    customer is then valued, counted or not, which is steadier. The choice never uses that customer's own result."""
    rng = np.random.default_rng(seed)
    orders = np.array([rng.integers(len(sent), size=len(sent)) if resample else rng.permutation(len(sent)) for _ in range(runs)])
    model = method(runs, choices, x.shape[1], rng, **settings)
    keep = keep or len(sent) // choices * 95 // 100
    counted, total = np.zeros(runs, int), np.zeros(runs)
    chosen, path = np.zeros((runs, choices)), np.zeros((runs, keep), np.int8)
    picks = np.full((runs, keep), -1, np.int8)
    value = np.zeros((runs, len(sent)), np.float32) if worth is not None else None
    for step in range(len(sent)):
        i = orders[:, step]
        a = model.choose(x[i])
        if worth is not None:
            value[:, step] = np.where(a == 1, worth[i], 0)
        who = np.flatnonzero((a == sent[i]) & (counted < keep))
        if len(who) == 0:
            continue
        r = result[i[who]]
        model.learn(who, x[i], a[who], r)
        path[who, counted[who]], picks[who, counted[who]] = r, a[who]
        chosen[who, a[who]] += 1
        total[who] += r
        counted[who] += 1
    return {"counted": counted, "rate": total / counted, "chosen": chosen / counted[:, None], "path": path, "picks": picks, "value": value}


def inputs(df, features, like=None):
    """Customer details on a common scale, with a constant. `like` gives the customers whose averages set the scale."""
    like = df if like is None else like
    m, s = like[features].mean(), like[features].std()
    return np.column_stack([np.ones(len(df)), ((df[features] - m) / s).to_numpy()])
