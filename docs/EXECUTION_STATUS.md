# Execution Status — AutoRevenue (Turn 25 — End of 3-Turn Sprint)

- **Last Updated:** 2026-12-02 (Turn 25)
- **Website (`agency_site/public/index.html`):** **`WEBSITE_LOCAL_READY`** (`wrangler@4.170.0` installed & verified; `wrangler whoami` -> not authenticated; awaiting 1-time `wrangler login` OAuth by owner).
- **Contra Storefront (`M1`):** Live ($19 Digital Product, $75 & $150 Services, Bank approved, Tax pending).
- **3-Turn Sprint (Turn 23–25) Result:**
  - **Orders:** `0` | **Revenue:** `0 VND` | **Net Profit:** `0 VND` | **Bank VND:** `0 VND` | **Additional Capital:** `0 VND`.
  - **Campaign Status:** Stopped per Turn 25 rule (no automatic Turn 26 with same strategy).

## Research track

- P0 implements an offline scheduling pilot with four policies and seven development fixtures. See the [research plan and results](../research/README.md).
- 2026-12-17: [Parallel replay](../research/INCIDENT_ENVELOPES.md) passed the internal development gate. Target: The Journal of Supercomputing. No submission, deployment or change to commercial status.
- Applied Sciences working draft adds a retrospective access-order audit on the 192 evaluation traces. No journal submission.
- AS-ACCESS-02 compared local transport for 512 new synthetic traces. The raw-comparison gate passed, the compact alternatives used less CPU. No multi-host or workflow speed claim.
- AS-INTEGRITY-01/02 measured 7,680 synthetic local workflow runs. The pilot was inconclusive. The extension passed internal gates for immediate rejection relative to injected delayed failure. Only early failures were exercised in the primary contrast. See research/manuscript/INTEGRITY.md.
- Computing alternative isolates the monitoring study and verifies 7/128 at depth eight using rational weights. No journal submission.
- Computing revision (2026-12-18). Added stopping curves, deadline pricing through three batches, and route sensitivity. Two OpenReview records and author verification remain open before submission.
- Computing v2 submission package (`research/chronological-cover-computing-v2`, 2026-12-18). Resolved all submission blockers (author `Tran An Khang`, `FPT University`, `khangtase201860@fpt.edu.vn`, full Springer Declarations, published DOIs/venues in `references.bib`, `[T1]{fontenc}`, removed leftover MDPI files, added `offline_companion.html`) and proved two new breakthroughs: Theorem 3 (Spine-Depth Paradox: preorder overtakes level order for every surplus $\delta \ge 3$ with $2\times$ asymptotic gain, $O(q)$-time LP-free Shifted-Spine Lottery, and certified depth-8 crossover `13.5037 > 13`) and Theorem 4 (unified multi-batch reply-loss/delivery-deadline equivalence + $O(r D n^2 q b^4)$ bounded-horizon cut-sweep compiler achieving up to $4.75\times$ over naive transfer). Both `main.pdf` and `supplementary.pdf` recompiled and visually verified; external HTTP/TCP/QEMU replay archive remains to be bundled before final public camera-ready release.
- Computing v3 submission package (`research/chronological-cover-computing-v3`, 2026-12-18). Retitled to *"When Depth Beats Breadth in Expiring Sequential Testing"* with high-impact abstract, tightened `main.pdf` to 19 pages total (strictly <20 pages) while preserving 100% of scientific content by relocating secondary figures/tables cleanly into `supplementary.pdf` (38 pages, `Fig. S1..S6` / `Table S1..S12`), redesigned Figures 1 (`retry-route.pdf`), 2 (`cover-plan.pdf`), and S1 (`frontier.pdf`) in unified vector PDF style via `generate_figures.py`, and fixed Overleaf/SNAPP flat-upload pathing (`\graphicspath{{./}{figures/}}`) with 0 errors and 0 warnings across both repo and flat builds.
