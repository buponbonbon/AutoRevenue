# AutoRevenue — Autonomous Digital Agency & Multi-Channel Revenue Engine

**AutoRevenue** is an autonomous, zero-additional-capital (`0 VND`) digital business engine.

## Current State (Turn 03 — Verified)
- **Opportunity Engine (`src/engine/`):**
  - `hunter.py`: Opportunity schema, deduplication, expiration detection, and live read-only GitHub public bounty issue adapter (`github_public: connected`). Upwork MCP, Fiverr, Freelancer, and Gumroad/Payhip are marked `not_connected` until owner onboarding.
  - `evaluator.py`: Automated screening for 0 VND budget, prohibited keywords, deliverable clarity, and capability matching.
  - `router.py`: Maps required skills to verified local tools.
- **Implemented & Tested Studios:**
  - **Image Processing Studio (`src/studios/image_batch.py`):** Batch directory resize/pad/EXIF-transpose/enhance/format-conversion with structured reporting (Pillow 12.1.1). *Background removal (`rembg`) and video (`ffmpeg`) are Not Implemented.*
  - **Graphic Design Studio (`src/studios/svg_pack.py`):** Generates editable 24x24 SVG icon packs (`demos/svg_pack/`).
  - **Software & Data Studio (`src/safeseed/`):** Deterministic PII/secret pseudonymizer (`EXP-001`, Gate `R0`) with ephemeral random salt, Luhn card validation, and no unsupported compliance claims.
- **Financial Status:** Additional Capital: `0 VND` | Realized Revenue: `0 VND` | Net Profit: `0 VND` | Real Orders: `0`.
- **Owner Intervention Required:** 1-time account/KYC onboarding on Payhip/Gumroad/Fiverr when ready to publish listings.
