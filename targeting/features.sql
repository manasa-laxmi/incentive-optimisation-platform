-- One row per customer in the experiment. Everything uses only what was known before the offer was sent.
-- Money is added up in whole hundredths and time in whole hours, so the totals are exact and the same on every run.
-- Each line of purchases is one product on a receipt. The receipt total and points repeat on every line, so receipts are built first.

create or replace macro mean(total, n) as total::double / n;
create or replace macro spread(total, squares, n) as case when n > 1 then sqrt(greatest(0, (squares * n - total * total)::double / (n * (n - 1)::hugeint))) end;

create or replace table receipts as
select p.client_id,
       p.transaction_id,
       any_value(p.transaction_datetime)                               as visited_at,
       any_value(round(p.purchase_sum * 100)::bigint)                                       as spend,
       any_value(round((p.regular_points_received + p.express_points_received) * 100)::bigint) as points_earned,
       any_value(round(p.express_points_received * 100)::bigint)                            as express_earned,
       -any_value(round((p.regular_points_spent + p.express_points_spent) * 100)::bigint)     as points_spent,
       any_value(p.store_id)                                           as store_id,
       count(*)                                                        as lines,
       round(sum(p.product_quantity) * 1000)::bigint                                         as units
from read_csv(getvariable('purchases'), types = {'client_id': 'varchar', 'transaction_id': 'varchar', 'store_id': 'varchar', 'product_id': 'varchar'}) p
semi join people using (client_id)
group by p.client_id, p.transaction_id;

create or replace table cutoff as select max(visited_at) as t from receipts;

create or replace table gaps as
select client_id, mean(sum(gap), count(gap)) / 24 as days_between_visits, spread(sum(gap), sum(gap * gap), count(gap)) / 24 as visit_gap_spread
from (select client_id, date_diff('hour', lag(visited_at) over (partition by client_id order by visited_at), visited_at) as gap from receipts)
where gap is not null
group by client_id;

create or replace table features as
select q.client_id,
       q.treatment_flg                                                      as offered,
       q.target                                                             as bought,
       -- recency, frequency, money
       date_diff('hour', max(r.visited_at), any_value(k.t)) / 24.0                  as days_since_visit,
       count(r.transaction_id)                                              as visits,
       count(*) filter (r.visited_at > k.t - interval 7 day)                        as visits_7d,
       count(*) filter (r.visited_at > k.t - interval 30 day)                       as visits_30d,
       count(*) filter (r.visited_at > k.t - interval 60 day and r.visited_at <= k.t - interval 30 day) as visits_prev_30d,
       coalesce(sum(r.spend), 0) / 100                                            as spend,
       coalesce(sum(r.spend) filter (r.visited_at > k.t - interval 30 day), 0) / 100      as spend_30d,
       mean(sum(r.spend), count(r.spend)) / 100                                                         as spend_per_visit,
       spread(sum(r.spend), sum(r.spend::hugeint * r.spend), count(r.spend)) / 100                                                 as spend_spread,
       any_value(g.days_between_visits)                                     as days_between_visits,
       any_value(g.visit_gap_spread)                                        as visit_gap_spread,
       -- basket and habits. Times are stored three hours behind Moscow: shopping runs 05:00 to 19:00 in the file, 08:00 to 22:00 in stores.
       mean(sum(r.lines), count(r.lines))                                                         as products_per_visit,
       mean(sum(r.units), count(r.units)) / 1000                                                         as units_per_visit,
       count(distinct r.store_id)                                           as stores,
       avg((dayofweek(r.visited_at + interval 3 hour) in (0, 6))::int)                                as weekend_share,
       avg((hour(r.visited_at + interval 3 hour) >= 18)::int)                                         as evening_share,
       -- loyalty points
       coalesce(sum(r.points_earned), 0) / 100                                    as points_earned,
       coalesce(sum(r.express_earned), 0) / 100                                   as express_points_earned,
       coalesce(sum(r.points_spent), 0) / 100                                     as points_spent,
       avg((r.points_spent > 0)::int)                                       as paid_with_points_share,
       -- customer
       case when any_value(c.age) between 14 and 100 then any_value(c.age) end as age,
       (any_value(c.gender) = 'F')::int                                     as is_female,
       (any_value(c.gender) = 'M')::int                                     as is_male,
       date_diff('day', any_value(c.first_issue_date), any_value(k.t))      as card_age_days,
       -- A first redemption after the cutoff had not happened yet, so it counts as not redeemed.
       coalesce(any_value(c.first_redeem_date) <= any_value(k.t), false)::int as has_redeemed,
       case when any_value(c.first_redeem_date) <= any_value(k.t)
            then greatest(0, date_diff('day', any_value(c.first_issue_date), any_value(c.first_redeem_date))) end as days_to_first_redeem
from people q
cross join cutoff k
join clients c using (client_id)
left join receipts r using (client_id)
left join gaps g using (client_id)
group by q.client_id, q.treatment_flg, q.target
order by q.client_id;
