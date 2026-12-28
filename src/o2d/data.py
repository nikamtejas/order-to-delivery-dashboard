"""Load and clean the SCMS delivery history file."""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

RAW_FILE = Path(__file__).resolve().parents[2] / "data" / "raw" / "SCMS_Delivery_History_Dataset.csv"

DATE_COLUMNS = {
    "pq_first_sent_to_client_date": "quote_date",
    "po_sent_to_vendor_date": "po_date",
    "scheduled_delivery_date": "scheduled_date",
    "delivered_to_client_date": "delivered_date",
    "delivery_recorded_date": "recorded_date",
}
NUMERIC_COLUMNS = {
    "line_item_quantity": "quantity",
    "line_item_value": "value_usd",
    "weight_kilograms": "weight_kg",
    "freight_cost_usd": "freight_usd",
}
TEXT_COLUMNS = {
    "id": "order_id",
    "project_code": "project_code",
    "po_so": "po_number",
    "asn_dn": "asn_number",
    "country": "country",
    "fulfill_via": "fulfill_via",
    "shipment_mode": "shipment_mode",
    "product_group": "product_group",
    "sub_classification": "sub_classification",
    "vendor": "vendor",
    "item_description": "item_description",
}
# delivery dates look like 2-Jun-06, PQ/PO dates like 6/2/06
DATE_FORMATS = ["%d-%b-%y", "%m/%d/%y"]


def to_snake_case(name: str) -> str:
    return re.sub(r"[^0-9a-zA-Z]+", "_", name.strip()).strip("_").lower()


def parse_dates(s: pd.Series) -> pd.Series:
    out = pd.Series(pd.NaT, index=s.index, dtype="datetime64[ns]")
    for fmt in DATE_FORMATS:
        missing = out.isna()
        out[missing] = pd.to_datetime(s[missing], format=fmt, errors="coerce")
    return out


def load_orders(path: str | Path = RAW_FILE) -> pd.DataFrame:
    raw = pd.read_csv(path, encoding="utf-8-sig", dtype=str)
    raw.columns = [to_snake_case(c) for c in raw.columns]
    raw = raw.apply(lambda s: s.str.strip().replace("", pd.NA))

    df = pd.DataFrame(index=raw.index)
    for src, dst in TEXT_COLUMNS.items():
        df[dst] = raw[src]
    for src, dst in DATE_COLUMNS.items():
        df[dst] = parse_dates(raw[src])
    for src, dst in NUMERIC_COLUMNS.items():
        df[dst] = pd.to_numeric(raw[src].str.replace(",", "", regex=False), errors="coerce")

    df["order_id"] = pd.to_numeric(df["order_id"], errors="coerce").astype("Int64")
    df["shipment_mode"] = df["shipment_mode"].fillna("Unknown")
    df["country"] = df["country"].fillna("Unknown")
    df["vendor"] = df["vendor"].fillna("Unknown")
    df = df.dropna(subset=["order_id", "scheduled_date"]).drop_duplicates("order_id", keep="last")
    return df.sort_values("order_id").reset_index(drop=True)
