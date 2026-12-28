import json

import pandas as pd

from o2d.build import export
from o2d.evaluate import backtest, summarize


def test_backtest_ranks_risk_levels(orders):
    s = summarize(backtest(orders, "2012-01-31", "2015-06-30"))
    rates = {r["risk_level"]: r["late_rate"] for r in s["by_level"]}
    assert rates["High"] > rates["Low"]
    assert 0 < s["high_or_medium_recall"] <= 1


def test_export_writes_power_bi_tables(raw_csv, tmp_path):
    m = export("2015-06-30", raw_csv, tmp_path / "powerbi", tmp_path / "reports")
    expected = {
        "fact_order", "fact_order_step", "fact_snapshot_trend", "dim_date", "dim_vendor",
        "dim_country", "dim_step", "dim_status", "dim_risk_level", "rule_backtest",
    }
    assert {p.stem for p in (tmp_path / "powerbi").glob("*.csv")} == expected

    fact = pd.read_csv(tmp_path / "powerbi" / "fact_order.csv")
    steps = pd.read_csv(tmp_path / "powerbi" / "fact_order_step.csv")
    assert set(steps["order_id"]) == set(fact["order_id"])
    # every status and risk level used in the facts exists in its dimension
    assert set(steps["status"]) <= set(pd.read_csv(tmp_path / "powerbi" / "dim_status.csv")["status"])
    assert set(fact["risk_level"]) <= set(pd.read_csv(tmp_path / "powerbi" / "dim_risk_level.csv")["risk_level"])
    dates = set(pd.read_csv(tmp_path / "powerbi" / "dim_date.csv")["date"])
    assert set(fact["scheduled_date"]) <= dates

    assert m["open_orders"] == int(fact["is_open"].sum())
    assert json.loads((tmp_path / "reports" / "metrics.json").read_text())["snapshot_date"] == "2015-06-30"
    assert (tmp_path / "reports" / "figures" / "dashboard_preview.png").exists()
