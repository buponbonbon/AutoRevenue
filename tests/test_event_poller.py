"""Tests for Zero-Token SQLite Event-Driven Poller."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from event_poller import process_events


class TestEventPoller(unittest.TestCase):
    def test_dedup_and_no_events(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "state.db"
            cands = [{"platform": "contra", "id": "job-1", "title": "Python Scraper"}]
            r1 = process_events(db, cands)
            self.assertEqual(r1["status"], "NEW_EVENTS")
            self.assertEqual(r1["new_count"], 1)

            r2 = process_events(db, cands)
            self.assertEqual(r2["status"], "NO_EVENTS")
            self.assertEqual(r2["new_count"], 0)


if __name__ == "__main__":
    unittest.main()
