"""Prepares the test customers for the web app: what they look like, and what pushes each one's uplift up or down.

The reasons come from the X-learner, one of the four models, because its prediction splits exactly into one part per feature.
No customer's own result is used here."""
import joblib
import numpy as np
import pandas as pd

from targeting.build import ROOT, feature_names, load
from targeting.models import OFFER_SHARE

GROUPS = {"How recently they shopped": ["days_since_visit", "visits_7d"],
          "How often they shop": ["visits", "visits_30d", "visits_prev_30d", "days_between_visits", "visit_gap_spread"],
          "How much they spend": ["spend", "spend_30d", "spend_per_visit", "spend_spread"],
          "How they use loyalty points": ["points_earned", "express_points_earned", "points_spent", "paid_with_points_share", "has_redeemed", "days_to_first_redeem"],
          "What and when they buy": ["products_per_visit", "units_per_visit", "stores", "weekend_share", "evening_share"],
          "Age, gender and card age": ["age", "is_female", "is_male", "card_age_days"]}


def reasons(model, x):
    """Percentage points each group of features adds to or takes from the average uplift. They add up to the X-learner's prediction."""
    parts = OFFER_SHARE * model.from_others.predict(x, pred_contrib=True) + (1 - OFFER_SHARE) * model.from_offered.predict(x, pred_contrib=True)
    where = {name: i for i, name in enumerate(x)}
    out = pd.DataFrame({group: parts[:, [where[f] for f in fs]].sum(axis=1) * 100 for group, fs in GROUPS.items()})
    out["Average customer"] = parts[:, -1] * 100
    return out


if __name__ == "__main__":
    df, test = load("train", "valid"), pd.read_parquet(ROOT / "data" / "final_customers.parquet")
    names = feature_names(df)
    assert sorted(names) == sorted(f for fs in GROUPS.values() for f in fs)
    model = joblib.load(ROOT / "data" / "models" / "models.joblib")["x"]
    why = reasons(model, test[names])
    assert np.allclose(why.sum(axis=1) / 100, model.score(test[names]), atol=1e-6)
    pd.concat([test, why.add_prefix("why: ")], axis=1).to_parquet(ROOT / "data" / "app.parquet", index=False)
    print("App data ready.")
