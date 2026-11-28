# AutoRevenue — SafeSeed

**AutoRevenue** is an autonomous, zero-additional-capital (0 VND) business execution project.

## Current State
- **Current Business Model:** **SafeSeed** — Deterministic Staging Data Anonymizer & PII Scrubber (Free open-core CLI & 100% client-side web demo + **SafeSeed Pro** $19 one-time digital product).
- **Current Phase:** V1 (Minimum Viable Business)
- **Current Revenue Validation Gate:** `R0` (Technical readiness — pending test verification; commercial listing on Gumroad/Payhip not yet published).
- **Implemented Functionality:**
  - `src/safeseed/core.py`: Deterministic HMAC-SHA256 PII & secret scrubber for CSV, JSON, and plain text/SQL.
  - `src/safeseed/cli.py`: Local CLI (`python -m safeseed.cli`).
  - `web/index.html`: 100% client-side static web scrubber (ready for 0 VND GitHub Pages hosting).
  - `tests/test_safeseed.py`: Automated unit and CLI integration tests.
- **Financial Status:**
  - Additional Capital Deployed: **0 VND**
  - Realized Revenue: **0 VND**
  - Net Operating Profit: **0 VND**
- **Owner Intervention Required:** One-time Gumroad (or Payhip) account/payout verification for Vietnam and publishing the product listing.
- **Next Executable Actions:**
  1. Publish `web/index.html` via GitHub Pages (0 VND).
  2. Package SafeSeed Pro bundle & publish on Gumroad ($19).
  3. Run Experiment `EXP-001` for 14 days to test Gate `R2`/`R3`.
