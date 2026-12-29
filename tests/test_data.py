import gzip
import io

import numpy as np
import pandas as pd
import pytest

from targeting.build import TABLE, feature_names, load
from targeting.data import RAW

pytestmark = pytest.mark.skipif(not TABLE.exists(), reason="run python -m targeting.build first")


@pytest.fixture(scope="module")
def customers():
    return load()


def first_customers_by_hand(n_lines=60_000):
    """Recalculates features with pandas from the start of the raw file, separately from the SQL."""
    with gzip.open(RAW / "purchases.csv.gz", "rt") as f:
        lines = pd.read_csv(io.StringIO("".join(f.readline() for _ in range(n_lines))), dtype={"client_id": str, "transaction_id": str})
    lines = lines[lines.client_id != lines.client_id.iloc[-1]]          # the last customer may be cut off
    receipts = lines.groupby(["client_id", "transaction_id"]).agg(
        spend=("purchase_sum", "first"), earned=("regular_points_received", "first"), express=("express_points_received", "first"),
        used=("regular_points_spent", "first"), used_express=("express_points_spent", "first"), store=("store_id", "first"), lines=("product_id", "size"))
    g = receipts.groupby("client_id")
    return pd.DataFrame({"visits": g.size(), "spend": g.spend.sum(), "points_earned": g.earned.sum() + g.express.sum(),
                         "points_spent": -(g.used.sum() + g.used_express.sum()), "stores": g.store.nunique(), "products_per_visit": g.lines.mean()})


def test_features_match_a_separate_calculation(customers):
    mine = first_customers_by_hand()
    both = customers.set_index("client_id").loc[lambda d: d.index.isin(mine.index)]
    assert len(both) > 100
    for f in mine:
        np.testing.assert_allclose(both[f], mine.loc[both.index, f], rtol=1e-6, atol=1e-4, err_msg=f)


def test_nothing_from_after_the_offer_is_used(customers):
    clients = pd.read_csv(RAW / "clients.csv.gz", dtype={"client_id": str}, parse_dates=["first_redeem_date"]).set_index("client_id")
    later = clients.first_redeem_date.reindex(customers.client_id).to_numpy() > np.datetime64("2019-03-19")
    assert later.sum() > 20_000
    assert (customers.has_redeemed[later] == 0).all() and customers.days_to_first_redeem[later].isna().all()


def test_answers_are_not_among_the_features(customers):
    assert not {"offered", "bought", "split", "client_id"} & set(feature_names(customers))


def test_split_is_even_and_separate(customers):
    assert customers.client_id.is_unique
    assert customers.split.value_counts(normalize=True).round(3).to_dict() == {"train": 0.6, "test": 0.2, "valid": 0.2}
    rates = customers.groupby("split")[["offered", "bought"]].mean()
    assert (rates.max() - rates.min() < 0.001).all()


def test_table_is_the_same_every_time(customers):
    from targeting.build import build
    again, _ = build(save=False)
    pd.testing.assert_frame_equal(again, customers, check_dtype=False, check_exact=True)
