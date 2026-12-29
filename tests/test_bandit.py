import json

import numpy as np
import pytest

from targeting.bandit import Bandit, ContextualBandit, Evenly, replay
from targeting.build import ROOT


@pytest.fixture(scope="module")
def shop():
    """Made-up customers. Offer 1 suits one half and offer 2 the other half, so no single offer is best."""
    rng = np.random.default_rng(1)
    kind, sent = rng.integers(2, size=30_000), rng.integers(3, size=30_000)
    chance = np.where(sent == 0, 0.10, np.where(sent == kind + 1, 0.30, 0.10))
    return np.column_stack([np.ones(len(kind)), kind * 2.0 - 1]), sent, (rng.random(len(kind)) < chance).astype(float)


def test_an_even_test_reports_the_true_average(shop):
    r = replay(Evenly, *shop, 3, runs=30)
    assert abs(r["rate"].mean() - shop[2].mean()) < 0.003 and np.allclose(r["chosen"].mean(0), 1 / 3, atol=0.01)


def test_details_help_when_customers_differ(shop):
    plain, details = (replay(m, *shop, 3, runs=20)["rate"].mean() for m in (Bandit, ContextualBandit))
    assert plain < 0.22 and details > 0.27


def test_a_bandit_finds_the_best_offer():
    rng = np.random.default_rng(2)
    sent = rng.integers(3, size=12_000)
    result = (rng.random(len(sent)) < np.array([0.05, 0.20, 0.10])[sent]).astype(float)
    r = replay(Bandit, np.ones((len(sent), 1)), sent, result, 3, runs=20)
    assert r["chosen"][:, 1].min() > 0.8


def test_the_belief_matches_the_textbook_formula():
    """The step-by-step updates must equal solving the whole regression at once."""
    rng = np.random.default_rng(3)
    x, y = rng.normal(size=(200, 4)), rng.normal(size=200)
    b = ContextualBandit(1, 1, 4, rng)
    for v, r in zip(x, y):
        b.learn(np.array([0]), v[None], np.array([0]), np.array([r]))
    assert np.allclose(b.weights[0, 0], np.linalg.solve(np.eye(4) + x.T @ x, x.T @ y))


@pytest.mark.skipif(not (ROOT / "data" / "emails" / "hillstrom.csv").exists(), reason="run bash start.sh first")
def test_the_second_dataset_is_split_once_and_evenly():
    from targeting.emails import FEATURES, against_none, load_emails
    learn, test = load_emails("learn"), load_emails("test")
    assert len(learn) == 44_800 and len(test) == 19_200 and not set(learn.client_id) & set(test.client_id)
    d = against_none(learn, 1)
    assert abs(d.offered.mean() - 0.5) < 0.01 and not {"visit", "spend", "conversion"} & set(d) and set(FEATURES) < set(d)


@pytest.mark.skipif(not (ROOT / "reports" / "second_test.json").exists(), reason="run bash start.sh first")
def test_the_live_testing_screen_gets_its_numbers():
    from fastapi.testclient import TestClient
    from targeting.app import app
    d = TestClient(app).get("/api/live-testing").json()
    assert len(d["questions"]) == 5
    for methods in (d["emails"], d["grocery"]["methods"]):
        for m in methods.values():
            assert len(m["path"]) == 51 and np.allclose(np.sum(m["sent"], axis=0), 1, atol=1e-6)
    assert json.loads((ROOT / "reports" / "second_test.json").read_text()) == d
