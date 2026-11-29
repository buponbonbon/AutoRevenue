"""Turn 11 Regression Tests: Legitimate web scraping is not rejected by keyword."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from engine.evaluator import OpportunityEvaluator
from engine.hunter import Opportunity


class TestTurn11Universal(unittest.TestCase):
    def test_legitimate_scraping_not_rejected_by_keyword(self) -> None:
        ev = OpportunityEvaluator()
        opp = Opportunity(
            id="scrape-ok",
            platform="upwork",
            source_url="https://example.com/job/scrape",
            collected_at="2026-11-29T00:00:00Z",
            description="Web scraping of public product catalog for client-owned Shopify store",
            budget_usd=100.0,
            skills=["python"],
            deliverable="CSV + Python script",
            deadline=None,
            est_cost_usd=0.0,
            platform_fee_pct=10.0,
            human_interventions_required=1,
            eligibility_requirements="Upwork account",
            verification_status="verified_public",
            risk_level="low",
            source_evidence="test",
            verified_funded_usd=100.0,
            funding_status="verified_funded",
            security_status="safe",
        )
        res = ev.evaluate(opp, {"python"}, authorized_platforms={"upwork"})
        self.assertEqual(res.status, "READY")


if __name__ == "__main__":
    unittest.main()
