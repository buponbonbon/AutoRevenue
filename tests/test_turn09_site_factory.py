"""Turn 09 Tests: Site Factory escaping, validation, and ZIP-based rendering."""

from __future__ import annotations

import sys
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "products" / "web_templates_v1"))

from build_site import render_template, validate_checkout_url, validate_hex_color


class TestTurn09SiteFactory(unittest.TestCase):
    def test_html_escaping_prevents_xss(self) -> None:
        tpl = "<h1>{{BRAND_NAME}}</h1><p>{{TAGLINE}}</p>"
        out = render_template(tpl, {"brand_name": "<script>alert(1)</script>", "tagline": 'a"b'})
        self.assertNotIn("<script>", out)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", out)

    def test_invalid_hex_color_rejected(self) -> None:
        with self.assertRaises(ValueError):
            validate_hex_color("red; background: url(evil)")

    def test_invalid_checkout_url_rejected(self) -> None:
        with self.assertRaises(ValueError):
            validate_checkout_url("javascript:alert(1)")
        self.assertEqual(validate_checkout_url("https://payhip.com/b/demo"), "https://payhip.com/b/demo")

    def test_render_from_packaged_zip(self) -> None:
        zip_path = ROOT / "dist" / "autorevenue-web-templates-v1.zip"
        self.assertTrue(zip_path.exists())
        with zipfile.ZipFile(zip_path, "r") as zf:
            tpl = zf.read("templates/03-digital-product-launch/index.html").decode("utf-8")
        out = render_template(tpl, {"brand_name": "MyTool", "checkout_url": "https://payhip.com/b/mytool"})
        self.assertIn("MyTool", out)
        self.assertIn('"https://payhip.com/b/mytool"', out)


if __name__ == "__main__":
    unittest.main()
