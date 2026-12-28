# Power BI report: build guide

The report is built in **Power BI Desktop** (Windows) on top of the CSV files in
[`../data/powerbi`](../data/powerbi). On a Mac, use a Windows VM or build it in the Power BI service.

## 1. Load data

1. *Transform data* → *New parameter* `DataFolder` (text) = path to `data/powerbi\` with a trailing backslash
   (see [`power_query/_DataFolder.pq`](power_query/_DataFolder.pq)).
2. *New source* → *Blank query*, open the *Advanced editor* and paste each file from
   [`power_query/`](power_query):
   - `_LoadCsv` (function) first, then `fact_order`, `fact_order_step`, `fact_snapshot_trend`
   - every block in `dimensions.pq` as its own query, named after the comment above it
3. Disable load for `_LoadCsv` and `DataFolder`.

## 2. Model

Star schema, single-direction filters from the one side:

| from (1) | to (*) | active |
|---|---|---|
| `fact_order[order_id]` | `fact_order_step[order_id]` | yes |
| `dim_vendor[vendor]` | `fact_order[vendor]` | yes |
| `dim_country[country]` | `fact_order[country]` | yes |
| `dim_risk_level[risk_level]` | `fact_order[risk_level]` | yes |
| `dim_risk_level[risk_level]` | `fact_snapshot_trend[risk_level]` | yes |
| `dim_step[step_no]` | `fact_order_step[step_no]` | yes |
| `dim_status[status]` | `fact_order_step[status]` | yes |
| `dim_date[date]` | `fact_order[scheduled_date]` | yes |
| `dim_date[date]` | `fact_order[delivered_date]` | no (use `USERELATIONSHIP`) |

- Mark `dim_date` as date table.
- Sort by column: `dim_status[status]` by `status_sort`, `dim_risk_level[risk_level]` by `risk_sort`,
  `dim_step[step_name]` by `step_no`, `dim_date[month]` by `month_no`.
- Create a table `_Measures` and add the measures from [`measures.dax`](measures.dax).
- *View* → *Themes* → *Browse for themes* → [`theme.json`](theme.json).

## 3. Pages

**1 Overview**
- Cards: `Open Orders`, `At Risk Orders`, `Overdue Orders`, `On-Time Rate Last 90 Days`, `Open Value USD`
- Stacked bar: `fact_order[current_step]` × `Open Orders`, legend `dim_risk_level[risk_level]`
  (colours from `dim_risk_level[color]` via *fx* → *Field value*)
- Line chart: `fact_snapshot_trend[snapshot_date]` × `Open Orders (Trend)`, legend risk level
- Slicers: `dim_vendor[vendor]`, `dim_country[country]`, `fact_order[shipment_mode]`, `fact_order[product_group]`
- Text: `Snapshot Label`

**2 Process steps**
- Matrix: rows `fact_order[order_id]` (filter `is_open = True`), columns `dim_step[step_name]`,
  value `Step Rows`; background colour *fx* → *Field value* → `Status Color`. This gives a status grid
  with one coloured cell per order and step.
- Stacked bar: `dim_step[step_name]` × `Step Rows`, legend `dim_status[status]` (open orders)
- Card: `Steps Overdue`, `Steps Due Soon`, `Step On-Time %`

**3 At-risk worklist**
- Table: order_id, vendor, country, shipment_mode, current_step, scheduled_date, days_to_scheduled,
  risk_level, risk_reasons, value_usd; filter `risk_level` in {Overdue, High, Medium}; sort by
  `risk_level` (sorted by `risk_sort`) then `days_to_scheduled`. Conditional formatting on `risk_level`
  with `Risk Color`.
- Drill-through to page 5 on `order_id`.

**4 Vendor performance**
- Table: vendor, `Delivered Orders`, `On-Time Rate`, `Avg Delay Days (Late Orders)`, `Open Orders`,
  `At Risk Orders`; data bars on `On-Time Rate`.
- Scatter: `On-Time Rate` vs `Open Orders` per vendor.

**5 Order detail** (drill-through, hidden)
- Title: `Order Title`
- Table from `fact_order_step`: step_name, planned_date, actual_date, variance_days, status (`Status Color`)
- Card list: risk_level, risk_reasons, lane_late_rate_12m, country_late_rate_12m

**6 Rule backtest**
- Clustered column: `rule_backtest[risk_level]` × `Backtest Late Rate`, legend `period`
- Text box explaining that the PO rule was dropped from the score (see `../reports/results.md`)

## 4. Refresh with a new snapshot

```bash
PYTHONPATH=src python -m o2d.build --as-of 2015-03-31
```

then *Refresh* in Power BI. All tables are rebuilt for the new snapshot date.
