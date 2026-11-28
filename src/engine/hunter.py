"""Opportunity Hunter — Compliant live discovery, persistence, deduplication, and classification."""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BUDGET_RE = re.compile(r"\$\s?(\d+(?:,\d{3})*(?:\.\d{1,2})?)")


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
    verification_status: str  # "verified_bounty" | "unverified_bounty" | "regular_issue" | "claimed_bounty" | "verified_public"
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


def extract_budget_usd(text: str) -> float | None:
    """Extract first explicit USD amount like $50 or $1,200 from text."""
    match = BUDGET_RE.search(text or "")
    if not match:
        return None
    try:
        return float(match.group(1).replace(",", ""))
    except ValueError:
        return None


def _http_get_json(url: str, headers: dict[str, str], max_retries: int = 2, timeout: int = 10) -> Any:
    """Perform HTTP GET with bounded retry and rate-limit handling."""
    last_err: Exception | None = None
    for attempt in range(max_retries + 1):
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            last_err = exc
            if exc.code in (403, 429) and attempt < max_retries:
                time.sleep(1.0 * (attempt + 1))
                continue
            raise
        except (urllib.error.URLError, TimeoutError) as exc:
            last_err = exc
            if attempt < max_retries:
                time.sleep(0.5)
                continue
            raise
    if last_err:
        raise last_err


class OpportunityHunter:
    """Collects, persists, and deduplicates legitimate commercial opportunities."""

    ADAPTER_STATUS = {
        "github_public": "connected (public read-only REST API, 0 VND)",
        "remoteok_public": "connected (public read-only JSON feed, 0 VND)",
        "upwork_mcp": "not_connected (requires OAuth 2.1 + human proposal confirmation)",
        "fiverr": "not_connected (requires verified seller account)",
        "freelancer_api": "not_connected (requires OAuth token)",
        "gumroad_payhip": "not_connected (requires owner payout/KYC onboarding)",
    }

    def __init__(self, storage_path: Path | None = None) -> None:
        self.storage_path = storage_path
        self._seen_keys: set[str] = set()
        self.opportunities: list[Opportunity] = []
        if self.storage_path and self.storage_path.exists():
            self.load()

    def load(self) -> None:
        if not self.storage_path or not self.storage_path.exists():
            return
        raw = json.loads(self.storage_path.read_text(encoding="utf-8"))
        for item in raw:
            opp = Opportunity(**item)
            key = f"{opp.platform}:{opp.source_url}"
            if key not in self._seen_keys:
                self._seen_keys.add(key)
                self.opportunities.append(opp)

    def save(self) -> None:
        if not self.storage_path:
            return
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        self.storage_path.write_text(
            json.dumps([asdict(o) for o in self.opportunities], indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def add_opportunity(self, opp: Opportunity) -> bool:
        key = f"{opp.platform}:{opp.source_url}"
        if key in self._seen_keys or opp.is_expired():
            return False
        self._seen_keys.add(key)
        self.opportunities.append(opp)
        return True

    def fetch_github_bounty_issues(self, limit: int = 15) -> list[Opportunity]:
        """Fetch public GitHub issues labeled 'bounty' and classify reward verification."""
        url = f"https://api.github.com/search/issues?q=label:bounty+state:open&per_page={limit}"
        headers = {"Accept": "application/vnd.github+json", "User-Agent": "AutoRevenue-Hunter/0.2"}
        data = _http_get_json(url, headers=headers)
        added: list[Opportunity] = []
        now_iso = datetime.now(timezone.utc).isoformat()
        for item in data.get("items", []):
            title = item.get("title", "")
            body = (item.get("body") or "")[:500]
            full_text = f"{title}\n{body}".strip()
            budget = extract_budget_usd(full_text)
            is_claimed = bool(item.get("assignee"))
            if is_claimed:
                v_status = "claimed_bounty"
            elif budget is not None and budget > 0:
                v_status = "verified_bounty"
            else:
                v_status = "unverified_bounty"

            opp = Opportunity(
                id=f"gh-{item['id']}",
                platform="github_public",
                source_url=item["html_url"],
                collected_at=now_iso,
                description=full_text,
                budget_usd=budget,
                skills=["software"],
                deliverable="Pull request / code fix",
                deadline=None,
                est_cost_usd=0.0,
                platform_fee_pct=0.0,
                human_interventions_required=1,
                eligibility_requirements="GitHub account + maintainer acceptance",
                verification_status=v_status,
                risk_level="medium" if budget else "high",
                source_evidence=f"GitHub Search API item #{item['number']}",
            )
            if self.add_opportunity(opp):
                added.append(opp)
        self.save()
        return added

    def fetch_remoteok_jobs(self, limit: int = 15) -> list[Opportunity]:
        """Fetch public remote job/contract listings from RemoteOK public JSON feed."""
        url = "https://remoteok.com/api"
        headers = {"User-Agent": "AutoRevenue-Hunter/0.2"}
        data = _http_get_json(url, headers=headers)
        added: list[Opportunity] = []
        now_iso = datetime.now(timezone.utc).isoformat()
        count = 0
        for item in data:
            if not isinstance(item, dict) or "position" not in item:
                continue
            if count >= limit:
                break
            count += 1
            tags = [str(t).lower() for t in item.get("tags", [])]
            opp = Opportunity(
                id=f"rok-{item.get('id', count)}",
                platform="remoteok_public",
                source_url=item.get("url", ""),
                collected_at=now_iso,
                description=f"{item.get('position', '')} — {item.get('company', '')}",
                budget_usd=None,
                skills=tags or ["general"],
                deliverable="Remote contract / employment",
                deadline=None,
                est_cost_usd=0.0,
                platform_fee_pct=0.0,
                human_interventions_required=2,
                eligibility_requirements="Direct application / interview",
                verification_status="verified_public",
                risk_level="medium",
                source_evidence="RemoteOK public API",
            )
            if opp.source_url and self.add_opportunity(opp):
                added.append(opp)
        self.save()
        return added
