"""Portfolio 3: Real HTML Product/Table Parser with Deduplication, Validation & CSV/JSON Export."""

from __future__ import annotations

import csv
import json
from html.parser import HTMLParser
from pathlib import Path


class ProductHTMLParser(HTMLParser):
    """Parse <article class='product' data-id='...'> blocks from HTML pages."""

    def __init__(self) -> None:
        super().__init__()
        self.products: list[dict[str, str]] = []
        self._current: dict[str, str] | None = None
        self._capture_tag: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        if tag == "article" and "product" in (attr_map.get("class") or ""):
            self._current = {"id": attr_map.get("data-id") or "", "title": "", "price": ""}
        elif self._current is not None and tag in ("h2", "span"):
            self._capture_tag = tag

    def handle_data(self, data: str) -> None:
        if self._current is not None and self._capture_tag:
            text = data.strip()
            if self._capture_tag == "h2":
                self._current["title"] += text
            elif self._capture_tag == "span":
                self._current["price"] += text

    def handle_endtag(self, tag: str) -> None:
        if tag == self._capture_tag:
            self._capture_tag = None
        if tag == "article" and self._current is not None:
            if self._current["id"] and self._current["title"]:
                self.products.append(self._current)
            self._current = None


def parse_and_dedup_pages(html_pages: list[str]) -> list[dict[str, str]]:
    """Parse multiple paginated HTML strings and deduplicate by product id."""
    seen: set[str] = set()
    results: list[dict[str, str]] = []
    for page in html_pages:
        parser = ProductHTMLParser()
        parser.feed(page)
        for item in parser.products:
            if item["id"] not in seen:
                seen.add(item["id"])
                results.append(item)
    return results


def export_csv_and_json(records: list[dict[str, str]], out_dir: Path) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = out_dir / "sample_output.csv"
    json_path = out_dir / "sample_output.json"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["id", "title", "price"])
        writer.writeheader()
        writer.writerows(records)
    json_path.write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")
    return csv_path, json_path


if __name__ == "__main__":
    pages = [
        '<article class="product" data-id="P1"><h2>Arabica Beans</h2><span>$12.50</span></article>',
        '<article class="product" data-id="P1"><h2>Arabica Beans</h2><span>$12.50</span></article>'
        '<article class="product" data-id="P2"><h2>Pour-Over Dripper</h2><span>$24.00</span></article>',
    ]
    rows = parse_and_dedup_pages(pages)
    c, j = export_csv_and_json(rows, Path(__file__).parent)
    print(f"Parsed {len(rows)} unique products -> {c.name}, {j.name}")
