"""An uplift tree and a causal forest, written from scratch with NumPy.

An ordinary decision tree splits customers to separate buyers from non-buyers. This one splits them to separate people the offer
changes a lot from people it changes a little. At each step it:
  1. measures the offer's effect on both sides of every possible split (average with the offer, minus average without);
  2. asks how surprising the gap between the two effects is, given how noisy they are (a squared t-statistic);
  3. keeps the most surprising split, and stops when none is surprising enough or a side has too few customers.
"""
import numpy as np


class Bins:
    """Turns each feature into at most 64 steps, so the tree tries 64 cut points and not every value. Bin 0 is 'missing'."""

    def __init__(self, x, steps=63):
        x = np.asarray(x, float)
        self.edges = [np.unique(np.nanquantile(c, np.linspace(0, 1, steps + 1)[1:-1])) for c in x.T]
        self.size = steps + 2
        self.missing = np.isnan(x).any(axis=0)

    def __call__(self, x):
        x = np.asarray(x, float)
        out = np.empty(x.shape, dtype=np.uint8)
        for j, edges in enumerate(self.edges):
            out[:, j] = np.where(np.isnan(x[:, j]), 0, 1 + np.searchsorted(edges, x[:, j], side="left"))
        return out


def effect(n1, s1, q1, n0, s0, q0):
    """Effect and its squared error from counts, sums and sums of squares, with (1) and without (0) the offer."""
    with np.errstate(divide="ignore", invalid="ignore"):
        m1, m0 = s1 / n1, s0 / n0
        return m1 - m0, (q1 / n1 - m1**2) / n1 + (q0 / n0 - m0**2) / n0


class UpliftTree:
    """honest=True uses half the customers to choose the splits and the other half to measure the effects. A tree that does both
    with the same people exaggerates, because it has already picked the splits that looked best on them (Athey and Imbens, 2016)."""

    def __init__(self, depth=4, smallest=1000, surprise=8.0, features=None, honest=True, seed=0):
        self.depth, self.smallest, self.surprise, self.features, self.honest, self.rng = depth, smallest, surprise, features, honest, np.random.default_rng(seed)

    def fit(self, x, offered, outcome, bins=None, binned=None):
        self.bins = bins or Bins(x)
        b = self.bins(x) if binned is None else binned
        t, y = np.asarray(offered).astype(bool), np.asarray(outcome, float)
        chooses = self.rng.random(len(y)) < 0.5 if self.honest else np.ones(len(y), bool)
        self.nodes = []
        self._grow(b, t, y, np.flatnonzero(chooses), np.flatnonzero(~chooses) if self.honest else np.flatnonzero(chooses), 0)
        return self

    def _grow(self, b, t, y, choose, measure, level):
        me = len(self.nodes)
        with_, without = y[measure[t[measure]]], y[measure[~t[measure]]]
        self.nodes.append({"effect": with_.mean() - without.mean(), "error": np.sqrt(with_.var() / len(with_) + without.var() / len(without)),
                           "without_offer": without.mean(), "customers": len(measure)})
        split = self._best_split(b, t, y, choose) if level < self.depth else None
        if split:
            j, cut = split
            go = b[measure, j] <= cut
            # Both sides must also have enough customers in the half that measures the effect.
            if min(self._least(t, measure[go]), self._least(t, measure[~go])) >= self.smallest / 4:
                left = b[choose, j] <= cut
                self.nodes[me] |= {"feature": j, "cut": cut}
                self.nodes[me]["left"] = self._grow(b, t, y, choose[left], measure[go], level + 1)
                self.nodes[me]["right"] = self._grow(b, t, y, choose[~left], measure[~go], level + 1)
        return me

    @staticmethod
    def _least(t, rows):
        ones = t[rows].sum()
        return min(ones, len(rows) - ones)

    def _best_split(self, b, t, y, rows):
        size, p = self.bins.size, b.shape[1]
        tried = np.arange(p) if self.features is None else self.rng.choice(p, min(p, self.features), replace=False)
        best, answer = self.surprise, None
        groups = [(rows[t[rows]], y[rows[t[rows]]]), (rows[~t[rows]], y[rows[~t[rows]]])]
        for j in tried:
            left = []
            for who, v in groups:
                c = b[who, j]
                left += [np.cumsum(np.bincount(c, minlength=size)), np.cumsum(np.bincount(c, v, size)), np.cumsum(np.bincount(c, v * v, size))]
            right = [a[-1] - a for a in left]
            enough = np.minimum(np.minimum(left[0], left[3]), np.minimum(right[0], right[3])) >= self.smallest / 4
            if not enough.any():
                continue
            (el, vl), (er, vr) = effect(*left), effect(*right)
            with np.errstate(divide="ignore", invalid="ignore"):
                score = np.where(enough, (el - er) ** 2 / (vl + vr), 0)
            cut = int(np.nanargmax(score))
            if score[cut] > best:
                best, answer = score[cut], (int(j), cut)
        return answer

    def predict(self, x=None, binned=None):
        b = self.bins(x) if binned is None else binned
        out, stack = np.empty(len(b)), [(0, np.arange(len(b)))]
        while stack:
            n, rows = stack.pop()
            node = self.nodes[n]
            if "feature" not in node:
                out[rows] = node["effect"]
                continue
            go = b[rows, node["feature"]] <= node["cut"]
            stack += [(node["left"], rows[go]), (node["right"], rows[~go])]
        return out

    def rules(self, names, n=0, indent=""):
        """The tree in plain words."""
        node = self.nodes[n]
        about = f"{node['effect'] * 100:+.1f} per 100 (+/- {196 * node['error']:.1f}), {node['without_offer']:.0%} buy anyway, {node['customers']:,} customers"
        if "feature" not in node:
            return f"{indent}{about}\n"
        j, cut = node["feature"], node["cut"]
        edges = self.bins.edges[j]
        test = f"{names[j]} is missing" if cut == 0 else f"{names[j]} <= {edges[min(cut, len(edges)) - 1]:.4g}" + (" or missing" if self.bins.missing[j] else "")
        other = f"{names[j]} is known" if cut == 0 else f"{names[j]} > {edges[min(cut, len(edges)) - 1]:.4g}"
        return f"{indent}{test}\n{self.rules(names, node['left'], indent + '   ')}{indent}{other}\n{self.rules(names, node['right'], indent + '   ')}"


class CausalForest:
    """Many honest uplift trees, each grown on a random half of the customers with random features, then averaged.
    One tree is easy to read but jumpy. Averaging trees that disagree smooths that out."""

    def __init__(self, trees=200, depth=6, smallest=400, surprise=0.0, features=9, share=0.5, seed=0):
        self.settings = dict(depth=depth, smallest=smallest, surprise=surprise, features=features)
        self.trees, self.share, self.seed = trees, share, seed

    def fit(self, x, offered, outcome):
        self.bins = Bins(x)
        b, t, y, rng = self.bins(x), np.asarray(offered), np.asarray(outcome, float), np.random.default_rng(self.seed)
        self.grown = []
        for n in range(self.trees):
            rows = rng.choice(len(y), int(self.share * len(y)), replace=False)
            self.grown.append(UpliftTree(**self.settings, seed=[self.seed, n]).fit(None, t[rows], y[rows], self.bins, b[rows]))
        return self

    def predict(self, x):
        b = self.bins(x)
        return np.mean([tree.predict(binned=b) for tree in self.grown], axis=0)
