"""Opportunity Evaluator — Strict 5-state classification and constraint screening."""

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
    status: str  # "READY" | "NEEDS_VERIFICATION" | "NEEDS_AUTHORIZATION" | "UNSUPPORTED" | "REJECTED"
    reasons: list[str]
    expected_net_usd: float | None
    reusable_capability: bool


class OpportunityEvaluator:
    """Evaluates opportunities against AutoRevenue constraints and capabilities."""

    def evaluate(
        self,
        opp: Opportunity,
        available_skills: set[str],
        authorized_platforms: set[str] | None = None,
    ) -> EvaluationResult:
        reasons: list[str] = []
        auth_set = authorized_platforms or set()
        desc_lower = opp.description.lower()

        if opp.est_cost_usd > 0:
            reasons.append("Violates 0 VND additional capital constraint")

        if any(kw in desc_lower for kw in PROHIBITED_KEYWORDS):
            reasons.append("Contains prohibited or high-risk activity keyword")

        if opp.risk_level == "high" and opp.verification_status == "unverified_bounty":
            reasons.append("Unverified bounty with high risk of unpaid work")

        if opp.is_expired():
            reasons.append("Opportunity has expired")

        if opp.verification_status == "claimed_bounty":
            reasons.append("Bounty already claimed")

        if reasons:
            return EvaluationResult(opp.id, "REJECTED", reasons, None, False)

        # Check ALL required skills
        missing_skills = [s for s in opp.skills if s.lower() not in available_skills]
        if missing_skills:
            return EvaluationResult(
                opp.id,
                "UNSUPPORTED",
                [f"Missing verified capabilities: {', '.join(missing_skills)}"],
                None,
                False,
            )

        # Never mark unknown budget as READY
        if opp.budget_usd is None or opp.budget_usd <= 0:
            return EvaluationResult(
                opp.id,
                "NEEDS_VERIFICATION",
                ["Budget/reward not verified"],
                None,
                True,
            )

        net_usd = round(opp.budget_usd * (1.0 - opp.platform_fee_pct / 100.0) - opp.est_cost_usd, 2)
        if net_usd <= 0:
            return EvaluationResult(opp.id, "REJECTED", ["Non-positive expected net revenue"], net_usd, True)

        if opp.platform not in auth_set:
            return EvaluationResult(
                opp.id,
                "NEEDS_AUTHORIZATION",
                [f"Platform '{opp.platform}' requires owner authorization/onboarding"],
                net_usd,
                True,
            )

        return EvaluationResult(opp.id, "READY", [], net_usd, True)
