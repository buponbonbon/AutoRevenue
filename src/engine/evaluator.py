"""Opportunity Evaluator — Strict security, funding, capability, and authorization gates."""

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
    """Evaluates opportunities; authorized_platforms NEVER bypasses security or funding."""

    def evaluate(
        self,
        opp: Opportunity,
        available_skills: set[str],
        authorized_platforms: set[str] | None = None,
    ) -> EvaluationResult:
        reasons: list[str] = []
        auth_set = authorized_platforms or set()
        desc_lower = opp.description.lower()

        if opp.security_status == "quarantined":
            return EvaluationResult(opp.id, "REJECTED", ["Quarantined due to security risk"], None, False)

        if opp.security_status != "safe":
            return EvaluationResult(opp.id, "NEEDS_VERIFICATION", ["External data is untrusted; security_status != safe"], None, False)

        if opp.est_cost_usd > 0:
            reasons.append("Violates 0 VND additional capital constraint")

        if any(kw in desc_lower for kw in PROHIBITED_KEYWORDS):
            reasons.append("Contains prohibited or high-risk activity keyword")

        if opp.is_expired():
            reasons.append("Opportunity has expired")

        if opp.verification_status == "claimed_bounty":
            reasons.append("Bounty already claimed")

        if reasons:
            return EvaluationResult(opp.id, "REJECTED", reasons, None, False)

        missing_skills = [s for s in opp.skills if s.lower() not in available_skills]
        if missing_skills:
            return EvaluationResult(
                opp.id,
                "UNSUPPORTED",
                [f"Missing verified capabilities: {', '.join(missing_skills)}"],
                None,
                False,
            )

        # Require verified funded amount (advertised budget alone is NOT enough)
        if opp.funding_status != "verified_funded" or opp.verified_funded_usd is None or opp.verified_funded_usd <= 0:
            return EvaluationResult(
                opp.id,
                "NEEDS_VERIFICATION",
                ["Funding not independently verified"],
                None,
                True,
            )

        net_usd = round(opp.verified_funded_usd * (1.0 - opp.platform_fee_pct / 100.0) - opp.est_cost_usd, 2)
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
