# When Depth Beats Breadth: Scheduling Expiring Diagnostic Probes for Distributed SLA Verification

**Target Journal:** *Cluster Computing* (Springer Nature, JCR Q1 / SJR Q1, single-blind review, Hybrid Subscription 0 VND)  
**Author:** Tran An Khang — FPT University, Vietnam (`khangtase201860@fpt.edu.vn`)

## Manuscript Files
- `main.tex` / `main.pdf`: 19-page main manuscript (strictly under 20 pages total, including 61 references) formatted with `sn-jnl.cls` (`pdflatex,sn-basic,Numbered`) and `sn-basic.bst` (0 errors, 0 warnings, 0 overfull/underfull hboxes in both repository and flat Overleaf/SNAPP layouts via `\graphicspath{{./}{figures/}}`). Includes 5 core *Cluster Computing* tables (Spine-Depth Paradox $\delta=4$ bridge & 5-paradigm SOTA stopping in Table 1, $q=4$--$7$ SOTA deadline comparison in Table 2, loopback TCP in Table 3, five-VM Linux QEMU summary in Table 4, and practitioner decision matrix in Table 5) and 5 vector figures (`figure1.pdf`--`figure5.pdf`).
- `supplementary.tex` / `supplementary.pdf`: 26-page compact Supplementary Information (Appendices A–H, Figures S1–S6, Tables S1–S16, complete proofs, base-seeded $O(q)$ Shifted-Spine implementation & runtime verification, five-paradigm SOTA baseline protocols, full 12-cell finite-archive RMSE breakdown in Table S3, 1-to-8 worker multi-process TCP scaling in Table S9, correlated Gilbert–Elliott burst-loss analysis & live 8-worker TCP burst-drop table in Table S10, extended sensitivity checks, empirical protocols, and the complete reproducibility artifact index in Appendix H / Table S16).
- `requirements.txt`: Minimal Python package requirements (`numpy`, `scipy`, `sympy`, `matplotlib`).
- `references.bib`: Verified bibliography (61 cited works in `main.tex`, including 15 CrossRef-verified papers from IEEE TKDE, ACM TKDD, Springer KAIS, ACM KDD, and IEEE ICDM plus 4 recent *Cluster Computing* articles and 5 SOTA scheduling baselines; `[T1]{fontenc}` diacritics and DOIs verified).
- `figures/`: Vector PDF figures (`figure1.pdf`–`figure5.pdf` for the main manuscript; `figureS1.pdf`–`figureS6.pdf` for Supplementary Information).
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

4. **Run five-paradigm SOTA baseline benchmarks across $q=4$--$7$ and depth-6 50,000-stream stopping (up to 8 parallel workers):**
   ```bash
   python sota_baselines.py
   ```
   Benchmarks `Cut-Sweep Opt` ($r=2,3$) against `Lossless-CG` ($r=2,3$), `StochProbe-Greedy` ($r=2$), `Dist-Greedy` ($r=2$), `BFS-Level Opt` ($r=2$), and `EXP3 Online Bandit` ($r=2$), saving `sota_benchmark_results.json`.

5. **Run 1-to-8 independent OS worker multi-process TCP horizontal scaling benchmark (depth 4 & live depth-16 $O(q)$ Shifted-Spine):**
   ```bash
   python worker_scaling_tcp.py
   ```
   Verifies 100% outcome exactness across all 76,800 attempts (`W in {1, 2, 4, 8}`, 4 persistent `TCP_NODELAY` streams/worker, 1 ms reply delay) and saves `worker_scaling_results.json`.

6. **Run correlated Gilbert–Elliott burst-loss study (exact Markov cut-sweep + deadlines, 50k persistent Markov stopping, and live 8-worker TCP burst-drop sockets):**
   ```bash
   python burst_loss_study.py
   ```
   Verifies 100% outcome exactness across 143,360 live TCP attempts and saves `burst_loss_results.json`.

7. **Reproduce baseline stopping & deadline-pricing tables (`figures/figureS2.pdf`, Table S1):**
   ```bash
   python timing_study.py
   ```

8. **Regenerate vector figures (`figure1.pdf`–`figure5.pdf`, `figureS1.pdf`):**
   ```bash
   python generate_figures.py
   ```

9. **Compile PDFs (`pdflatex` + `bibtex`):**
   ```bash
   pdflatex main && bibtex main && pdflatex main && pdflatex main
   pdflatex supplementary && bibtex supplementary && pdflatex supplementary && pdflatex supplementary
   ```

## Provenance Note
The superseded MDPI *Applied Sciences* working draft remains archived on branch `research/applsci-manuscript` (commit `9f60024`), and earlier Springer *Computing* revisions remain archived on `research/chronological-cover-computing-v2..v4`.
