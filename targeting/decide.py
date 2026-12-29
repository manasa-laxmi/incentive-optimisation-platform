"""Turns scores into a decision: who to contact, given what an offer costs and what an extra purchase is worth.

For one customer, contacting them is expected to earn
    uplift x value of an extra purchase   -   message cost   -   cashback x chance they buy when offered
The last part is what most targeting plans miss: cashback goes to everyone who buys, including people who would have bought anyway.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

from targeting.models import OFFER_SHARE


@dataclass(frozen=True)
class Offer:
    """Every amount is an assumption in rupees. The experiment measured purchases, not money."""
    value: float = 150.0        # profit from one extra purchase
    cashback: float = 10.0      # paid to each contacted customer who buys
    message: float = 0.25       # paid for each customer contacted


class Calibration:
    """Models rank well but understate the largest effects. This straight-line correction makes 'five extra per 100' mean five."""

    def fit(self, score, proof):
        self.slope, self.start = np.polyfit(score, proof, 1)
        return self

    def __call__(self, score):
        return self.start + self.slope * np.asarray(score)


def expected_profit(uplift, buy_if_offered, offer):
    return uplift * offer.value - offer.message - offer.cashback * buy_if_offered


def plan(uplift, buy_if_offered, offer, budget=None):
    """Marks who to contact. Without a budget: everyone expected to earn more than they cost.
    With one: the best return per rupee first, until the money runs out."""
    profit = expected_profit(uplift, buy_if_offered, offer)
    cost = offer.message + offer.cashback * np.asarray(buy_if_offered)
    chosen = profit > 0
    if budget is not None:
        order = np.argsort(-np.where(chosen, profit / np.maximum(cost, 1e-9), -np.inf), kind="stable")
        chosen = np.zeros(len(profit), bool)
        chosen[order[(np.cumsum(cost[order]) <= budget) & (profit[order] > 0)]] = True
    return chosen


def measured_profit(offered, bought, proof, buy_if_offered, offer):
    """Profit from contacting each customer, as the experiment shows it. Only the average over a group means anything."""
    share_buying = buy_if_offered + np.where(offered == 1, (bought - buy_if_offered) / OFFER_SHARE, 0)
    return proof * offer.value - offer.message - offer.cashback * share_buying


def results(policies, offered, bought, proof, buy_if_offered, offer, rounds=2000, seed=7):
    """What each policy would have earned per 1,000 customers on the list, with a 95% range from redrawing the customers."""
    earned = measured_profit(offered, bought, proof, buy_if_offered, offer)
    picks = np.column_stack([np.asarray(p, float) for p in policies.values()])
    money, extra, rng = picks * earned[:, None], picks * proof[:, None], np.random.default_rng(seed)
    draws = np.zeros((rounds, picks.shape[1]))
    for r in range(rounds):
        w = rng.poisson(1.0, len(proof))
        draws[r] = w @ money / w.sum() * 1000
    low, high = np.percentile(draws, [2.5, 97.5], axis=0)
    return pd.DataFrame({"policy": list(policies), "contacted": picks.mean(0), "extra_purchases": extra.mean(0) * 1000,
                         "profit": money.mean(0) * 1000, "low": low, "high": high}), draws


def top(score, share):
    """The highest-scoring share of customers."""
    chosen = np.zeros(len(score), bool)
    chosen[np.argsort(-np.asarray(score), kind="stable")[: int(round(share * len(score)))]] = True
    return chosen
