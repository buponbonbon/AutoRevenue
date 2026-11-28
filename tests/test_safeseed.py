"""Unit and integration tests for SafeSeed."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from safeseed.cli import main as cli_main
from safeseed.core import (
    anonymize_email,
    anonymize_ipv4,
    scrub_csv_text,
    scrub_json_text,
    scrub_text,
)


class TestSafeSeedCore(unittest.TestCase):
    def test_deterministic_email(self) -> None:
        e1 = anonymize_email("Alice@Example.com", salt="s1")
        e2 = anonymize_email("alice@example.com", salt="s1")
        e3 = anonymize_email("bob@example.com", salt="s1")
        self.assertEqual(e1, e2)
        self.assertNotEqual(e1, e3)
        self.assertTrue(e1.endswith("@example.test"))

    def test_deterministic_ipv4(self) -> None:
        ip1 = anonymize_ipv4("10.0.0.42", salt="s1")
        ip2 = anonymize_ipv4("10.0.0.42", salt="s1")
        self.assertEqual(ip1, ip2)
        self.assertTrue(ip1.startswith("192.0.2."))

    def test_scrub_text_secrets_and_pii(self) -> None:
        raw = "Contact alice@corp.com at 10.20.30.40 with key sk-1234567890abcdef1234"
        out = scrub_text(raw, salt="test")
        self.assertNotIn("alice@corp.com", out)
        self.assertNotIn("10.20.30.40", out)
        self.assertNotIn("sk-1234567890abcdef1234", out)
        self.assertIn("[REDACTED_SECRET]", out)
        self.assertIn("@example.test", out)

    def test_scrub_csv_preserves_header(self) -> None:
        csv_in = "id,email,ip\n1,alice@corp.com,10.0.0.1\n2,bob@corp.com,10.0.0.2\n"
        csv_out = scrub_csv_text(csv_in, salt="s1")
        lines = csv_out.strip().splitlines()
        self.assertEqual(lines[0], "id,email,ip")
        self.assertEqual(len(lines), 3)
        self.assertNotIn("alice@corp.com", csv_out)

    def test_scrub_json(self) -> None:
        raw = json.dumps({"user": {"email": "alice@corp.com", "ip": "8.8.8.8"}})
        out = json.loads(scrub_json_text(raw, salt="s1"))
        self.assertNotEqual(out["user"]["email"], "alice@corp.com")
        self.assertTrue(out["user"]["email"].endswith("@example.test"))
        self.assertTrue(out["user"]["ip"].startswith("192.0.2."))

    def test_cli_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            in_path = Path(tmp) / "sample.csv"
            out_path = Path(tmp) / "out.csv"
            in_path.write_text("name,email\nAlice,alice@corp.com\n", encoding="utf-8")
            code = cli_main([str(in_path), "-o", str(out_path), "--salt", "ci"])
            self.assertEqual(code, 0)
            result = out_path.read_text(encoding="utf-8")
            self.assertIn("name,email", result)
            self.assertNotIn("alice@corp.com", result)


    def test_luhn_non_card_not_masked(self) -> None:
        # 16-digit order ID failing Luhn checksum should not be masked as a credit card
        raw = "order_id=1234567890123456"
        out = scrub_text(raw, salt="s1")
        self.assertIn("1234567890123456", out)

    def test_ephemeral_salt_consistent_within_csv(self) -> None:
        csv_in = "id,email\n1,alice@corp.com\n2,alice@corp.com\n"
        csv_out = scrub_csv_text(csv_in, salt=None)
        lines = csv_out.strip().splitlines()
        self.assertEqual(lines[1].split(",")[1], lines[2].split(",")[1])

    def test_unicode_preserved(self) -> None:
        raw = "Khách hàng Nguyễn Văn A, email=anh@vietnam.vn"
        out = scrub_text(raw, salt="s1")
        self.assertIn("Nguyễn Văn A", out)
        self.assertNotIn("anh@vietnam.vn", out)


if __name__ == "__main__":
    unittest.main()
