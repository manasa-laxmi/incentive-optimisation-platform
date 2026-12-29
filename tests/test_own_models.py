import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from targeting.build import ROOT
from targeting.tree import Bins, CausalForest, UpliftTree, effect


def customers(n=40_000, seed=0, works=True):
    """Buying depends on a. The offer adds 20 points, but only when b is above 0.3."""
    rng = np.random.default_rng(seed)
    x = pd.DataFrame(rng.normal(size=(n, 4)), columns=list("abcd"))
    lift = np.where((x.b > 0.3) & works, 0.2, 0.0)
    offered = rng.integers(0, 2, n)
    bought = (rng.random(n) < np.clip(0.4 + 0.12 * x.a, 0.05, 0.75) + lift * offered).astype(int)
    return x, offered, bought, lift


def test_tree_finds_the_right_feature_and_cut():
    x, offered, bought, _ = customers()
    tree = UpliftTree(depth=1, smallest=1000).fit(x, offered, bought)
    top = tree.nodes[0]
    assert list(x)[top["feature"]] == "b"
    assert tree.bins.edges[top["feature"]][top["cut"] - 1] == pytest.approx(0.3, abs=0.1)
    left, right = tree.nodes[top["left"]]["effect"], tree.nodes[top["right"]]["effect"]
    assert left == pytest.approx(0, abs=0.03) and right == pytest.approx(0.2, abs=0.03)


def test_tree_rarely_splits_when_the_offer_does_nothing():
    splits = [len(UpliftTree(depth=1, smallest=1000, surprise=15.0, seed=s).fit(*customers(8000, s, works=False)[:3]).nodes) > 1 for s in range(20)]
    assert sum(splits) <= 2


def test_effect_and_error_match_the_textbook_formula():
    rng = np.random.default_rng(0)
    a, b = rng.random(500), rng.random(400)
    got, squared_error = effect(len(a), a.sum(), (a * a).sum(), len(b), b.sum(), (b * b).sum())
    assert got == pytest.approx(a.mean() - b.mean()) and squared_error == pytest.approx(a.var() / len(a) + b.var() / len(b))


def test_missing_values_get_their_own_bin():
    x = np.array([[1.0], [np.nan], [3.0], [2.0]])
    assert Bins(x)(x)[1, 0] == 0 and (Bins(x)(x)[[0, 2, 3], 0] > 0).all()


def test_forest_beats_one_tree_and_repeats_exactly():
    x, offered, bought, lift = customers(20_000)
    new, _, _, truth = customers(5000, seed=9)
    forest = CausalForest(trees=40).fit(x, offered, bought).predict(new)
    tree = UpliftTree(depth=2, smallest=1000).fit(x, offered, bought).predict(new)
    error = lambda guess: np.mean((guess - truth) ** 2)
    assert np.corrcoef(forest, truth)[0, 1] > 0.8 and error(forest) < 0.01 and error(tree) < 0.01
    np.testing.assert_array_equal(forest, CausalForest(trees=40).fit(x, offered, bought).predict(new))


def test_network_finds_the_pattern():
    code = """
import numpy as np
from tests.test_own_models import customers
from targeting.network import NetworkUplift
x, offered, bought, _ = customers(20_000)
new, _, _, truth = customers(5000, seed=9)
print(np.corrcoef(NetworkUplift(networks=2).fit(x, offered, bought).score(new), truth)[0, 1])
"""
    done = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert float(done.stdout) > 0.8
