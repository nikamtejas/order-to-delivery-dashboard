import pandas as pd

from o2d.data import parse_dates
from o2d.risk import RISK_HIGH, RISK_LOW, RISK_NONE, RISK_OVERDUE
from o2d.snapshot import build_snapshot


def test_both_date_formats():
    out = parse_dates(pd.Series(["2-Jun-06", "6/2/06", "Date Not Captured"]))
    assert out.iloc[0] == out.iloc[1] == pd.Timestamp("2006-06-02")
    assert pd.isna(out.iloc[2])


def test_snapshot_shape_and_scope(orders):
    as_of = pd.Timestamp("2014-06-30")
    fact, steps = build_snapshot(orders, as_of)
    assert fact["order_id"].is_unique
    assert len(steps) == 4 * len(fact)
    assert (fact["order_start_date"] <= as_of).all()
    assert (fact.loc[~fact["is_open"], "risk_level"] == RISK_NONE).all()
    open_ = fact[fact["is_open"]]
    assert (open_.loc[open_["scheduled_date"] < as_of, "risk_level"] == RISK_OVERDUE).all()
    # nothing after the snapshot date is visible
    for col in ["quote_date", "po_date", "delivered_date", "recorded_date"]:
        assert (fact[col].dropna() <= as_of).all()


def test_no_look_ahead(orders):
    """Changing what happens after the snapshot date must not change the assessment."""
    as_of = pd.Timestamp("2014-06-30")
    before, _ = build_snapshot(orders, as_of)
    changed = orders.copy()
    future = changed["delivered_date"] > as_of
    changed.loc[future, "delivered_date"] = changed.loc[future, "scheduled_date"] + pd.Timedelta(days=200)
    changed.loc[future, "recorded_date"] = changed.loc[future, "delivered_date"]
    after, _ = build_snapshot(changed, as_of)
    cols = ["order_id", "risk_level", "risk_score", "risk_reasons", "current_step", "current_step_status"]
    pd.testing.assert_frame_equal(before[cols], after[cols])


def test_slow_vendor_is_flagged_more_often(orders):
    fact, _ = build_snapshot(orders, "2014-06-30")
    open_ = fact[fact["is_open"] & (fact["risk_level"] != RISK_OVERDUE)]
    slow = open_[open_["vendor"] == "Slow Pharma"]
    reliable = open_[open_["vendor"] == "Reliable Ltd"]
    assert slow["rule_lane_history"].mean() > 0.9
    assert (reliable["risk_level"] != RISK_HIGH).all()
    assert (reliable["risk_level"].isin([RISK_LOW, "Medium"])).all()
