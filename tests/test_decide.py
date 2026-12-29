import numpy as np
import pytest

from targeting.decide import Calibration, Offer, expected_profit, measured_profit, plan, top


def test_profit_by_hand():
    # 10 extra per 100 x Rs 150 = 15.  60 in 100 buy x Rs 10 = 6.  One message = 0.25.
    assert expected_profit(0.10, 0.60, Offer(150, 10, 0.25)) == pytest.approx(15 - 6 - 0.25)


def test_plan_contacts_only_people_who_pay_for_themselves():
    uplift, buys = np.array([0.10, 0.01, 0.05]), np.array([0.5, 0.9, 0.5])
    assert plan(uplift, buys, Offer(150, 10, 0.25)).tolist() == [True, False, True]


def test_budget_is_respected_and_spent_on_the_best_first():
    rng = np.random.default_rng(0)
    uplift, buys, offer = rng.uniform(0, 0.2, 5000), rng.uniform(0.2, 0.9, 5000), Offer(150, 10, 0.25)
    cost = offer.message + offer.cashback * buys
    free, tight = plan(uplift, buys, offer), plan(uplift, buys, offer, budget=2000)
    assert cost[tight].sum() <= 2000 < cost[free].sum() and (free | ~tight).all()
    rate = expected_profit(uplift, buys, offer) / cost
    assert rate[tight].min() >= rate[free & ~tight].max()
    assert not plan(uplift, buys, offer, budget=0).any()


def test_measured_profit_is_right_on_average():
    rng = np.random.default_rng(1)
    n, offer = 400_000, Offer(150, 10, 0.25)
    offered = rng.integers(0, 2, n)
    bought = (rng.random(n) < 0.4 + 0.08 * offered).astype(int)
    proof = (bought - 0.44) * np.where(offered == 1, 2, -2)
    assert measured_profit(offered, bought, proof, np.full(n, 0.5), offer).mean() == pytest.approx(0.08 * 150 - 0.25 - 10 * 0.48, abs=0.6)


def test_calibration_and_top():
    score = np.linspace(0, 1, 100)
    assert Calibration().fit(score, 0.01 + 1.3 * score)(0.5) == pytest.approx(0.66)
    assert top(score, 0.2).sum() == 20 and top(score, 0.2)[-20:].all()
