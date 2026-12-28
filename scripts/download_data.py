"""Download the SCMS Delivery History dataset (public, originally published by USAID).

data.usaid.gov is offline, so this pulls the Kaggle mirror of the same file.
"""
from __future__ import annotations

import io
import urllib.request
import zipfile
from pathlib import Path

URL = (
    "https://www.kaggle.com/api/v1/datasets/download/"
    "divyeshardeshana/supply-chain-shipment-pricing-data"
)
OUT_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(URL, timeout=120) as resp:
        payload = resp.read()
    with zipfile.ZipFile(io.BytesIO(payload)) as zf:
        for name in zf.namelist():
            if name.endswith(".csv"):
                target = OUT_DIR / Path(name).name
                target.write_bytes(zf.read(name))
                print(f"saved {target}")


if __name__ == "__main__":
    main()
