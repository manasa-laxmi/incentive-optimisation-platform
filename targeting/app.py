"""The web app. It works on the 40,008 test customers, whom no model saw while learning."""
import io
import json
import os
import threading
import time
import webbrowser
from typing import Annotated

import numpy as np
import pandas as pd
import uvicorn
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from targeting.build import ROOT
from targeting.decide import Offer, expected_profit, measured_profit, plan, top
from targeting.live import Customer, Live

WEB, REPORTS = ROOT / "web", ROOT / "reports"
people = pd.read_parquet(ROOT / "data" / "app.parquet")
N = len(people)
uplift, buys, likely, proof = (people[c].to_numpy() for c in ("uplift", "buy_if_offered", "likely", "proof"))
offered, bought = people.offered.to_numpy(), people.bought.to_numpy()
WHY = [c for c in people if c.startswith("why: ")]
app = FastAPI(title="Incentive Optimisation Platform")
live = Live()

Money = Annotated[float, Query(ge=0, le=5000)]


def offer_from(value, cashback, message):
    return Offer(value=value, cashback=cashback, message=message)


def total(values):
    """A total for the whole list with its 95% range."""
    return {"value": float(values.sum()), "low": float(values.sum() - 1.96 * values.std() * np.sqrt(N)), "high": float(values.sum() + 1.96 * values.std() * np.sqrt(N))}


@app.get("/api/plan")
def make_plan(value: Money, cashback: Money, message: Money, budget: float | None = Query(None, ge=0)):
    offer = offer_from(value, cashback, message)
    chosen = plan(uplift, buys, offer, budget)
    share, earned = float(chosen.mean()), measured_profit(offered, bought, proof, buys, offer)
    options = {"Our plan": chosen.astype(float), "Same number, picked at random": np.full(N, share),
               "Same number, likeliest buyers": top(likely, share).astype(float), "Contact everyone": np.ones(N)}
    cost = offer.message + offer.cashback * buys
    order = np.argsort(-expected_profit(uplift, buys, offer) / np.maximum(cost, 1e-9), kind="stable")
    running, gained, spent = (np.r_[0, np.cumsum(v[order])] for v in (earned, proof, cost))
    steps = np.linspace(0, N, 51).astype(int)
    return {"customers": N, "contacted": int(chosen.sum()), "cost": float(cost[chosen].sum()), "extra": total(chosen * proof),
            "anyway": float(((buys - uplift) * chosen).sum()), "expected_extra": float((uplift * chosen).sum()), "buyers": float((buys * chosen).sum()),
            "options": [{"name": n, "contacted": float(p.sum()), "extra": float((p * proof).sum()), "profit": total(p * earned)} for n, p in options.items()],
            "curve": [{"share": float(s / N), "profit": float(running[s]), "extra": float(gained[s]), "cost": float(spent[s])} for s in steps], "most_useful_budget": float(cost[plan(uplift, buys, offer)].sum())}


@app.get("/api/list.csv")
def contact_list(value: Money, cashback: Money, message: Money, budget: float | None = Query(None, ge=0)):
    offer = offer_from(value, cashback, message)
    chosen = plan(uplift, buys, offer, budget)
    out = pd.DataFrame({"customer_id": people.client_id, "chance_without_offer": (buys - uplift).clip(0, 1).round(3), "chance_with_offer": buys.round(3),
                        "uplift": uplift.round(3), "expected_profit": expected_profit(uplift, buys, offer).round(2)})[chosen].sort_values("expected_profit", ascending=False)
    return StreamingResponse(io.StringIO(out.to_csv(index=False)), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=contact_list.csv"})


@app.get("/api/map")
def customer_map(value: Money, cashback: Money, message: Money):
    """A random 4,000 customers for the picture."""
    pick = np.sort(np.random.default_rng(3).choice(N, 4000, replace=False))
    chosen = plan(uplift, buys, offer_from(value, cashback, message))
    return {"id": pick.tolist(), "without": (buys - uplift)[pick].round(4).tolist(), "uplift": uplift[pick].round(4).tolist(), "contact": chosen[pick].astype(int).tolist()}


@app.get("/api/customer/{n}")
def customer(n: int):
    if not 0 <= n < N:
        raise HTTPException(404, "There is no such customer.")
    p = people.iloc[n]
    num = lambda c: None if pd.isna(p[c]) else float(p[c])
    facts = {c: num(c) for c in ("visits", "visits_30d", "days_since_visit", "spend_30d", "spend_per_visit", "points_spent", "age", "card_age_days")}
    return {"id": n, "facts": facts, "typical": {c: float(people[c].median()) for c in facts}, "without": float(np.clip(buys[n] - uplift[n], 0, 1)), "with": float(buys[n]), "uplift": float(uplift[n]),
            "rank": float((uplift > uplift[n]).mean()), "why": [{"name": c[5:], "points": float(p[c])} for c in WHY if c != "why: Average customer"], "average": float(p["why: Average customer"])}


@app.post("/api/score")
def score_customer(customer: Customer):
    """Runs all four models now, for a customer who isn't on the list."""
    if customer.visits_30d > customer.visits:
        raise HTTPException(422, "Visits in the last 30 days can't be more than visits in the last four months.")
    start = time.perf_counter()
    answer = live.one(customer)
    return answer | {"rank": float((uplift > answer["uplift"]).mean()), "milliseconds": (time.perf_counter() - start) * 1000}


COLUMNS = {"days_since_visit": "days since last visit", "visits": "visits in the last four months", "visits_30d": "visits in the last 30 days", "spend_per_visit": "spend per visit",
           "spend_30d": "spent in the last 30 days", "points_spent": "loyalty points used", "stores": "different stores visited", "age": "age", "gender": "gender (F or M)", "card_age_days": "days since they got the card"}
MOST_ROWS = 500


@app.get("/api/template.csv")
def template():
    """An example file with three made-up customers, to copy."""
    rows = [("Customer A", 12, 8, 2, 380, 760, 0, 1, 34, "F", 410), ("Customer B", 1, 45, 14, 520, 7280, 150, 3, 52, "M", 620), ("Customer C", 21, 3, 1, 290, 290, 40, 1, "", "", 90)]
    return Response(pd.DataFrame(rows, columns=["customer", *COLUMNS.values()]).to_csv(index=False), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=customers_example.csv"})


@app.post("/api/score-list")
async def score_list(request: Request):
    """Scores a CSV file of customers. Nothing in the file is saved."""
    text = await request.body()
    if len(text) > 1_000_000:
        raise HTTPException(413, "The file is too large. Use at most 500 customers.")
    try:
        table = pd.read_csv(io.BytesIO(text), dtype=str, encoding="utf-8-sig", keep_default_na=False)
    except Exception:
        raise HTTPException(422, "This doesn't look like a CSV file. Save the spreadsheet as CSV and try again.")
    table.columns = [str(c).strip().lower() for c in table.columns]
    names = {c: next((k for k in (words, c, words.split(" (")[0]) if k in table), None) for c, words in COLUMNS.items()}
    missing = [COLUMNS[c] for c, k in names.items() if k is None and c not in ("age", "gender")]
    if missing:
        raise HTTPException(422, "These columns are missing: " + ", ".join(missing) + ". Download the example file to see the right headings.")
    if not 0 < len(table) <= MOST_ROWS:
        raise HTTPException(422, f"The file needs between 1 and {MOST_ROWS} customers. This one has {len(table)}.")
    good, problems = [], []
    for n, row in enumerate(table.to_dict("records"), 2):
        cell = {c: (row[k].strip() or None) if k else None for c, k in names.items()}
        cell["gender"] = (cell["gender"] or "")[:1].upper() or None
        who = (row.get("customer") or "").strip()[:80] or f"Row {n}"
        try:
            customer = Customer(**cell)
            if customer.visits_30d > customer.visits:
                raise ValueError("visits in the last 30 days are more than visits in four months")
            good.append((who, customer))
        except ValidationError as e:
            problems.append(f"Row {n} ({who}): check " + ", ".join(sorted({COLUMNS[p["loc"][0]] for p in e.errors()})))
        except ValueError as e:
            problems.append(f"Row {n} ({who}): {e}")
    if not good:
        raise HTTPException(422, "No customer could be read. " + problems[0])
    b, u = live.many([c for _, c in good])
    return {"customers": [{"name": w, "without": float(np.clip(b[i] - u[i], 0, 1)), "with": float(b[i]), "uplift": float(u[i])} for i, (w, _) in enumerate(good)], "problems": problems}


@app.get("/api/example")
def example():
    """A real customer's details, to start the form from."""
    p = people.iloc[int(np.random.default_rng().integers(N))]
    whole = lambda c: None if pd.isna(p[c]) else int(round(p[c]))
    return {c: whole(c) for c in ("days_since_visit", "visits", "visits_30d", "spend_per_visit", "spend_30d", "points_spent", "stores", "age", "card_age_days")} | {"gender": "F" if p.is_female == 1 else "M" if p.is_male == 1 else None}


@app.get("/api/evidence")
def evidence_page():
    ten = pd.qcut(pd.Series(uplift).rank(method="first"), 10, labels=False)
    g = pd.DataFrame({"t": ten, "u": uplift, "p": proof}).groupby("t")
    tenths = [{"predicted": float(r.u * 100), "measured": float(r.p * 100), "error": float(e * 100)} for r, e in zip(g[["u", "p"]].mean().itertuples(), 1.96 * g.p.std() / np.sqrt(g.size()))][::-1]
    by_visits = pd.read_csv(REPORTS / "effect_by_group.csv").query("feature == 'visits'")
    models = pd.read_csv(REPORTS / "models.csv").drop(columns=["beats_likely_buyers", "chance_best_is_better"])
    return {"experiment": json.loads((REPORTS / "experiment.json").read_text()), "visits": by_visits[["group", "bought_if_not", "effect"]].to_dict("records"),
            "models": models.to_dict("records"), "curves": pd.read_csv(REPORTS / "final_curves.csv").to_dict("list"), "model_curves": pd.read_csv(REPORTS / "gain_curves.csv").to_dict("list"), "tenths": tenths, "final": json.loads((REPORTS / "final_test.json").read_text())}


@app.middleware("http")
async def always_fresh(request, answer):
    """Makes the browser check for a newer version of each file, so an update shows straight away."""
    response = await answer(request)
    response.headers["Cache-Control"] = "no-cache"
    return response


@app.get("/api/live-testing")
def live_testing():
    file = REPORTS / "second_test.json"
    if not file.exists():
        raise HTTPException(404, "This part has not been run yet. Stop the app and run bash start.sh again.")
    return json.loads(file.read_text())


@app.get("/")
def home():
    return FileResponse(WEB / "index.html")


app.mount("/", StaticFiles(directory=WEB), name="web")

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8100))
    print(f"Open http://127.0.0.1:{port}  (press Ctrl + C here to stop)")
    if not os.environ.get("NO_BROWSER"):
        threading.Timer(1.5, webbrowser.open, [f"http://127.0.0.1:{port}"]).start()
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")
