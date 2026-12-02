"""Tests for Opportunity Engine (Hunter, Evaluator, Router) and Studios."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from engine.evaluator import OpportunityEvaluator
from engine.hunter import Opportunity, OpportunityHunter
from engine.router import route_capability
from studios.image_batch import process_directory
from studios.svg_pack import generate_svg_pack


class TestOpportunityEngine(unittest.TestCase):
    def test_hunter_dedup_and_expiration(self) -> None:
        hunter = OpportunityHunter()
        opp = Opportunity(
            id="op-1",
            platform="test",
            source_url="https://example.com/1",
            collected_at="2026-11-28T00:00:00Z",
            description="Batch resize 50 product images",
            budget_usd=25.0,
            skills=["image_processing"],
            deliverable="50 JPEG images",
            deadline=None,
            est_cost_usd=0.0,
            platform_fee_pct=20.0,
            human_interventions_required=1,
            eligibility_requirements="None",
            verification_status="verified_public",
            risk_level="low",
            source_evidence="test",
        )
        self.assertTrue(hunter.add_opportunity(opp))
        self.assertFalse(hunter.add_opportunity(opp))  # duplicate

        expired = Opportunity(**{**opp.__dict__, "id": "op-2", "source_url": "https://example.com/2", "expires_at": "2020-01-01T00:00:00Z"})
        self.assertFalse(hunter.add_opportunity(expired))

    def test_evaluator_accept_and_reject(self) -> None:
        ev = OpportunityEvaluator()
        opp_ok = Opportunity(
            id="op-ok", platform="fiverr", source_url="https://example.com/ok",
            collected_at="2026-11-28T00:00:00Z", description="Resize 50 product photos",
            budget_usd=30.0, skills=["image_processing"], deliverable="50 JPEGs",
            deadline=None, est_cost_usd=0.0, platform_fee_pct=20.0,
            human_interventions_required=1, eligibility_requirements="Seller account",
            verification_status="verified_public", risk_level="low", source_evidence="test",
            verified_funded_usd=30.0, funding_status="verified_funded", security_status="safe",
        )
        res = ev.evaluate(opp_ok, {"image_processing"}, authorized_platforms={"fiverr"})
        self.assertEqual(res.status, "READY")
        self.assertEqual(res.expected_net_usd, 24.0)

        opp_bad = Opportunity(**{**opp_ok.__dict__, "id": "op-bad", "description": "Bypass captcha for site", "est_cost_usd": 5.0})
        res_bad = ev.evaluate(opp_bad, {"image_processing"})
        self.assertEqual(res_bad.status, "REJECTED")
        self.assertGreaterEqual(len(res_bad.reasons), 2)

    def test_router(self) -> None:
        self.assertEqual(route_capability("image_processing")["status"], "available")
        self.assertEqual(route_capability("video_editing")["status"], "not_installed")


class TestStudios(unittest.TestCase):
    def test_image_batch_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            in_dir = Path(tmp) / "in"
            out_dir = Path(tmp) / "out"
            in_dir.mkdir()
            Image.new("RGB", (400, 300), (200, 50, 50)).save(in_dir / "prod1.png")
            Image.new("RGB", (300, 400), (50, 200, 50)).save(in_dir / "prod2.jpg")
            report = process_directory(in_dir, out_dir, size=(512, 512))
            self.assertEqual(report["processed_count"], 2)
            self.assertEqual(report["failed_count"], 0)
            self.assertTrue((out_dir / "prod1_png.jpg").exists())

    def test_svg_pack_generation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            files = generate_svg_pack(Path(tmp))
            self.assertEqual(len(files), 6)
            self.assertIn("<svg", files[0].read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
