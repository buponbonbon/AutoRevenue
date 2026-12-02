# Risk Register — AutoRevenue

| ID | Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| RSK-001 | Zero-traffic / low discoverability without paid ads | High | High | Target specific developer/data niches with organic GitHub, SEO, and free-tier-to-paid ("freemium CLI/web tool + Pro pack") funnel |
| RSK-002 | Platform payout/verification friction for Vietnam | Medium | High | Use Gumroad (supports direct VND bank payout & MoR) or Payhip + PayPal; prepare all listing assets before requesting owner verification |
| RSK-003 | Accidental expenditure > 0 VND | Low | Critical | Hard 0 VND cap in `AGENTS.md`; no paid APIs, no domains, no hosting subscriptions |
| RSK-004 | Over-engineering before demand validation | Medium | High | Build smallest testable product (CLI + static web demo) first; validate with real users before adding backend |
