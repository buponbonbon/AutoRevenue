"""Opportunity Hunter — Compliant discovery, deduplication, and expiration tracking."""

from __future__ import annotations

import json
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class Opportunity:
    id: str
    platform: str
    source_url: str
    collected_at: str
    description: str
    budget_usd: float | None
    skills: list[str]
    deliverable: str
    deadline: str | None
    est_cost_usd: float
    platform_fee_pct: float
    human_interventions_required: int
    eligibility_requirements: str
    verification_status: str  # "verified_public" | "unverified" | "not_connected"
    risk_level: str  # "low" | "medium" | "high"
    source_evidence: str
    expires_at: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def is_expired(self, now: datetime | None = None) -> bool:
        if not self.expires_at:
            return False
        current = now or datetime.now(timezone.utc)
        exp = datetime.fromisoformat(self.expires_at.replace("Z", "+00:00"))
        return current >= exp


class OpportunityHunter:
    """Collects and deduplicates legitimate commercial opportunities."""

    ADAPTER_STATUS = {
        "github_public": "connected (public read-only REST API, 0 VND)",
        "upwork_mcp": "not_connected (requires OAuth 2.1 + human proposal confirmation)",
        "fiverr": "not_connected (requires verified seller account)",
        "freelancer_api": "not_connected (requires OAuth token)",
        "gumroad_payhip": "not_connected (requires owner payout/KYC onboarding)",
    }

    def __init__(self) -> None:
        self._seen_keys: set[str] = set()
        self.opportunities: list[Opportunity] = []

    def add_opportunity(self, opp: Opportunity) -> bool:
        """Add opportunity if not duplicate and not expired. Returns True if added."""
        key = f"{opp.platform}:{opp.source_url}"
        if key in self._seen_keys or opp.is_expired():
            return False
        self._seen_keys.add(key)
        self.opportunities.append(opp)
        return True

    def fetch_github_bounty_issues(self, limit: int = 5) -> list[Opportunity]:
        """Fetch public GitHub issues labeled 'bounty' (read-only, no auth required)."""
        url = f"https://api.github.com/search/issues?q=label:bounty+state:open&per_page={limit}"
        req = urllib.request.Request(
            url,
            headers={"Accept": "application/vnd.github+json", "User-Agent": "AutoRevenue-Hunter/0.1"},
        )
        added: list[Opportunity] = []
        now_iso = datetime.now(timezone.utc).isoformat()
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        for item in data.get("items", []):
            opp = Opportunity(
                id=f"gh-{item['id']}",
                platform="github_public",
                source_url=item["html_url"],
                collected_at=now_iso,
                description=item.get("title", ""),
                budget_usd=None,
                skills=["python", "software"],
                deliverable="Pull request / code fix",
                deadline=None,
                est_cost_usd=0.0,
                platform_fee_pct=0.0,
                human_interventions_required=1,
                eligibility_requirements="GitHub account + maintainer acceptance",
                verification_status="verified_public",
                risk_level="medium",
                source_evidence=f"GitHub Search API item #{item['number']}",
            )
            if self.add_opportunity(opp):
                added.append(opp)
        return added
