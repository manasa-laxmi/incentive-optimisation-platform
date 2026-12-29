import pytest

from targeting.build import ROOT

pytestmark = pytest.mark.skipif(not (ROOT / "data" / "app.parquet").exists(), reason="run bash start.sh first")
USUAL = {"value": 150, "cashback": 10, "message": 0.25}


@pytest.fixture(scope="module")
def web():
    from fastapi.testclient import TestClient
    from targeting.app import app
    return TestClient(app)


def test_plan_matches_the_final_test(web):
    import json
    d, saved = web.get("/api/plan", params=USUAL).json(), json.loads((ROOT / "reports" / "final_test.json").read_text())
    for mine, theirs in ((0, 3), (3, 0)):
        assert d["options"][mine]["profit"]["value"] / d["customers"] * 1000 == pytest.approx(saved["policies"][theirs]["profit"], rel=1e-6)


def test_each_amount_is_used(web):
    base = web.get("/api/plan", params=USUAL).json()["contacted"]
    assert web.get("/api/plan", params=USUAL | {"value": 300}).json()["contacted"] > base
    assert web.get("/api/plan", params=USUAL | {"cashback": 25}).json()["contacted"] < base
    assert web.get("/api/plan", params=USUAL | {"message": 3}).json()["contacted"] < base


def test_budget_and_download(web):
    d = web.get("/api/plan", params=USUAL | {"budget": 5000}).json()
    rows = web.get("/api/list.csv", params=USUAL | {"budget": 5000}).text.strip().splitlines()
    assert d["cost"] <= 5000 and len(rows) == d["contacted"] + 1


def test_reasons_add_up_and_odd_requests_are_refused(web):
    c = web.get("/api/customer/5").json()
    assert -15 < sum(w["points"] for w in c["why"]) + c["average"] < 60
    assert web.get("/api/customer/999999").status_code == 404
    assert web.get("/api/plan", params=USUAL | {"value": -1}).status_code == 422
    assert web.get("/api/evidence").status_code == 200 and "Incentive Optimisation Platform" in web.get("/").text
