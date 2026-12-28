"""Rules that mark open orders as at risk of late delivery.

Rules use only what is known on the snapshot date. Thresholds are fixed up front
(about twice the long-run late rate of ~11 %).

Rule review (2011-2013 backtest snapshots only, see reports/results.md): a third rule,
"PO not placed by the typical lead time", turned out to point the wrong way (flagged
orders were almost never late, others ~18 %), because the scheduled date is set after
the PO. It is kept as an information flag on the PO step but does not count towards
the risk score.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from o2d.steps import OVERDUE

HISTORY_DAYS = 365
MIN_HISTORY = 10
HIGH_LATE_RATE = 0.25

RISK_OVERDUE = "Overdue"
RISK_HIGH = "High"
RISK_MEDIUM = "Medium"
RISK_LOW = "Low"
RISK_NONE = "Delivered"

# name -> (reason text, weight); High = score 2, Medium = score 1
RULES = {
    "lane_history": ("Vendor + shipment mode late in >= 25 % of deliveries (last 12 months)", 1),
    "country_history": ("Destination late in >= 25 % of deliveries (last 12 months)", 1),
}
INFO_FLAGS = {
    "po_late": "PO not placed by the typical lead time for this shipment mode",
}


def late_rates(orders: pd.DataFrame, as_of: pd.Timestamp, keys: list[str]) -> pd.DataFrame:
    """Late rate per key over deliveries completed in the 12 months before the snapshot."""
    window = orders[
        (orders["delivered_date"] <= as_of)
        & (orders["delivered_date"] > as_of - pd.Timedelta(days=HISTORY_DAYS))
    ]
    late = window["delivered_date"] > window["scheduled_date"]
    stats = late.groupby([window[k] for k in keys]).agg(["mean", "size"])
    return stats.rename(columns={"mean": "late_rate", "size": "deliveries"})


def lookup_rate(orders: pd.DataFrame, rates: pd.DataFrame, keys: list[str]) -> pd.Series:
    reliable = rates[rates["deliveries"] >= MIN_HISTORY]["late_rate"]
    idx = pd.MultiIndex.from_frame(orders[keys]) if len(keys) > 1 else pd.Index(orders[keys[0]])
    return pd.Series(reliable.reindex(idx).to_numpy(), index=orders.index)


def assess(orders: pd.DataFrame, po_status: pd.Series, as_of: pd.Timestamp) -> pd.DataFrame:
    """Risk level, score and reasons per order.

    orders: full order table (true dates, history is filtered by as_of internally)
    po_status: status of the PO step per order (index aligned with orders)
    """
    delivered = orders["delivered_date"] <= as_of
    overdue = ~delivered & (orders["scheduled_date"] < as_of)

    lane_rate = lookup_rate(orders, late_rates(orders, as_of, ["vendor", "shipment_mode"]), ["vendor", "shipment_mode"])
    vendor_rate = lookup_rate(orders, late_rates(orders, as_of, ["vendor"]), ["vendor"])
    lane_rate = lane_rate.fillna(vendor_rate)
    country_rate = lookup_rate(orders, late_rates(orders, as_of, ["country"]), ["country"])

    hits = pd.DataFrame(
        {
            "lane_history": (lane_rate >= HIGH_LATE_RATE).to_numpy(),
            "country_history": (country_rate >= HIGH_LATE_RATE).to_numpy(),
        },
        index=orders.index,
    )
    hits = hits.where(~delivered, False)
    po_late = po_status.eq(OVERDUE) & ~delivered
    score = sum(hits[name].astype(int) * weight for name, (_, weight) in RULES.items())

    level = np.select(
        [delivered, overdue, score >= 2, score == 1],
        [RISK_NONE, RISK_OVERDUE, RISK_HIGH, RISK_MEDIUM],
        default=RISK_LOW,
    )
    reasons = hits.apply(lambda r: "; ".join(RULES[n][0] for n in RULES if r[n]), axis=1)
    reasons = reasons.where(~overdue, "Scheduled delivery date has passed")
    return pd.DataFrame(
        {
            "risk_level": level,
            "risk_score": score.where(~delivered, 0).astype(int),
            "risk_reasons": reasons.where(~delivered, ""),
            "lane_late_rate_12m": lane_rate.round(3),
            "country_late_rate_12m": country_rate.round(3),
            **{f"rule_{k}": v for k, v in hits.items()},
            "flag_po_late": po_late.to_numpy(),
        },
        index=orders.index,
    )
