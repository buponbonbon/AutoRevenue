"""AutoRevenue Static Site Factory — Customize templates from config.json."""

from __future__ import annotations

import json
import sys
from pathlib import Path


def customize_html(html: str, config: dict[str, str]) -> str:
    """Apply brand_name, accent_color, contact_email, and checkout_url to template HTML."""
    out = html.replace("Saigon Roast &amp; Crumb", config.get("brand_name", "My Brand"))
    out = out.replace("Saigon Roast & Crumb", config.get("brand_name", "My Brand"))
    out = out.replace("#92400e", config.get("accent_color", "#92400e"))
    out = out.replace("hello@example.com", config.get("contact_email", "hello@example.com"))
    if config.get("checkout_url"):
        out = out.replace('const CHECKOUT_URL = "";', f'const CHECKOUT_URL = "{config["checkout_url"]}";')
    return out


def main() -> int:
    if len(sys.argv) < 3:
        print("Usage: python build_site.py <template_html> <config_json> [output_html]")
        return 1
    tpl = Path(sys.argv[1]).read_text(encoding="utf-8")
    cfg = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    out_path = Path(sys.argv[3]) if len(sys.argv) > 3 else Path("dist_site/index.html")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(customize_html(tpl, cfg), encoding="utf-8")
    print(f"Generated: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
