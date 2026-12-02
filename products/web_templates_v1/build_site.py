"""AutoRevenue Static Site Factory — Structured, context-escaped site generator."""

from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?$")


def validate_hex_color(color: str) -> str:
    """Validate CSS hex color to prevent CSS injection."""
    c = (color or "").strip()
    if not HEX_COLOR_RE.match(c):
        raise ValueError(f"Invalid hex color: {color!r}")
    return c


def validate_checkout_url(url: str) -> str:
    """Validate optional checkout URL (must be empty or https://)."""
    u = (url or "").strip()
    if not u:
        return ""
    parsed = urlparse(u)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError(f"Checkout URL must use https://: {url!r}")
    return u


def render_template(template_html: str, config: dict[str, str]) -> str:
    """Render structured {{TOKEN}} placeholders with context-aware escaping."""
    brand = html.escape(str(config.get("brand_name", "AutoRevenue Demo")), quote=True)
    tagline = html.escape(str(config.get("tagline", "Fast, lightweight static website.")), quote=True)
    email = html.escape(str(config.get("contact_email", "hello@example.com")), quote=True)
    accent = validate_hex_color(str(config.get("accent_color", "#92400e")))
    checkout_url = validate_checkout_url(str(config.get("checkout_url", "")))
    checkout_js = json.dumps(checkout_url)

    replacements = {
        "{{BRAND_NAME}}": brand,
        "{{TAGLINE}}": tagline,
        "{{CONTACT_EMAIL}}": email,
        "{{ACCENT_COLOR}}": accent,
        "{{CHECKOUT_URL_JS}}": checkout_js,
    }
    out = template_html
    for token, val in replacements.items():
        out = out.replace(token, val)
    return out


def main() -> int:
    if len(sys.argv) < 3:
        print("Usage: python build_site.py <template_html> <config_json> [output_html]")
        return 1
    tpl = Path(sys.argv[1]).read_text(encoding="utf-8")
    cfg = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    out_path = Path(sys.argv[3]) if len(sys.argv) > 3 else Path("dist_site/index.html")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(render_template(tpl, cfg), encoding="utf-8")
    print(f"Generated: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
