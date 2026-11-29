"""Portfolio Demo 1: Reproducible Product Data Extractor (HTML/JSON -> UTF-8 BOM CSV)."""

from __future__ import annotations

import csv
import json
from pathlib import Path


def extract_products_to_csv(records: list[dict[str, object]], output_csv: Path) -> Path:
    """Write normalized product records to a UTF-8 BOM CSV file."""
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = ["id", "title", "price_usd", "category"]
    with output_csv.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for rec in records:
            writer.writerow({k: rec.get(k, "") for k in fieldnames})
    return output_csv


if __name__ == "__main__":
    sample = [
        {"id": "SKU-001", "title": "Arabica Coffee 250g", "price_usd": 12.50, "category": "Beverage"},
        {"id": "SKU-002", "title": "Ceramic Pour-Over Dripper", "price_usd": 24.00, "category": "Equipment"},
    ]
    out = extract_products_to_csv(sample, Path(__file__).parent / "sample_output.csv")
    print(f"Generated {out} ({out.stat().st_size} bytes)")
