import numpy as np
import pandas as pd
import pytest

from targeting.build import ROOT

pytestmark = pytest.mark.skipif(not (ROOT / "data" / "models" / "models.joblib").exists(), reason="run bash start.sh first")
SHOPPER = {"days_since_visit": 9, "visits": 12, "visits_30d": 3, "spend_per_visit": 400, "spend_30d": 1200, "points_spent": 30, "stores": 2, "age": 41, "gender": "F", "card_age_days": 500}


@pytest.fixture(scope="module")
def live():
    from targeting.live import Live
    return Live()


def test_saved_models_repeat_the_final_test(live):
    """Includes the neural network, which runs here without PyTorch."""
    people = pd.read_parquet(ROOT / "data" / "final_customers.parquet").iloc[:500]
    net = pd.read_parquet(ROOT / "data" / "scores_network_test.parquet").iloc[:500]
    views, _, uplift, buys = live.score(people[live.names])
    assert np.allclose(views["Neural network"], net.score, atol=1e-5)
    assert np.allclose(uplift, people.uplift, atol=1e-5) and np.allclose(buys, people.buy_if_offered, atol=1e-6)


def test_a_new_customer_can_be_scored(live):
    from targeting.live import Customer
    a = live.one(Customer(**SHOPPER))
    assert 0 <= a["without"] <= 1 and abs(np.mean([v["points"] for v in a["views"]]) - a["average_view"]) < 1e-9
    assert live.one(Customer(**SHOPPER | {"age": None, "gender": None}))["with"] > 0


def test_frequent_shoppers_are_likelier_to_buy_anyway(live):
    from targeting.live import Customer
    often = live.one(Customer(**SHOPPER | {"days_since_visit": 1, "visits": 60, "visits_30d": 18, "spend_30d": 7200}))
    seldom = live.one(Customer(**SHOPPER | {"days_since_visit": 25, "visits": 4, "visits_30d": 1, "spend_30d": 400}))
    assert often["without"] > seldom["without"]


def test_impossible_details_are_refused():
    from fastapi.testclient import TestClient
    from targeting.app import app
    web = TestClient(app)
    assert web.post("/api/score", json=SHOPPER).status_code == 200
    assert web.post("/api/score", json=SHOPPER | {"visits_30d": 40}).status_code == 422
    assert web.post("/api/score", json=SHOPPER | {"age": 5}).status_code == 422


def test_a_list_can_be_scored():
    from fastapi.testclient import TestClient
    from targeting.app import app
    web = TestClient(app)
    example = web.get("/api/template.csv").text
    a = web.post("/api/score-list", content=example).json()
    assert [c["name"] for c in a["customers"]] == ["Customer A", "Customer B", "Customer C"] and not a["problems"]
    lines = example.splitlines()
    b = web.post("/api/score-list", content="\n".join([lines[0], lines[1], lines[2].replace(",45,", ",many,")])).json()
    assert len(b["customers"]) == 1 and "visits in the last four months" in b["problems"][0]
    assert b["customers"][0]["uplift"] == pytest.approx(a["customers"][0]["uplift"])
    assert "missing" in web.post("/api/score-list", content="customer,age\nA,30").json()["detail"]
    assert web.post("/api/score-list", content="").status_code == 422
