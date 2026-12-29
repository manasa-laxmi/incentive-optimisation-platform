"""The test described in SECOND_TEST_PLAN.md, and the bandit on the grocery experiment, where offers cost money."""
import json
import subprocess
import sys

import numpy as np
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import QuantileTransformer

from targeting.bandit import Bandit, ContextualBandit, Evenly, inputs, replay
from targeting.build import ROOT, feature_names
from targeting.decide import Offer, measured_profit, plan
from targeting.emails import CHOICES, FEATURES, against_none, load_emails
from targeting.evaluate import evidence
from targeting.models import chance, classifier
from targeting.second import TEAM, spread
from targeting.stage4 import prepare

OFFER = Offer(value=150, cashback=10, message=0.25)


def over_time(values, points=51, width=0.08):
    """The average of a column range around each moment of the campaign, from start to end."""
    n = values.shape[1]
    out = []
    for m in np.linspace(0, 1, points):
        a, b = max(0, m - width / 2), min(1, m + width / 2)
        out.append(float(values[:, int(a * n):max(int(b * n), int(a * n) + 1)].mean()))
    return out


def middle(v):
    return [float(np.mean(v)), *(float(q) for q in np.percentile(v, [2.5, 97.5]))]


def rankings():
    learn, test = load_emails("learn"), load_emails("test")
    subprocess.run([sys.executable, "-m", "targeting.network", "emails", "test"], check=True, cwd=ROOT)
    out = {}
    for choice in (1, 2):
        d, new = against_none(learn, choice), against_none(test, choice)
        keep = test.choice.isin([0, choice]).to_numpy()
        x, t, y = d[FEATURES], d.offered.to_numpy(), d.bought.to_numpy()
        scores = [m().fit(x, t, y).score(new[FEATURES]) for m in TEAM.values()] + [np.load(ROOT / "data" / "emails" / f"network_test_{choice}.npy")[keep]]
        proof = evidence(new.offered.to_numpy(), new.bought.to_numpy(), chance(classifier().fit(x, y), new[FEATURES]))
        rule = new.womens.to_numpy() + new.history.to_numpy() * 1e-6 + np.random.default_rng(3).random(len(new)) * 1e-9
        ours = spread(np.mean(scores, axis=0), proof, rule)
        out[CHOICES[choice]] = {"customers": len(new), "everyone": float(proof.mean() * 1000), "qini": ours[0], "top_20": ours[1], "qini_lead": ours[2], "top_20_lead": ours[3], "rule_qini": spread(rule, proof)[0]}
    return out


def campaigns(runs=400):
    learn, test = load_emails("learn"), load_emails("test")
    x, sent, visited = inputs(test, FEATURES, learn), test.choice.to_numpy(), test.visit.to_numpy()
    out, rates = {}, {}
    for name, method in (("A/B test", Evenly), ("Bandit", Bandit), ("Bandit with details", ContextualBandit)):
        r = replay(method, x, sent, visited, 3, runs=runs, keep=6000, resample=True)
        assert (r["counted"] == 6000).all(), "A campaign ran out of customers."
        rates[name] = r["rate"] * 1000
        out[name] = {"visits": middle(rates[name]), "path": [v * 1000 for v in over_time(r["path"].astype(np.float32))], "sent": [over_time((r["picks"] == a).astype(np.float32)) for a in range(3)], "mix": r["chosen"].mean(0).tolist()}
    return out, {"bandit_lead": middle(rates["Bandit"] - rates["A/B test"]), "details_lead": middle(rates["Bandit with details"] - rates["Bandit"])}


def grocery(runs=40):
    """The comparison customers, so the grocery test group stays closed. Profit is measured as in decide.py."""
    df, _, t, y, proof, uplift, buys = prepare()
    earned = measured_profit(t, y, proof, buys, OFFER)
    details = SimpleImputer(strategy="median").fit_transform(df[feature_names(df)])
    x = np.column_stack([np.ones(len(df)), QuantileTransformer(output_distribution="normal", subsample=50_000, random_state=7).fit_transform(details) / 2])
    result = y - (OFFER.cashback * y + OFFER.message) * t / OFFER.value          # in units of one extra purchase
    out, all_runs = {}, {}
    for name, method, seen in (("A/B test", Evenly, x[:, :1]), ("Bandit", ContextualBandit, x[:, :1]), ("Bandit with details", ContextualBandit, x)):
        r = replay(method, seen, t, result, 2, runs=runs, worth=earned, resample=True)
        all_runs[name] = r["value"].mean(axis=1) * 1000
        out[name] = {"profit": middle(all_runs[name]), "path": [v * 1000 for v in over_time(r["value"])], "sent": [over_time((r["picks"] == a).astype(np.float32)) for a in range(2)], "mix": r["chosen"].mean(0).tolist()}
    return {"methods": out, "customers": len(df), "details_lead": middle(all_runs["Bandit with details"] - all_runs["Bandit"]), "over_test": middle(all_runs["Bandit with details"] - all_runs["A/B test"]),
            "trained_plan": float((plan(uplift, buys, OFFER) * earned).mean() * 1000), "everyone": float(earned.mean() * 1000)}


if __name__ == "__main__":
    print("The e-mail experiment: training on 44,800 customers, testing on 19,200", flush=True)
    models = rankings()
    methods, leads = campaigns()
    w, m = models["Womens E-Mail"], models["Mens E-Mail"]
    questions = [("1. Women's e-mail: the model beats random order (Qini)", w["qini"]), ("2. Women's e-mail: the model beats the simple rule (Qini)", w["qini_lead"]), ("3. Men's e-mail: the model beats random order (Qini)", m["qini"]),
                 ("4. The bandit beats an A/B test (visits per 1,000)", leads["bandit_lead"]), ("5. Customer details help the bandit (visits per 1,000)", leads["details_lead"])]
    for q, (v, low, high) in questions:
        print(f"{'YES' if low > 0 else 'NO ':3}  {q}: {v:.1f} ({low:.1f} to {high:.1f})")
    print({k: [round(q) for q in v["visits"]] for k, v in methods.items()}, "visits per 1,000")
    print("\nThe grocery experiment with Rs 10 cashback: a campaign that starts knowing nothing (Rs per 1,000)", flush=True)
    shop = grocery()
    for name, v in shop["methods"].items():
        print(f"  {name:20} {v['profit'][0]:7.0f} ({v['profit'][1]:.0f} to {v['profit'][2]:.0f}), last tenth {v['path'][-3]:.0f}")
    print(f"  Details add {shop['details_lead'][0]:.0f} ({shop['details_lead'][1]:.0f} to {shop['details_lead'][2]:.0f}). The plan trained beforehand earns {shop['trained_plan']:.0f}.")
    (ROOT / "reports" / "second_test.json").write_text(json.dumps({"customers": 19200, "questions": [{"name": q, "result": v} for q, v in questions], "models": models, "emails": methods, "leads": leads, "grocery": shop}, indent=1))
