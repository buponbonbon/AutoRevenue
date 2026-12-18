# When Depth Beats Breadth in Expiring Sequential Testing

**Target Journal:** *Computing* (Springer, Journal ID 607, single-blind review)  
**Author:** Tran An Khang — FPT University, Vietnam (`khangtase201860@fpt.edu.vn`)

## Manuscript Files
- `main.tex` / `main.pdf`: 19-page main manuscript formatted with `sn-jnl.cls` (`pdflatex,sn-basic,Numbered`) and `sn-basic.bst`. Uses `\graphicspath{{./}{figures/}}` so it compiles with zero errors both in this repository layout and when uploaded flat to Overleaf or Springer Editorial Manager.
- `supplementary.tex` / `supplementary.pdf`: 38-page Supplementary Information (Appendices A–G, Figures S1–S6, Tables S1–S12, complete proofs, extended sensitivity checks, and empirical protocols).
- `references.bib`: Verified bibliography (published venues and DOIs updated; UTF-8/T1 diacritics checked).
- `figures/`: Vector PDF figures (`retry-route.pdf`, `cover-plan.pdf`, `reversal.pdf`, `stopping.pdf`, `multibatch.pdf`, `precision.pdf`, `systems.pdf`, `deadlines.pdf`, `frontier.pdf`, `monitoring.pdf`, `routes.pdf`).
- `offline_companion.html`: Zero-dependency interactive HTML verifier for the four-level preorder tree (Figure 1), Plans A/B/C, deadline slack, balanced Horvitz–Thompson scores, and the Section 6.2 HTTP transcript-scoring worked example.

## Reproducibility & Verification Scripts

Run from `research/manuscript/` with Python 3.10+, `numpy`, `scipy`, `sympy`, and `matplotlib`:

1. **Verify exact depth-8 two-batch certificate (`7/128`, Theorem 2):**
   ```bash
   python verify_depth.py
   ```
   Expected output: `exact`. To regenerate `depth8.json`, run `OPENBLAS_NUM_THREADS=1 python depth.py` in a scratch copy.

2. **Verify Theorem 3 (Spine-Depth Paradox & Order Reversal) and depth-8 crossover (`q=8, b=12`):**
   ```bash
   python order_reversal.py
   ```
   Verifies $K_{\mathrm{pre}}(\delta)$ vs. $K_{\mathrm{lvl}}(\delta)$ across $\delta \in [0, 200]$ (plus the analytic threshold $\delta \ge 64$), checks exact DP pricing across 72 cases, computes constructive $O(q)$-time shifted-spine bounds, and writes the rational crossover certificate `crossover_d4_q8.json` proving preorder strictly beats level order at depth 8 with $b = 12$ ($13.5037/128 > 13/128$).

3. **Run multi-batch deadline cover compiler, rational certificates & 50,000-stream stopping tests (Theorem 4):**
   ```bash
   python multi_batch_cover.py
   ```
   Cross-checks against `cover_pricing.py` and `timing_study.py`, solves exact $r=1, 2, 3$ reliable and deadline-constrained ($F_k = \min(k/4, 1)$) fractional path covers, verifies schedule feasibility and rational weights, runs 50,000-stream sequential stopping simulations (seed `94017`), and saves `multibatch_results.json`.

4. **Reproduce baseline stopping & deadline-pricing tables (Tables 1 and 2, `figures/stopping.pdf`):**
   ```bash
   python timing_study.py
   ```

5. **Regenerate redesigned vector figures (`retry-route.pdf`, `cover-plan.pdf`, `reversal.pdf`, `multibatch.pdf`, `frontier.pdf`):**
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
