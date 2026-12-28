# Order-to-Delivery Dashboard

Power BI dashboard that tracks orders from the purchase order to the delivery, shows the status of
every process step and flags orders at risk of arriving late. A Python pipeline builds the data
model and the at-risk rules; a backtest checks whether the flags actually predict late deliveries.

![preview](reports/figures/dashboard_preview.png)
*Preview of the overview page drawn with matplotlib from the exported tables. The Power BI report is
built on the same tables, see [`powerbi/`](powerbi).*

## Data

SCMS Delivery History Dataset: 10,324 order lines from 2006-2015 with vendor, product, destination,
shipment mode and the dates of each process step. Public dataset originally published by USAID;
`scripts/download_data.py` pulls it from the Kaggle mirror because data.usaid.gov is offline.

## Process steps

| # | step | target date | notes |
|---|---|---|---|
| 1 | Quote sent | none (start of the process) | missing for ~26 % of orders ("Pre-PQ Process") |
| 2 | PO placed with vendor | scheduled date - 25th percentile of PO lead time per shipment mode | only for direct drops; orders from the regional distribution centre are shipped from stock |
| 3 | Delivered to client | scheduled delivery date | |
| 4 | Delivery recorded | delivery + 7 days | |

Status per step on the snapshot date: *Done on time*, *Done late*, *Open - on track*,
*Open - due soon* (target within 14 days), *Overdue*, *Not applicable*, *Not recorded*
(date missing in the source although the order moved on).

## Snapshot logic

The dashboard shows the situation on a **snapshot date** (default 30 June 2015). Everything that
happened after that date is hidden: open orders really are open, and the risk rules only use
deliveries that were already completed. Targets (PO lead times) are learned from orders delivered
before the snapshot. `python -m o2d.build --as-of <date>` rebuilds every table for another date.

## At-risk rules

| rule | counts to risk score |
|---|---|
| Vendor + shipment mode delivered late in >= 25 % of cases over the last 12 months (min. 10 deliveries; falls back to vendor) | yes |
| Destination country delivered late in >= 25 % of cases over the last 12 months | yes |
| PO not placed by the planned date | no, information only (see below) |

Risk level of an open order: **Overdue** (scheduled date passed), **High** (both rules),
**Medium** (one rule), **Low** (none). The 25 % threshold (about twice the long-run late rate) was
set before looking at outcomes.

## Results

Backtest over 54 month-end snapshots. Evaluated: open orders not yet overdue and scheduled within
the next 90 days. Rules were reviewed on 2011-2013; 2014-2015 was not used for any decision.
Full numbers: [`reports/results.md`](reports/results.md).

| risk level | 2011-2013 late rate | 2014-2015 late rate (hold-out) | hold-out lift |
|---|---:|---:|---:|
| High | 30.2 % | **46.3 %** | 3.0x |
| Medium | 17.3 % | 22.1 % | 1.4x |
| Low | 16.0 % | **5.0 %** | 0.3x |
| all evaluated | 18.1 % | 15.5 % | |

![backtest](reports/figures/backtest_by_risk_level.png)

- On the hold-out, *High + Medium* flag 41 % of open orders and contain **81 % of the orders that
  ended up late**; *High* alone has 46 % precision.
- In 2011-2013 the separation is much weaker (High 30 % vs. Low 16 %). The rules depend on how
  stable vendor performance is; in the later years a few lanes were consistently late, which the
  12-month history picks up well.
- **A rule that did not work:** "PO not placed by the planned date" was meant to be the main signal.
  In the backtest, orders flagged by it were almost never late (0-2 % vs. ~16-18 %), because the
  scheduled delivery date is set after the PO. It stays visible as the status of step 2 but does
  not raise the risk level. This was decided on 2011-2013 data only.
- Known limitation: hard thresholds make counts jump when a large lane crosses 25 %
  (e.g. RDC truck shipments in February 2014, visible in the trend chart).

**Snapshot 30 June 2015:** 301 open orders (32 M USD), 3 overdue, 21 high, 64 medium, 213 low;
on-time delivery over the last 90 days 94 %.

## Power BI

[`data/powerbi/`](data/powerbi) holds the model as CSV files:

| table | grain |
|---|---|
| `fact_order` | one row per order: dates, current step, risk level, reasons |
| `fact_order_step` | one row per order and process step: planned / actual date, status, variance |
| `fact_snapshot_trend` | open orders per month-end snapshot, risk level and current step |
| `rule_backtest` | late rate per risk level and period |
| `dim_date`, `dim_vendor`, `dim_country`, `dim_step`, `dim_status`, `dim_risk_level` | dimensions with sort order and colours |

[`powerbi/`](powerbi) contains the Power Query scripts, DAX measures, theme and a page-by-page build
guide: overview, process-step status grid, at-risk worklist with drill-through to order detail,
vendor performance and the rule backtest.

## Usage

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt

python scripts/download_data.py                      # -> data/raw/
PYTHONPATH=src python -m o2d.build                   # snapshot 2015-06-30
PYTHONPATH=src python -m o2d.build --as-of 2015-03-31
pytest -q
```

## Layout

```
src/o2d/
  data.py       load and clean the source file
  steps.py      process steps, targets, status per step on a snapshot date
  risk.py       at-risk rules, risk level and reasons
  snapshot.py   order and step tables for one snapshot
  evaluate.py   backtest of the rules over month-end snapshots
  report.py     results.md, backtest chart, dashboard preview
  build.py      CLI: export Power BI tables and reports
powerbi/        Power Query, DAX, theme, build guide
data/powerbi/   exported tables (snapshot 2015-06-30)
reports/        backtest results and figures
tests/          step status cases, no-look-ahead test, export checks
```
