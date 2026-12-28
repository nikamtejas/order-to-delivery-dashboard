from __future__ import annotations

import csv
import random
from datetime import date, timedelta

import pandas as pd
import pytest

HEADER = [
    "ID", "Project Code", "PQ #", "PO / SO #", "ASN/DN #", "Country", "Managed By",
    "Fulfill Via", "Vendor INCO Term", "Shipment Mode", "PQ First Sent to Client Date",
    "PO Sent to Vendor Date", "Scheduled Delivery Date", "Delivered to Client Date",
    "Delivery Recorded Date", "Product Group", "Sub Classification", "Vendor",
    "Item Description", "Molecule/Test Type", "Brand", "Dosage", "Dosage Form",
    "Unit of Measure (Per Pack)", "Line Item Quantity", "Line Item Value", "Pack Price",
    "Unit Price", "Manufacturing Site", "First Line Designation", "Weight (Kilograms)",
    "Freight Cost (USD)", "Line Item Insurance (USD)",
]
LATE_PROB = {"Slow Pharma": 0.5, "Reliable Ltd": 0.03, "SCMS from RDC": 0.15}


def long_fmt(d: date) -> str:
    return f"{d.day}-{d.strftime('%b-%y')}"


def short_fmt(d: date) -> str:
    return f"{d.month}/{d.day}/{d.strftime('%y')}"


def make_rows(n: int = 1500, seed: int = 3) -> list[list[str]]:
    rng = random.Random(seed)
    rows = []
    for i in range(1, n + 1):
        vendor = rng.choice(list(LATE_PROB))
        rdc = vendor == "SCMS from RDC"
        sched = date(2010, 1, 1) + timedelta(days=rng.randint(0, 6 * 365))
        po = sched - timedelta(days=rng.randint(30, 150))
        quote = po - timedelta(days=rng.randint(10, 60))
        late = rng.random() < LATE_PROB[vendor]
        delivered = sched + timedelta(days=rng.randint(1, 40) if late else -rng.randint(0, 5))
        rows.append([
            str(i), "100-XX-T01", f"FPQ-{i}", f"SCMS-{i}", f"ASN-{i}", rng.choice(["Nigeria", "Zambia"]),
            "PMO - US", "From RDC" if rdc else "Direct Drop", "EXW", rng.choice(["Air", "Truck"]),
            short_fmt(quote) if rng.random() > 0.2 else "Pre-PQ Process",
            "N/A - From RDC" if rdc else short_fmt(po),
            long_fmt(sched), long_fmt(delivered), long_fmt(delivered + timedelta(days=rng.randint(0, 3))),
            "ARV", "Adult", vendor, "Item, 60 Tabs", "Molecule", "Generic", "", "Tablet", "60",
            str(rng.randint(10, 5000)), f"{rng.uniform(100, 90000):.2f}", "3.50", "0.06", "Site A", "Yes",
            "100", "250.00", "",
        ])
    return rows


@pytest.fixture(scope="session")
def raw_csv(tmp_path_factory):
    path = tmp_path_factory.mktemp("data") / "scms.csv"
    with path.open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(HEADER)
        w.writerows(make_rows())
    return path


@pytest.fixture(scope="session")
def orders(raw_csv):
    from o2d.data import load_orders

    return load_orders(raw_csv)


def one_order(**kw) -> pd.DataFrame:
    base = {
        "order_id": 1, "po_number": "SCMS-1", "project_code": "x", "vendor": "V", "country": "C",
        "shipment_mode": "Air", "fulfill_via": "Direct Drop", "product_group": "ARV",
        "sub_classification": "Adult", "item_description": "Item", "quantity": 10, "value_usd": 100.0,
        "quote_date": pd.Timestamp("2015-01-01"), "po_date": pd.Timestamp("2015-02-01"),
        "scheduled_date": pd.Timestamp("2015-06-01"), "delivered_date": pd.Timestamp("2015-06-01"),
        "recorded_date": pd.Timestamp("2015-06-02"), "weight_kg": 1.0, "freight_usd": 1.0,
    }
    base.update(kw)
    return pd.DataFrame([base])
