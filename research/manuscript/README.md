# When Depth Beats Breadth: Scheduling Expiring Diagnostic Probes for Distributed SLA Verification

**Target Journal:** *Computing* (Springer, Journal ID 607, single-blind review)  
**Author:** Tran An Khang — FPT University, Vietnam (`khangtase201860@fpt.edu.vn`)

## Manuscript Files
- `main.tex` / `main.pdf`: 19-page main manuscript formatted with `sn-jnl.cls` (`pdflatex,sn-basic,Numbered`) and `sn-basic.bst` (0 errors, 0 warnings in both repository and flat Overleaf/SNAPP layouts via `\graphicspath{{./}{figures/}}`). Includes 7 tables (including the Spine-Depth Paradox $\delta=4$ bridge in Table 1, five-VM Linux QEMU summary in Table 5, practitioner decision matrix in Table 6, and artifact index in Table 7) and 5 vector figures.
- `supplementary.tex` / `supplementary.pdf`: 39-page Supplementary Information (Appendices A–G, Figures S1–S6, Tables S1–S12, complete proofs, base-seeded $O(q)$ Shifted-Spine implementation & runtime verification, extended sensitivity checks, and empirical protocols).
- `references.bib`: Verified bibliography (41 cited works in `main.tex`; published venues, DOIs, consistent preprint URLs, and `[T1]{fontenc}` diacritics checked).
- `figures/`: Vector PDF figures (`retry-route.pdf`, `cover-plan.pdf`, `reversal.pdf`, `stopping.pdf`, `multibatch.pdf`, `precision.pdf`, `systems.pdf`, `deadlines.pdf`, `frontier.pdf`, `monitoring.pdf`, `routes.pdf`).
- `offline_companion.html`: Zero-dependency interactive HTML verifier for the four-level preorder SLA tree (Figure 1), Plans A/B/C (Figure 2), deadline slack, balanced Horvitz–Thompson scores, and Section 6 HTTP transcript scores.

## Reproducibility & Verification Scripts

Run from `research/manuscript/` with Python 3.10+, `numpy`, `scipy`, `sympy`, and `matplotlib`:

1. **Verify exact depth-8 two-batch certificate (`7/128`, Theorem 2):**
   ```bash
   python verify_depth.py
   ```
   Expected output: `exact`. To regenerate `depth8.json`, run `OPENBLAS_NUM_THREADS=1 python depth.py` in a scratch copy.

2. **Verify Theorem 3 (Spine-Depth Paradox), base-seeded $O(q)$ sampler benchmark, and $\delta=4$ bridge stopping tests:**
   ```bash
   python order_reversal.py --reuse-q8
   ```
   (Omit `--reuse-q8` to re-solve the depth-8 preorder LP from scratch.) Verifies $K_{\mathrm{pre}}(\delta)$ vs. $K_{\mathrm{lvl}}(\delta)$ across $\delta \in [0, 200]$ (plus analytic threshold $\delta \ge 64$), checks 72 exact DP pricing cases, certifies exact rational preorder base covers for $d \in \{5, 6, 7, 8\}$ at $\delta=4$, verifies zero chronological/budget violations and empirical leaf coverage across 290,000 draws of the pure-Python $O(q)$ Shifted-Spine sampler (`399,534` schedules/s at $q=8$, `143,062`/s at $q=16$, `94,910`/s at $q=32$), runs 50,000-stream controlled sequential stopping (seed `94017`) at $(q=8, b=12)$ and $(q=16, b=20)$, and saves `crossover_d4_q8.json` and `spine_bridge_results.json`.

3. **Run multi-batch deadline cover compiler, rational certificates & 50,000-stream stopping tests (Theorem 4):**
   ```bash
   python multi_batch_cover.py
   ```
   Cross-checks against `cover_pricing.py` and `timing_study.py`, solves exact $r=1, 2, 3$ reliable and deadline-constrained ($F_k = \min(k/4, 1)$) fractional path covers, verifies rational weights, runs 50,000-stream stopping tests (seed `94017`), and saves `multibatch_results.json`.

4. **Reproduce baseline stopping & deadline-pricing tables (`figures/stopping.pdf`, Table S1):**
   ```bash
   python timing_study.py
   ```

5. **Regenerate vector figures (`retry-route.pdf`, `cover-plan.pdf`, `reversal.pdf`, `multibatch.pdf`, `frontier.pdf`):**
   ```bash
   python generate_figures.py
   ```

6. **Compile PDFs (`pdflatex` + `bibtex`):**
   ```bash
   pdflatex main && bibtex main && pdflatex main && pdflatex main
   pdflatex supplementary && bibtex supplementary && pdflatex supplementary && pdflatex supplementary
   ```

## Provenance Note
The superseded MDPI *Applied Sciences* working draft remains archived on branch `research/applsci-manuscript` (commit `9f60024`) and is cleanly separated from this Springer *Computing* submission directory.
