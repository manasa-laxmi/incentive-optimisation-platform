# Incentive Optimisation Platform

**Uplift modelling to decide who should receive cashback, coupons and offers.**

A web application that decides which customers should receive an offer. It predicts how much an offer *changes* each person's chance of buying, and contacts only the people worth the cost.

![Home page of the application](docs/home.jpg)

Purchases are real, from an experiment with 200,039 shoppers. Rupee amounts are assumptions, and nothing is sent to anyone.

The [product and technical document](docs/product-and-technical-document.pdf) covers the use cases, design, models and test results. The [user guide](docs/user-guide.pdf) explains each screen.

## The idea

Companies usually send offers to likely buyers. Many of them would have bought anyway, so the money changes nothing. This project asks a different question: *who will buy only because of the offer?*

```mermaid
flowchart LR
  E[Random experiment<br/>half got an offer] --> F[26 features<br/>DuckDB, SQL]
  F --> M[Four models<br/>predict the change]
  M --> P{Profit rule<br/>worth the cost?}
  O[Offer and budget] --> P
  P -- yes --> C[Contact list]
  P -- no --> L[Left out]
```

## Results on 40,008 customers the models never saw

The model, costs and six questions were written down in [FINAL_TEST_PLAN.md](docs/FINAL_TEST_PLAN.md) first. All six answers were yes.

| Plan, with ₹10 cashback | Extra purchases per 1,000 customers | Profit per 1,000 customers |
|---|---|---|
| **This project's plan** | 22.7 | **₹1,767** (994 to 2,536) |
| Same number, picked at random | 10.6 | −₹681 |
| Contact everyone | 30.8 | −₹1,976 |
| Same number, likeliest buyers | 4.9 | −₹2,399 |

If the offer is only a message with no cashback, contacting everyone earns slightly more, and the application says so.

## Was machine learning needed?

| Method, contacting the same number of people | Profit per 1,000 customers |
|---|---|
| **This project's plan** | **₹1,422** |
| Lowest spending in the last 30 days | ₹1,016 |
| 25 groups by visits and spending | ₹814 |

The plan's lead over the best simple rule is ₹406 (108 to 705). Without age and gender, the plan earns ₹1,113 but contacts age groups more evenly. These checks use the 160,031 comparison customers, not the final test group.

## Does it work anywhere else?

The same models, with the same settings, were tested on a second experiment: 64,000 customers of a clothing shop who were sent a men's email, a women's email or none. The questions and the expected answers were written first, in [SECOND_TEST_PLAN.md](docs/SECOND_TEST_PLAN.md).

- **Women's email:** the model ranks customers better than chance. A simple rule, past buyers of women's items first, does as well.
- **Men's email:** almost everyone reacts alike, so there was nothing clear to target.

## Learning during a campaign

A Thompson sampling bandit, written from scratch, starts with no knowledge and learns which offer to send. It was tested by replaying the two real experiments.

| Method | Grocery cashback, profit per 1,000 | Clothing emails, visits per 1,000 |
|---|---|---|
| A/B test | −₹814 | 147 |
| Bandit | −₹422 | **177** |
| Bandit that looks at the customer | **₹753** | 172 |

Customer details pay when an offer costs money and suits only some people. When one offer suits everyone, the simple bandit is enough.

![Live testing screen](docs/learn.jpg)

## Run it

```bash
bash start.sh          # open the app (the first time, it downloads 620 MB and trains the models)
bash start.sh --test   # run the 36 tests
bash start.sh --checks # compare with simple rules, and leave out age and gender
bash start.sh --redo   # train everything again
```

It needs Python 3.10 or later. Training happens once.

## Models

| Model | Built with |
|---|---|
| Likely buyers, for comparison | scikit-learn, LightGBM |
| S-, T- and X-learners | LightGBM |
| Honest uplift tree and causal forest | Own code in NumPy |
| Uplift network with two outputs | PyTorch |
| Average of the S-learner, X-learner, forest and network | The final choice |
| Thompson sampling bandits, with and without customer details | Own code in NumPy |

![Model comparison](docs/models.jpg)

## Technology

| Part | Built with |
|---|---|
| Data | DuckDB, SQL, Parquet, pandas |
| Models | LightGBM, PyTorch, scikit-learn, NumPy |
| Server | Python, FastAPI, Pydantic, Uvicorn |
| Interface | HTML, CSS and JavaScript with Canvas and SVG, no framework. Typeface: IBM Plex Sans (SIL Open Font License) |
| Testing | pytest |

The saved models score new customers live, one at a time or from a CSV file of up to 500. The API is described at `http://127.0.0.1:8100/docs` while the app is running.

## Limits

- The experiment tested a text message. Cashback is assumed to work equally well.
- The shoppers were customers of a Russian grocery chain in 2019. A company would train on its own experiment.
- Only averages over groups can be checked, never one person's prediction.

## Data

X5 RetailHero, from the [scikit-uplift data release](https://github.com/maks-sh/scikit-uplift-data/releases/tag/x5-v1). The start script downloads it. It is not included here, and its own terms apply.

The second experiment is Kevin Hillstrom's [MineThatData E-Mail Analytics Challenge](https://blog.minethatdata.com/2008/03/minethatdata-e-mail-analytics-and-data.html), also downloaded by the start script and checked against its published checksum.
