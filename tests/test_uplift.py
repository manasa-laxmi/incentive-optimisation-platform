import numpy as np
import pandas as pd
import pytest

from targeting.evaluate import SHARES, evidence, gain_curve, qini
from targeting.models import MODELS


@pytest.fixture(scope="module")
def made_up():
    """Made-up customers whose true uplift is known: it depends only on b, while buying depends mostly on a."""
    rng = np.random.default_rng(1)
    n = 30_000
    x = pd.DataFrame(rng.normal(size=(n, 5)), columns=list("abcde"))
    base = 1 / (1 + np.exp(-1.2 * x.a))
    lift = np.where(x.b > 0.5, 0.25, 0.0) * (1 - base)
    offered = rng.integers(0, 2, n)
    bought = (rng.random(n) < base + lift * offered).astype(int)
    return x, offered, bought, base.to_numpy(), np.asarray(lift)


def test_evidence_averages_to_the_true_effect(made_up):
    x, offered, bought, base, lift = made_up
    assert abs(evidence(offered, bought, base).mean() - lift.mean()) < 0.015


def test_curve_starts_at_zero_and_ends_at_the_whole_effect(made_up):
    x, offered, bought, base, lift = made_up
    proof = evidence(offered, bought, base)
    curve = gain_curve(lift, proof)
    assert curve[0] == 0 and curve[-1] == pytest.approx(proof.mean() * 1000)
    assert qini(gain_curve(lift, proof)) > 5 > abs(qini(gain_curve(np.random.default_rng(0).random(len(lift)), proof)))


@pytest.mark.parametrize("name", ["S-learner", "T-learner", "X-learner"])
def test_uplift_models_find_the_real_pattern(made_up, name):
    x, offered, bought, base, lift = made_up
    half = len(x) // 2
    model = MODELS[name]().fit(x[:half], offered[:half], bought[:half])
    found = np.corrcoef(model.score(x[half:]), lift[half:])[0, 1]
    likely = MODELS["Likely buyers (trees)"]().fit(x[:half], offered[:half], bought[:half])
    assert found > 0.6 and found > np.corrcoef(likely.score(x[half:]), lift[half:])[0, 1] + 0.3
