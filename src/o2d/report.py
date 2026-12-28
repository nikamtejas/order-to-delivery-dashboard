"""Markdown report and figures (backtest chart, dashboard preview)."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from o2d.risk import RISK_HIGH, RISK_LOW, RISK_MEDIUM, RISK_OVERDUE  # noqa: E402
from o2d.steps import STEPS  # noqa: E402

RISK_COLORS = {RISK_OVERDUE: "#C0392B", RISK_HIGH: "#E67E22", RISK_MEDIUM: "#F4D03F", RISK_LOW: "#2E86C1"}
STATUS_COLORS = {
    "Overdue": "#C0392B", "Open - due soon": "#E67E22", "Open - on track": "#2E86C1",
    "Done late": "#B7950B", "Done on time": "#239B56",
}


def render_markdown(m: dict) -> str:
    dev = m["backtest"]["rule_review_2011_2013"]
    hold = m["backtest"]["holdout_2014_2015"]
    out = [
        "# Results",
        "",
        "## Do the at-risk flags work? (backtest)",
        "",
        "For every month-end from 2011-01 to 2015-06 the rules were applied with only the information "
        "available on that day. Evaluated: open orders that are not yet overdue and are scheduled within "
        "the next 90 days. Outcome: delivered after the scheduled date. An order can appear in several "
        "snapshots.",
        "",
        "The rules were reviewed on 2011-2013; 2014-2015 was not used for any decision.",
        "",
        "| period | snapshots | distinct orders | late rate (all) |",
        "|---|---:|---:|---:|",
        f"| 2011-2013 (rule review) | {dev['snapshots']} | {dev['distinct_orders']} | {dev['base_late_rate']:.1%} |",
        f"| 2014-2015 (hold-out) | {hold['snapshots']} | {hold['distinct_orders']} | {hold['base_late_rate']:.1%} |",
        "",
        "**Late rate by risk level**",
        "",
        "| risk level | 2011-2013: orders | late rate | lift | 2014-2015: orders | late rate | lift |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for d, h in zip(dev["by_level"], hold["by_level"], strict=True):
        out.append(
            f"| {d['risk_level']} | {d['orders']} | {d['late_rate']:.1%} | {d['lift']:.2f}x | "
            f"{h['orders']} | {h['late_rate']:.1%} | {h['lift']:.2f}x |"
        )
    out += [
        "",
        "**As a worklist (hold-out 2014-2015)**",
        "",
        f"- *High* only: precision {hold['high_precision']:.1%}, catches {hold['high_recall']:.1%} of late orders",
        f"- *High + Medium*: precision {hold['high_or_medium_precision']:.1%}, catches "
        f"{hold['high_or_medium_recall']:.1%} of late orders while flagging {hold['share_flagged_high_or_medium']:.1%} of open orders",
        "",
        "**Single rules**",
        "",
        "| rule | in score | 2011-2013: late if flagged | otherwise | 2014-2015: late if flagged | otherwise |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for name, d in dev["rules"].items():
        h = hold["rules"][name]
        out.append(
            f"| {d['description']} | {'yes' if d['counts_to_score'] else 'no (info only)'} | "
            f"{d['late_rate_when_flagged']:.1%} | {d['late_rate_when_not_flagged']:.1%} | "
            f"{h['late_rate_when_flagged']:.1%} | {h['late_rate_when_not_flagged']:.1%} |"
        )
    out += [
        "",
        "The PO rule was planned as the strongest signal but points the wrong way: when the PO goes out "
        "late, the scheduled delivery date is set later as well. It stays visible as a process-step "
        "status but does not raise the risk level.",
        "",
        f"## Dashboard snapshot {m['snapshot_date']}",
        "",
        f"- Orders in scope: {m['orders_in_scope']}, open: {m['open_orders']} "
        f"(value {m['open_value_usd'] / 1e6:.1f} M USD)",
        f"- On-time delivery, last 90 days: {m['on_time_rate_last_90_days']:.1%}",
        "",
        "| risk level | open orders |",
        "|---|---:|",
    ]
    for level in [RISK_OVERDUE, RISK_HIGH, RISK_MEDIUM, RISK_LOW]:
        out.append(f"| {level} | {m['open_by_risk_level'].get(level, 0)} |")
    out += ["", "| current step | open orders |", "|---|---:|"]
    for step, n in m["open_by_current_step"].items():
        out.append(f"| {step} | {n} |")
    return "\n".join(out) + "\n"


def plot_backtest(levels: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    order = [RISK_HIGH, RISK_MEDIUM, RISK_LOW]
    periods = list(dict.fromkeys(levels["period"]))
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    width = 0.38
    for i, period in enumerate(periods):
        part = levels[levels["period"] == period].set_index("risk_level").reindex(order)
        bars = ax.bar([x + (i - 0.5) * width for x in range(len(order))], part["late_rate"], width,
                      label=period, color=["#9DB4CF", "#3B6EA8"][i])
        ax.bar_label(bars, labels=[f"{v:.0%}" for v in part["late_rate"]], fontsize=8)
    ax.set_xticks(range(len(order)), order)
    ax.set_ylabel("share delivered late")
    ax.set_title("Late rate by risk level at snapshot time")
    ax.legend(frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def plot_preview(fact: pd.DataFrame, steps: pd.DataFrame, trend: pd.DataFrame, as_of: pd.Timestamp, path: Path) -> None:
    """Static mock-up of the report's overview page, drawn from the exported tables."""
    path.parent.mkdir(parents=True, exist_ok=True)
    open_ = fact[fact["is_open"]]
    fig = plt.figure(figsize=(14, 8.5))
    grid = fig.add_gridspec(3, 3, height_ratios=[0.55, 2, 2], hspace=0.55, wspace=0.35)
    fig.suptitle(f"Order-to-Delivery overview - snapshot {as_of:%d %b %Y}", fontsize=15, x=0.02, ha="left")

    recent = fact[fact["delivered_date"] >= as_of - pd.Timedelta(days=90)]
    kpis = [
        ("Open orders", f"{len(open_)}"),
        ("At risk (High)", f"{(open_['risk_level'] == RISK_HIGH).sum()}"),
        ("Overdue", f"{(open_['risk_level'] == RISK_OVERDUE).sum()}"),
        ("On-time, last 90 days", f"{1 - recent['delivered_late'].mean():.0%}"),
    ]
    kpi_ax = fig.add_subplot(grid[0, :])
    kpi_ax.axis("off")
    for i, (label, value) in enumerate(kpis):
        x = 0.02 + i * 0.25
        kpi_ax.text(x, 0.55, value, fontsize=22, weight="bold", transform=kpi_ax.transAxes)
        kpi_ax.text(x, 0.05, label, fontsize=10, color="#555", transform=kpi_ax.transAxes)

    # open orders by current step and risk level
    ax = fig.add_subplot(grid[1, 0])
    pivot = open_.pivot_table(index="current_step", columns="risk_level", values="order_id", aggfunc="count", fill_value=0)
    pivot = pivot.reindex(columns=[c for c in RISK_COLORS if c in pivot.columns])
    pivot.plot.barh(stacked=True, ax=ax, color=[RISK_COLORS[c] for c in pivot.columns], width=0.6)
    ax.legend(fontsize=7, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=4)
    ax.set_title("Open orders by current step", loc="left", fontsize=11)
    ax.set_ylabel("")
    ax.spines[["top", "right"]].set_visible(False)

    # step status matrix for open orders
    ax = fig.add_subplot(grid[1, 1])
    st = steps[steps["order_id"].isin(open_["order_id"]) & steps["status"].isin(STATUS_COLORS)]
    m = st.pivot_table(index="step_name", columns="status", values="order_id", aggfunc="count", fill_value=0)
    m = m.reindex(index=[s for _, s, _ in STEPS if s in m.index], columns=[c for c in STATUS_COLORS if c in m.columns])
    m.plot.barh(stacked=True, ax=ax, color=[STATUS_COLORS[c] for c in m.columns], width=0.6)
    ax.invert_yaxis()
    ax.set_title("Status per process step (open orders)", loc="left", fontsize=11)
    ax.set_ylabel("")
    ax.legend(fontsize=7, frameon=False, loc="upper center", bbox_to_anchor=(0.45, -0.1), ncol=3)
    ax.spines[["top", "right"]].set_visible(False)

    # trend
    ax = fig.add_subplot(grid[1, 2])
    t = trend.groupby(["snapshot_date", "risk_level"])["open_orders"].sum().unstack(fill_value=0)
    for level, color in RISK_COLORS.items():
        if level in t:
            ax.plot(pd.to_datetime(t.index), t[level], color=color, label=level, marker="o", markersize=3)
    ax.set_title("Open orders per month-end", loc="left", fontsize=11)
    ax.legend(fontsize=7, frameon=False)
    ax.tick_params(axis="x", labelrotation=45, labelsize=8)
    ax.spines[["top", "right"]].set_visible(False)

    # worklist
    ax = fig.add_subplot(grid[2, :])
    ax.axis("off")
    order = {RISK_OVERDUE: 0, RISK_HIGH: 1, RISK_MEDIUM: 2, RISK_LOW: 3}
    work = (
        open_.assign(_o=open_["risk_level"].map(order))
        .sort_values(["_o", "days_to_scheduled"])
        .head(10)
    )
    cols = ["order_id", "vendor", "country", "shipment_mode", "current_step", "days_to_scheduled", "risk_level", "risk_reasons"]
    cells = work[cols].astype(str).map(lambda v: v if len(v) <= 48 else v[:45] + "...").to_numpy()
    table = ax.table(cellText=cells, colLabels=[c.replace("_", " ") for c in cols], loc="upper left",
                     cellLoc="left", colWidths=[0.06, 0.16, 0.08, 0.07, 0.11, 0.08, 0.07, 0.37])
    table.auto_set_font_size(False)
    table.set_fontsize(7.5)
    table.scale(1, 1.35)
    for (r, c), cell in table.get_celld().items():
        cell.set_edgecolor("#ddd")
        if r == 0:
            cell.set_facecolor("#f2f2f2")
            cell.set_text_props(weight="bold")
        elif c == cols.index("risk_level"):
            cell.set_facecolor(RISK_COLORS.get(work.iloc[r - 1]["risk_level"], "white"))
    ax.set_title("At-risk worklist (top 10)", loc="left", fontsize=11)

    fig.text(0.99, 0.005, "Preview drawn with matplotlib from data/powerbi; the Power BI report uses the same tables.",
             ha="right", fontsize=8, color="#777")
    fig.savefig(path, dpi=110, bbox_inches="tight")
    plt.close(fig)
