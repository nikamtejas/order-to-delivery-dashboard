"""Backtest of the at-risk rules over month-end snapshots.

For every snapshot the rules see only what was known on that day. The outcome
(delivered after the scheduled date or not) comes from the full history.
Evaluated population: orders that are open, not yet overdue, and scheduled within
the next 90 days, i.e. the orders a planner can still act on.
"""
from __future__ import annotations

import pandas as pd

from o2d.risk import INFO_FLAGS, RISK_HIGH, RISK_LOW, RISK_MEDIUM, RULES
from o2d.snapshot import build_snapshot

HORIZON_DAYS = 90
# rules were reviewed on snapshots before this date; later snapshots are the hold-out
HOLDOUT_START = "2014-01-01"
LEVELS = [RISK_HIGH, RISK_MEDIUM, RISK_LOW]


def snapshot_dates(start: str, end: str) -> list[pd.Timestamp]:
    return list(pd.date_range(start, end, freq="ME"))


def evaluated_orders(orders: pd.DataFrame, as_of: pd.Timestamp) -> pd.DataFrame:
    snap, _ = build_snapshot(orders, as_of)
    mask = snap["is_open"] & snap["days_to_scheduled"].between(0, HORIZON_DAYS)
    snap = snap[mask]
    truth = orders.set_index("order_id").loc[snap["order_id"]]
    return snap.assign(
        actually_late=(truth["delivered_date"] > truth["scheduled_date"]).to_numpy(),
        delay_days_actual=(truth["delivered_date"] - truth["scheduled_date"]).dt.days.to_numpy(),
    )


def backtest(orders: pd.DataFrame, start: str = "2011-01-31", end: str = "2015-06-30") -> pd.DataFrame:
    frames = [evaluated_orders(orders, d) for d in snapshot_dates(start, end)]
    return pd.concat(frames, ignore_index=True)


def summarize(bt: pd.DataFrame) -> dict:
    base = float(bt["actually_late"].mean())
    by_level = (
        bt.groupby("risk_level")["actually_late"].agg(["size", "sum", "mean"]).reindex(LEVELS)
        .rename(columns={"size": "orders", "sum": "late", "mean": "late_rate"})
    )
    by_level["lift"] = by_level["late_rate"] / base

    flagged = bt["risk_level"].isin([RISK_HIGH, RISK_MEDIUM])
    high = bt["risk_level"].eq(RISK_HIGH)
    late = bt["actually_late"]

    rules = {}
    checks = {name: (text, f"rule_{name}") for name, (text, _) in RULES.items()}
    checks.update({name: (text, f"flag_{name}") for name, text in INFO_FLAGS.items()})
    for name, (text, col) in checks.items():
        hit = bt[col].astype(bool)
        rules[name] = {
            "description": text,
            "counts_to_score": name in RULES,
            "orders_flagged": int(hit.sum()),
            "late_rate_when_flagged": round(float(late[hit].mean()), 4) if hit.any() else None,
            "late_rate_when_not_flagged": round(float(late[~hit].mean()), 4),
        }

    per_year = (
        bt.assign(year=bt["snapshot_date"].dt.year)
        .groupby(["year", "risk_level"])["actually_late"].mean().unstack().reindex(columns=LEVELS)
    )
    per_year["base_rate"] = bt.assign(year=bt["snapshot_date"].dt.year).groupby("year")["actually_late"].mean()

    return {
        "snapshots": int(bt["snapshot_date"].nunique()),
        "order_snapshots": len(bt),
        "distinct_orders": int(bt["order_id"].nunique()),
        "base_late_rate": round(base, 4),
        "by_level": by_level.round(4).reset_index().to_dict(orient="records"),
        "high_precision": round(float(late[high].mean()), 4),
        "high_recall": round(float((late & high).sum() / late.sum()), 4),
        "high_or_medium_precision": round(float(late[flagged].mean()), 4),
        "high_or_medium_recall": round(float((late & flagged).sum() / late.sum()), 4),
        "share_flagged_high_or_medium": round(float(flagged.mean()), 4),
        "rules": rules,
        "late_rate_per_year": per_year.round(4).reset_index().to_dict(orient="records"),
    }
