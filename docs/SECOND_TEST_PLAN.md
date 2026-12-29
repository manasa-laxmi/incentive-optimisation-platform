# Second test plan

Written on 29 December 2026, before the second test group was used. The data is the Hillstrom e-mail experiment: 64,000 customers of a clothing shop, sent a men's e-mail, a women's e-mail or none at random. 30% of customers (19,200) were set aside first. Only the overall averages of the whole file had been seen, to check that the copy was genuine.

**Fixed in advance**

- Result measured: whether the customer visited the shop's website within two weeks. Purchases are too rare here (about 1%) to compare models.
- Models: the same four as on the grocery data, with the same settings, averaged. Nothing was tuned for this data.
- Simple rule: customers who bought women's items in the past year first, then by amount spent.
- Bandits: Thompson sampling, with and without customer details. The caution setting is 0.3, chosen on the learning customers of both experiments.
- Campaign replay: 400 campaigns, each on a fresh redraw of the test customers. A range is the middle 95% of campaigns.

**Questions, with what the learning customers suggest**

1. Women's e-mail: does the model's ranking beat random order? *Expected: yes.*
2. Women's e-mail: does the model beat the simple rule? *Expected: no.*
3. Men's e-mail: does the model's ranking beat random order? *Expected: unclear.*
4. Does the bandit bring more visits than an A/B test? *Expected: yes.*
5. Do customer details help the bandit here? *Expected: no.*

A question is answered yes only if the whole 95% range is above zero. Results are reported whatever they are.
