"""Turn 06 E2E Tests: Legacy JSON migration, untrusted block, and commercial ZIP verification."""

from __future__ import annotations

import sys
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from engine.evaluator import OpportunityEvaluator
from engine.hunter import OpportunityHunter


class TestTurn06(unittest.TestCase):
    def test_e2e_opportunities_json_quarantine_and_untrusted(self) -> None:
        repo_root = Path(__file__).resolve().parents[1]
        hunter = OpportunityHunter(repo_root / "data" / "opportunities.json")
        self.assertGreaterEqual(len(hunter.opportunities), 1)
        ev = OpportunityEvaluator()
        skills = {"software", "python", "image_processing", "svg_design", "static_web"}
        for opp in hunter.opportunities:
            res = ev.evaluate(opp, skills, authorized_platforms={"github_public", "remoteok_public"})
            self.assertNotEqual(res.status, "READY", f"Untrusted/quarantined {opp.id} must not be READY")

    def test_commercial_zip_bundle_complete(self) -> None:
        zip_path = Path(__file__).resolve().parents[1] / "dist" / "autorevenue-web-templates-v1.zip"
        self.assertTrue(zip_path.exists())
        with zipfile.ZipFile(zip_path, "r") as zf:
            names = set(zf.namelist())
        self.assertIn("README_SETUP.md", names)
        self.assertIn("LICENSE.txt", names)
        self.assertIn("templates/01-coffee-roastery/index.html", names)
        self.assertIn("templates/02-minimal-portfolio/index.html", names)
        self.assertIn("templates/03-digital-product-launch/index.html", names)


if __name__ == "__main__":
    unittest.main()
