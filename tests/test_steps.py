import pandas as pd
from conftest import one_order

from o2d.steps import (
    DONE_LATE,
    DONE_ON_TIME,
    NOT_APPLICABLE,
    NOT_RECORDED,
    OPEN_DUE_SOON,
    OPEN_ON_TRACK,
    OVERDUE,
    StepTargets,
    build_steps,
    current_step,
    visible,
)

TARGETS = StepTargets(po_lead_days={"Air": 60.0}, default_po_lead_days=60.0, quote_lead_days=150.0)


def statuses(order, as_of):
    s = build_steps(order, pd.Timestamp(as_of), TARGETS)
    return dict(zip(s["step_name"], s["status"], strict=True))


def test_future_events_are_hidden():
    seen = visible(one_order(), pd.Timestamp("2015-03-01"))
    assert seen.loc[0, "po_date"] == pd.Timestamp("2015-02-01")
    assert pd.isna(seen.loc[0, "delivered_date"])


def test_completed_order_on_time():
    st = statuses(one_order(), "2015-07-01")
    assert st["PO placed with vendor"] == DONE_ON_TIME  # planned 2015-04-02
    assert st["Delivered to client"] == DONE_ON_TIME
    assert st["Delivery recorded"] == DONE_ON_TIME


def test_open_order_status_on_snapshot():
    order = one_order(delivered_date=pd.Timestamp("2015-06-20"), recorded_date=pd.Timestamp("2015-06-21"))
    assert statuses(order, "2015-05-25")["Delivered to client"] == OPEN_DUE_SOON
    assert statuses(order, "2015-04-01")["Delivered to client"] == OPEN_ON_TRACK
    assert statuses(order, "2015-06-10")["Delivered to client"] == OVERDUE
    assert statuses(order, "2015-07-01")["Delivered to client"] == DONE_LATE


def test_late_po_and_rdc_po():
    late_po = one_order(po_date=pd.Timestamp("2015-05-01"))
    assert statuses(late_po, "2015-07-01")["PO placed with vendor"] == DONE_LATE
    rdc = one_order(fulfill_via="From RDC", po_date=pd.NaT)
    assert statuses(rdc, "2015-07-01")["PO placed with vendor"] == NOT_APPLICABLE


def test_missing_dates_on_delivered_order_are_data_gaps():
    order = one_order(po_date=pd.NaT, quote_date=pd.NaT)
    st = statuses(order, "2015-07-01")
    assert st["PO placed with vendor"] == NOT_RECORDED
    assert st["Quote sent"] == NOT_RECORDED
    cur = current_step(build_steps(order, pd.Timestamp("2015-07-01"), TARGETS))
    assert cur.loc[0, "current_step"] == "Completed"


def test_current_step_of_open_order():
    order = one_order(po_date=pd.Timestamp("2015-02-01"))
    cur = current_step(build_steps(order, pd.Timestamp("2015-03-01"), TARGETS))
    assert cur.loc[0, "current_step"] == "Delivered to client"
    no_po = current_step(build_steps(order, pd.Timestamp("2015-01-15"), TARGETS))
    assert no_po.loc[0, "current_step"] == "PO placed with vendor"
