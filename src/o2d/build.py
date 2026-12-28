"""Build the Power BI dataset and the backtest report.

    python -m o2d.build                     # snapshot 2015-06-30
    python -m o2d.build --as-of 2014-12-31
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from o2d.data import RAW_FILE, load_orders
from o2d.evaluate import HOLDOUT_START, backtest, summarize
from o2d.report import plot_backtest, plot_preview, render_markdown
from o2d.risk import RISK_HIGH, RISK_LOW, RISK_MEDIUM, RISK_NONE, RISK_OVERDUE
from o2d.snapshot import build_snapshot
from o2d.steps import (
    DONE_LATE,
    DONE_ON_TIME,
    NOT_APPLICABLE,
    NOT_RECORDED,
    NOT_STARTED,
    OPEN_DUE_SOON,
    OPEN_ON_TRACK,
    OVERDUE,
    STEPS,
)

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_AS_OF = "2015-06-30"
TREND_MONTHS = 18

STATUS_DIM = [
    # status, sort order, group, colour used in the report
    (OVERDUE, 1, "Open", "#C0392B"),
    (OPEN_DUE_SOON, 2, "Open", "#E67E22"),
    (OPEN_ON_TRACK, 3, "Open", "#2E86C1"),
    (NOT_STARTED, 4, "Open", "#95A5A6"),
    (DONE_LATE, 5, "Done", "#B7950B"),
    (DONE_ON_TIME, 6, "Done", "#239B56"),
    (NOT_RECORDED, 7, "Done", "#BDC3C7"),
    (NOT_APPLICABLE, 8, "n/a", "#D5D8DC"),
]
RISK_DIM = [
    (RISK_OVERDUE, 1, "#C0392B", "Scheduled date passed, not delivered"),
    (RISK_HIGH, 2, "#E67E22", "Both history rules hit"),
    (RISK_MEDIUM, 3, "#F4D03F", "One history rule hit"),
    (RISK_LOW, 4, "#2E86C1", "No rule hit"),
    (RISK_NONE, 5, "#239B56", "Delivered"),
]


def dim_date(start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    d = pd.DataFrame({"date": pd.date_range(start.normalize(), end.normalize(), freq="D")})
    d["date_key"] = d["date"].dt.strftime("%Y%m%d").astype(int)
    d["year"] = d["date"].dt.year
    d["quarter"] = "Q" + d["date"].dt.quarter.astype(str)
    d["month_no"] = d["date"].dt.month
    d["month"] = d["date"].dt.strftime("%b")
    d["year_month"] = d["date"].dt.strftime("%Y-%m")
    d["iso_week"] = d["date"].dt.isocalendar().week.astype(int)
    return d


def trend(orders: pd.DataFrame, as_of: pd.Timestamp) -> pd.DataFrame:
    """Open orders per month-end snapshot by risk level and current step."""
    rows = []
    for d in pd.date_range(as_of - pd.DateOffset(months=TREND_MONTHS - 1), as_of, freq="ME"):
        snap, _ = build_snapshot(orders, d)
        open_ = snap[snap["is_open"]]
        g = open_.groupby(["risk_level", "current_step"]).agg(
            open_orders=("order_id", "size"), open_value_usd=("value_usd", "sum")
        )
        rows.append(g.reset_index().assign(snapshot_date=d))
    return pd.concat(rows, ignore_index=True)


def export(as_of: str, data_path: Path, out_dir: Path, report_dir: Path) -> dict:
    as_of = pd.Timestamp(as_of)
    orders = load_orders(data_path)
    fact, steps = build_snapshot(orders, as_of)

    out_dir.mkdir(parents=True, exist_ok=True)
    date_cols = ["scheduled_date", "order_start_date", "quote_date", "po_date", "delivered_date",
                 "recorded_date", "snapshot_date"]
    fact_out = fact.copy()
    for c in date_cols:
        fact_out[c] = fact_out[c].dt.strftime("%Y-%m-%d")
    fact_out.to_csv(out_dir / "fact_order.csv", index=False)

    steps_out = steps.copy()
    for c in ["planned_date", "actual_date", "snapshot_date"]:
        steps_out[c] = steps_out[c].dt.strftime("%Y-%m-%d")
    steps_out.to_csv(out_dir / "fact_order_step.csv", index=False)

    pd.DataFrame(STEPS, columns=["step_no", "step_name", "_col"]).drop(columns="_col").to_csv(
        out_dir / "dim_step.csv", index=False
    )
    pd.DataFrame(STATUS_DIM, columns=["status", "status_sort", "status_group", "color"]).to_csv(
        out_dir / "dim_status.csv", index=False
    )
    pd.DataFrame(RISK_DIM, columns=["risk_level", "risk_sort", "color", "meaning"]).to_csv(
        out_dir / "dim_risk_level.csv", index=False
    )
    vendor = fact.groupby("vendor").size().rename("orders_in_scope").reset_index()
    vendor.to_csv(out_dir / "dim_vendor.csv", index=False)
    fact[["country"]].drop_duplicates().sort_values("country").to_csv(out_dir / "dim_country.csv", index=False)

    start = min(fact["order_start_date"].min(), fact["scheduled_date"].min())
    end = max(fact["scheduled_date"].max(), as_of) + pd.Timedelta(days=60)
    d = dim_date(start, end)
    d["date"] = d["date"].dt.strftime("%Y-%m-%d")
    d.to_csv(out_dir / "dim_date.csv", index=False)

    tr = trend(orders, as_of)
    tr["snapshot_date"] = tr["snapshot_date"].dt.strftime("%Y-%m-%d")
    tr.to_csv(out_dir / "fact_snapshot_trend.csv", index=False)

    # backtest of the risk rules
    bt = backtest(orders)
    dev = summarize(bt[bt["snapshot_date"] < HOLDOUT_START])
    hold = summarize(bt[bt["snapshot_date"] >= HOLDOUT_START])
    levels = pd.concat(
        [pd.DataFrame(dev["by_level"]).assign(period="2011-2013 (rule review)"),
         pd.DataFrame(hold["by_level"]).assign(period="2014-2015 (hold-out)")]
    )
    levels.to_csv(out_dir / "rule_backtest.csv", index=False)

    open_ = fact[fact["is_open"]]
    metrics = {
        "snapshot_date": f"{as_of:%Y-%m-%d}",
        "orders_in_scope": len(fact),
        "open_orders": len(open_),
        "open_by_risk_level": open_["risk_level"].value_counts().to_dict(),
        "open_by_current_step": open_["current_step"].value_counts().to_dict(),
        "open_value_usd": round(float(open_["value_usd"].sum()), 2),
        "on_time_rate_last_90_days": round(
            float(1 - fact.loc[fact["delivered_date"] >= as_of - pd.Timedelta(days=90), "delivered_late"].mean()), 4
        ),
        "backtest": {"rule_review_2011_2013": dev, "holdout_2014_2015": hold},
    }
    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / "metrics.json").write_text(json.dumps(metrics, indent=2, default=str))
    (report_dir / "results.md").write_text(render_markdown(metrics))
    plot_backtest(levels, report_dir / "figures" / "backtest_by_risk_level.png")
    plot_preview(fact, steps, tr, as_of, report_dir / "figures" / "dashboard_preview.png")
    return metrics


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--as-of", default=DEFAULT_AS_OF)
    parser.add_argument("--data", type=Path, default=RAW_FILE)
    parser.add_argument("--out", type=Path, default=ROOT / "data" / "powerbi")
    parser.add_argument("--reports", type=Path, default=ROOT / "reports")
    args = parser.parse_args()
    m = export(args.as_of, args.data, args.out, args.reports)
    print(f"snapshot {m['snapshot_date']}: {m['open_orders']} open orders, by risk: {m['open_by_risk_level']}")


if __name__ == "__main__":
    main()
