# Results

## Do the at-risk flags work? (backtest)

For every month-end from 2011-01 to 2015-06 the rules were applied with only the information available on that day. Evaluated: open orders that are not yet overdue and are scheduled within the next 90 days. Outcome: delivered after the scheduled date. An order can appear in several snapshots.

The rules were reviewed on 2011-2013; 2014-2015 was not used for any decision.

| period | snapshots | distinct orders | late rate (all) |
|---|---:|---:|---:|
| 2011-2013 (rule review) | 36 | 3735 | 18.1% |
| 2014-2015 (hold-out) | 18 | 2326 | 15.5% |

**Late rate by risk level**

| risk level | 2011-2013: orders | late rate | lift | 2014-2015: orders | late rate | lift |
|---|---:|---:|---:|---:|---:|---:|
| High | 1172 | 30.2% | 1.67x | 833 | 46.3% | 2.99x |
| Medium | 1492 | 17.3% | 0.96x | 1571 | 22.1% | 1.43x |
| Low | 6401 | 16.0% | 0.89x | 3458 | 5.0% | 0.33x |

**As a worklist (hold-out 2014-2015)**

- *High* only: precision 46.3%, catches 42.6% of late orders
- *High + Medium*: precision 30.5%, catches 80.8% of late orders while flagging 41.0% of open orders

**Single rules**

| rule | in score | 2011-2013: late if flagged | otherwise | 2014-2015: late if flagged | otherwise |
|---|---|---:|---:|---:|---:|
| Vendor + shipment mode late in >= 25 % of deliveries (last 12 months) | yes | 27.6% | 15.4% | 42.6% | 4.7% |
| Destination late in >= 25 % of deliveries (last 12 months) | yes | 22.6% | 16.9% | 26.0% | 11.6% |
| PO not placed by the typical lead time for this shipment mode | no (info only) | 0.0% | 18.2% | 2.4% | 15.7% |

The PO rule was planned as the strongest signal but points the wrong way: when the PO goes out late, the scheduled delivery date is set later as well. It stays visible as a process-step status but does not raise the risk level.

## Dashboard snapshot 2015-06-30

- Orders in scope: 10313, open: 301 (value 31.8 M USD)
- On-time delivery, last 90 days: 94.4%

| risk level | open orders |
|---|---:|
| Overdue | 3 |
| High | 21 |
| Medium | 64 |
| Low | 213 |

| current step | open orders |
|---|---:|
| Delivered to client | 277 |
| PO placed with vendor | 24 |
