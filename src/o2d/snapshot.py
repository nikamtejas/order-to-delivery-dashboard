"""Build the dashboard tables for one snapshot date."""
from __future__ import annotations

import pandas as pd

from o2d.risk import RISK_NONE, assess
from o2d.steps import StepTargets, build_steps, current_step, in_scope, order_start


def build_snapshot(orders: pd.DataFrame, as_of: str | pd.Timestamp) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (order table, step table) for all orders started on or before `as_of`."""
    as_of = pd.Timestamp(as_of)
    targets = StepTargets.learn(orders, as_of)
    scope = orders[in_scope(orders, as_of, targets)].reset_index(drop=True)

    steps = build_steps(scope, as_of, targets)
    current = current_step(steps).set_index("order_id").reindex(scope["order_id"]).reset_index()
    po_status = steps[steps["step_no"] == 2].set_index("order_id")["status"].reindex(scope["order_id"])
    po_status.index = scope.index

    risk = assess(scope, po_status, as_of)
    start, start_estimated = order_start(scope, targets)
    delivered = scope["delivered_date"] <= as_of

    out = scope[
        ["order_id", "po_number", "project_code", "vendor", "country", "shipment_mode", "fulfill_via",
         "product_group", "sub_classification", "item_description", "quantity", "value_usd",
         "scheduled_date"]
    ].copy()
    out["order_start_date"] = start
    out["start_date_estimated"] = start_estimated
    for col in ["quote_date", "po_date", "delivered_date", "recorded_date"]:
        out[col] = scope[col].where(scope[col] <= as_of)
    out["is_open"] = ~delivered
    out["days_to_scheduled"] = (scope["scheduled_date"] - as_of).dt.days.where(~delivered).astype("Int64")
    out["delay_days"] = (out["delivered_date"] - scope["scheduled_date"]).dt.days.astype("Int64")
    out["delivered_late"] = (out["delay_days"] > 0).where(delivered)
    out = pd.concat([out, current.drop(columns="order_id"), risk], axis=1)
    out["snapshot_date"] = as_of
    out.loc[delivered, "risk_level"] = RISK_NONE
    steps["snapshot_date"] = as_of
    return out, steps
