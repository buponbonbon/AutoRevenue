"""Turn 05 Security Regression Tests: IES-BoilerRoom quarantine & funding gate."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from engine.evaluator import OpportunityEvaluator
from engine.hunter import Opportunity


class TestTurn05Security(unittest.TestCase):
    def test_ies_boilerroom_four_bounties_quarantined_and_rejected(self) -> None:
        ev = OpportunityEvaluator()
        urls = [
            "https://github.com/IES-BoilerRoom/wasm-component-canonical-abi/issues/1",
            "https://github.com/IES-BoilerRoom/wasm-component-canonical-abi/issues/2",
            "https://github.com/IES-BoilerRoom/wgsl-transcendental-math-core/issues/1",
            "https://github.com/IES-BoilerRoom/wgsl-transcendental-math-core/issues/2",
        ]
        for idx, url in enumerate(urls, 1):
            opp = Opportunity(
                id=f"ies-{idx}",
                platform="github_public",
                source_url=url,
                collected_at="2026-11-28T00:00:00Z",
                description=f"Advertised $150 USDC bounty {url}",
                budget_usd=150.0,
                skills=["software"],
                deliverable="PR",
                deadline=None,
                est_cost_usd=0.0,
                platform_fee_pct=0.0,
                human_interventions_required=1,
                eligibility_requirements="GitHub",
                verification_status="unverified_bounty",
                risk_level="high",
                source_evidence="Turn 05 audit",
                verified_funded_usd=None,
                funding_status="unverified",
                security_status="quarantined",
            )
            # Even if github_public is authorized, MUST be REJECTED
            res = ev.evaluate(opp, {"software"}, authorized_platforms={"github_public"})
            self.assertEqual(res.status, "REJECTED")

    def test_advertised_budget_cannot_bypass_funding_verification(self) -> None:
        ev = OpportunityEvaluator()
        opp = Opportunity(
            id="adv-only",
            platform="fiverr",
            source_url="https://example.com/adv",
            collected_at="2026-11-28T00:00:00Z",
            description="Resize 20 images",
            budget_usd=50.0,
            skills=["image_processing"],
            deliverable="20 JPEGs",
            deadline=None,
            est_cost_usd=0.0,
            platform_fee_pct=20.0,
            human_interventions_required=1,
            eligibility_requirements="Seller",
            verification_status="unverified_bounty",
            risk_level="medium",
            source_evidence="test",
            verified_funded_usd=None,
            funding_status="unverified",
            security_status="safe",
        )
        res = ev.evaluate(opp, {"image_processing"}, authorized_platforms={"fiverr"})
        self.assertEqual(res.status, "NEEDS_VERIFICATION")


if __name__ == "__main__":
    unittest.main()
