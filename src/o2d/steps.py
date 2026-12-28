"""Process steps of an order and their status on a given reporting date (snapshot).

Only events on or before the snapshot date are visible; later dates are treated as
not yet known. Targets are learned from orders delivered before the snapshot.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

DUE_SOON_DAYS = 14
RECORDING_SLA_DAYS = 7
PO_LEAD_QUANTILE = 0.25

# status values used in the Power BI report
DONE_ON_TIME = "Done on time"
DONE_LATE = "Done late"
OPEN_ON_TRACK = "Open - on track"
OPEN_DUE_SOON = "Open - due soon"
OVERDUE = "Overdue"
NOT_APPLICABLE = "Not applicable"
NOT_STARTED = "Not started"
NOT_RECORDED = "Not recorded"

STEPS = [
    (1, "Quote sent", "quote_date"),
    (2, "PO placed with vendor", "po_date"),
    (3, "Delivered to client", "delivered_date"),
    (4, "Delivery recorded", "recorded_date"),
]


@dataclass(frozen=True)
class StepTargets:
    """Days from PO to scheduled delivery per shipment mode, learned from history.

    The PO deadline uses the 25th percentile of that lead time: a PO counts as late only
    if it leaves less lead time than three out of four past orders had.
    """

    po_lead_days: dict[str, float]
    default_po_lead_days: float
    quote_lead_days: float

    @classmethod
    def learn(cls, orders: pd.DataFrame, as_of: pd.Timestamp) -> StepTargets:
        hist = orders[orders["delivered_date"] <= as_of]
        po_lead = (hist["scheduled_date"] - hist["po_date"]).dt.days
        by_mode = po_lead.groupby(hist["shipment_mode"]).quantile(PO_LEAD_QUANTILE).dropna()
        quote_lead = (hist["scheduled_date"] - hist["quote_date"]).dt.days
        return cls(
            po_lead_days=by_mode.round().to_dict(),
            default_po_lead_days=float(po_lead.quantile(PO_LEAD_QUANTILE)) if po_lead.notna().any() else 50.0,
            quote_lead_days=float(np.nanmedian(quote_lead)) if quote_lead.notna().any() else 160.0,
        )


def visible(orders: pd.DataFrame, as_of: pd.Timestamp) -> pd.DataFrame:
    """Hide every event that happened after the snapshot date."""
    df = orders.copy()
    for _, _, col in STEPS:
        df[col] = df[col].where(df[col] <= as_of)
    return df


def order_start(orders: pd.DataFrame, targets: StepTargets) -> tuple[pd.Series, pd.Series]:
    """Start = quote date, else PO date, else estimated from the scheduled date."""
    estimated = orders["scheduled_date"] - pd.to_timedelta(targets.quote_lead_days, unit="D")
    start = orders["quote_date"].fillna(orders["po_date"])
    return start.fillna(estimated), start.isna()


def in_scope(orders: pd.DataFrame, as_of: pd.Timestamp, targets: StepTargets) -> pd.Series:
    """Orders that exist on the snapshot date: started on or before it."""
    start, _ = order_start(orders, targets)
    return start <= as_of


def planned_dates(orders: pd.DataFrame, targets: StepTargets) -> pd.DataFrame:
    po_lead = orders["shipment_mode"].map(targets.po_lead_days).fillna(targets.default_po_lead_days)
    direct = orders["fulfill_via"].eq("Direct Drop")
    planned = pd.DataFrame(index=orders.index)
    planned["quote_date"] = pd.NaT
    planned["po_date"] = (orders["scheduled_date"] - pd.to_timedelta(po_lead, unit="D")).where(direct)
    planned["delivered_date"] = orders["scheduled_date"]
    planned["recorded_date"] = orders["delivered_date"].fillna(orders["scheduled_date"]) + pd.Timedelta(
        days=RECORDING_SLA_DAYS
    )
    return planned


def step_status(actual: pd.Series, planned: pd.Series, applicable: pd.Series, as_of: pd.Timestamp) -> pd.Series:
    status = pd.Series(OPEN_ON_TRACK, index=actual.index, dtype=object)
    no_plan = planned.isna()
    done = actual.notna()
    status[done & (no_plan | (actual <= planned))] = DONE_ON_TIME
    status[done & ~no_plan & (actual > planned)] = DONE_LATE
    open_ = ~done & ~no_plan
    status[open_ & (planned < as_of)] = OVERDUE
    status[open_ & (planned >= as_of) & (planned <= as_of + pd.Timedelta(days=DUE_SOON_DAYS))] = OPEN_DUE_SOON
    status[~done & no_plan] = NOT_STARTED
    status[~applicable] = NOT_APPLICABLE
    return status


def build_steps(orders: pd.DataFrame, as_of: pd.Timestamp, targets: StepTargets) -> pd.DataFrame:
    """One row per order and process step, as seen on the snapshot date."""
    seen = visible(orders, as_of)
    planned = planned_dates(seen, targets)
    rows = []
    for step_no, name, col in STEPS:
        applicable = pd.Series(True, index=seen.index)
        if col == "po_date":
            applicable = seen["fulfill_via"].eq("Direct Drop")
        status = step_status(seen[col], planned[col], applicable, as_of)
        if col == "quote_date":
            # the quote has no target; a missing date is a data gap, not a pending step
            status = status.replace(NOT_STARTED, NOT_RECORDED)
        if col in ("quote_date", "po_date"):
            # once delivered, a missing earlier date is a gap in the source ("Date Not Captured")
            gap = seen["delivered_date"].notna() & seen[col].isna() & applicable
            status = status.where(~gap, NOT_RECORDED)
        rows.append(
            pd.DataFrame(
                {
                    "order_id": seen["order_id"],
                    "step_no": step_no,
                    "step_name": name,
                    "planned_date": planned[col].where(applicable),
                    "actual_date": seen[col].where(applicable),
                    "status": status,
                    "variance_days": (seen[col] - planned[col]).dt.days.where(applicable).astype("Int64"),
                }
            )
        )
    return pd.concat(rows, ignore_index=True).sort_values(["order_id", "step_no"], ignore_index=True)


def current_step(steps: pd.DataFrame) -> pd.DataFrame:
    """First step that is not done yet (skipping n/a steps); 'Completed' if all are done."""
    done = steps["status"].isin([DONE_ON_TIME, DONE_LATE, NOT_APPLICABLE, NOT_RECORDED])
    # quote is informational: an order without quote date can still move on
    pending = steps[~done & (steps["step_no"] > 1)]
    first = pending.sort_values("step_no").groupby("order_id").first()
    out = pd.DataFrame({"order_id": steps["order_id"].unique()}).set_index("order_id")
    out["current_step_no"] = first["step_no"]
    out["current_step"] = first["step_name"]
    out["current_step_status"] = first["status"]
    out["current_step_no"] = out["current_step_no"].fillna(5).astype(int)
    out["current_step"] = out["current_step"].fillna("Completed")
    out["current_step_status"] = out["current_step_status"].fillna(DONE_ON_TIME)
    return out.reset_index()
