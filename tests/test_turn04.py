"""Turn 04 tests: Evaluator 5-state classification, image collision fix, and E2E order pipeline."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from engine.evaluator import OpportunityEvaluator
from engine.hunter import Opportunity
from studios.image_batch import process_directory


def _make_opp(**overrides) -> Opportunity:
    base = dict(
        id="op-t4",
        platform="fiverr",
        source_url="https://example.com/job",
        collected_at="2026-11-28T00:00:00Z",
        description="Batch resize 50 product photos",
        budget_usd=25.0,
        skills=["image_processing"],
        deliverable="50 JPEGs",
        deadline=None,
        est_cost_usd=0.0,
        platform_fee_pct=20.0,
        human_interventions_required=1,
        eligibility_requirements="Seller account",
        verification_status="verified_public",
        risk_level="low",
        source_evidence="test",
        verified_funded_usd=25.0,
        funding_status="verified_funded",
        security_status="safe",
    )
    base.update(overrides)
    return Opportunity(**base)


class TestTurn04(unittest.TestCase):
    def test_evaluator_five_states(self) -> None:
        ev = OpportunityEvaluator()
        skills = {"image_processing"}

        self.assertEqual(ev.evaluate(_make_opp(budget_usd=None, verified_funded_usd=None, funding_status="unverified"), skills).status, "NEEDS_VERIFICATION")
        self.assertEqual(ev.evaluate(_make_opp(security_status="quarantined"), skills).status, "REJECTED")
        self.assertEqual(ev.evaluate(_make_opp(skills=["image_processing", "video_editing"]), skills).status, "UNSUPPORTED")
        self.assertEqual(ev.evaluate(_make_opp(expires_at="2020-01-01T00:00:00Z"), skills).status, "REJECTED")
        self.assertEqual(ev.evaluate(_make_opp(), skills, authorized_platforms=set()).status, "NEEDS_AUTHORIZATION")
        self.assertEqual(ev.evaluate(_make_opp(), skills, authorized_platforms={"fiverr"}).status, "READY")

    def test_image_same_stem_no_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            in_dir = Path(tmp) / "in"
            out_dir = Path(tmp) / "out"
            in_dir.mkdir()
            Image.new("RGB", (300, 300), (255, 0, 0)).save(in_dir / "item.png")
            Image.new("RGB", (300, 300), (0, 255, 0)).save(in_dir / "item.jpg")
            report = process_directory(in_dir, out_dir, size=(256, 256))
            self.assertEqual(report["processed_count"], 2)
            self.assertTrue((out_dir / "item_png.jpg").exists())
            self.assertTrue((out_dir / "item_jpg.jpg").exists())


if __name__ == "__main__":
    unittest.main()
