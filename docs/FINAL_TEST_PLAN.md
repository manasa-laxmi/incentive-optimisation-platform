# Final test plan

Written on 28 December 2026, before the test group was scored. The 40,008 test customers were set aside in stage 1 and used in no model, comparison or cost calculation. (They were included in the stage 1 check that the experiment was fair, and in its overall average effect.)

**Fixed in advance**

- Model: average of the S-learner, X-learner, causal forest and neural network, trained on the other 160,031 customers with the settings from stage 3.
- Offer: an extra purchase is worth Rs 150, cashback is Rs 10 for each buyer contacted, and a message costs Rs 0.25. These amounts are assumptions.
- Decision rule: contact a customer only when their expected profit is above zero.

**Questions**

1. Does the ranking beat contacting people at random, and beat ranking by likely buyers? (Qini)
2. Does contacting the top 20% bring more extra purchases than contacting a random 20%?
3. Does the plan earn more than contacting everyone, more than contacting the same number at random, and more than doing nothing?

A question is answered yes only if the whole 95% range is above zero. Results are reported whatever they are.
