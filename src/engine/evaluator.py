"""Opportunity Evaluator — Zero-capital, capability, and risk screening."""

from __future__ import annotations

from dataclasses import dataclass
from engine.hunter import Opportunity

PROHIBITED_KEYWORDS = (
    "captcha",
    "fake review",
    "scraping",
    "bypass",
    "homework",
    "academic",
    "crypto signal",
    "gambling",
)


@dataclass
class EvaluationResult:
    opportunity_id: str
    accepted: bool
    reasons: list[str]
    expected_net_usd: float | None
    reusable_capability: bool


class OpportunityEvaluator:
    """Evaluates opportunities against AutoRevenue constraints and capabilities."""

    def evaluate(self, opp: Opportunity, available_skills: set[str]) -> EvaluationResult:
        reasons: list[str] = []
        desc_lower = opp.description.lower()

        if opp.est_cost_usd > 0:
            reasons.append("Violates 0 VND additional capital constraint")

        if any(kw in desc_lower for kw in PROHIBITED_KEYWORDS):
            reasons.append("Contains prohibited or high-risk activity keyword")

        if not opp.deliverable.strip():
            reasons.append("Missing clear deliverable")

        if not any(s.lower() in available_skills for s in opp.skills):
            reasons.append("No matching verified local capability")

        net_usd: float | None = None
        if opp.budget_usd is not None:
            net_usd = round(opp.budget_usd * (1.0 - opp.platform_fee_pct / 100.0) - opp.est_cost_usd, 2)
            if net_usd <= 0:
                reasons.append("Non-positive expected net revenue")

        return EvaluationResult(
            opportunity_id=opp.id,
            accepted=len(reasons) == 0,
            reasons=reasons,
            expected_net_usd=net_usd,
            reusable_capability=any(s.lower() in available_skills for s in opp.skills),
        )
