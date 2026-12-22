# When Depth Beats Breadth: Scheduling Expiring Diagnostic Probes for Distributed SLA Verification

**Author:** Tran An Khang — FPT University, Ho Chi Minh City, Vietnam (`khangtase201860@fpt.edu.vn`)  
**Target Venue:** *Cluster Computing* (Springer Nature)

This repository branch provides the self-contained manuscript sources, compiled PDFs, vector figures, rational LP/dual certificates, simulation benchmarks, multi-process TCP harness, and interactive offline companion for:

> **When Depth Beats Breadth: Scheduling Expiring Diagnostic Probes for Distributed SLA Verification**

---

## Quick Start

Install Python dependencies (Python 3.10+):

```bash
pip install -r requirements.txt
```

Verify the exact rational depth-8 two-batch cover certificate (`7/128`, Theorem 2):

```bash
python verify_depth.py
```

Expected output: `exact`.

---

## Repository Contents

| Category | File(s) | Description |
|---|---|---|
| **Manuscript & Supplement** | `main.tex`, `main.pdf`, `supplementary.tex`, `supplementary.pdf`, `references.bib`, `sn-jnl.cls`, `sn-basic.bst` | Main manuscript (21 pages: 16.2 pages text + full 10pt references; 5 tables, 5 full-width figures, 61 references) and Supplementary Information (43 pages, native Springer typography, Appendices A–H, Figures S1–S6, Tables S1–S16). Compiles with zero warnings in both folder and flat layouts. |
| **Figures** | `figures/figure1.pdf`–`figure5.pdf`, `figures/figureS1.pdf`–`figureS6.pdf`, `generate_figures.py` | Publication vector figures and generator script. |
| **Two-Batch Cover & Exact Rational Verification** | `cover_pricing.py`, `depth.py`, `verify_depth.py`, `depth8.json` | $O(nqb^3)$ chronological cut-sweep pricing and exact rational certificate for $1/W = 7/128$ at depth $q=8, b=10$. |
| **Spine-Depth Paradox & $O(q)$ Sampler** | `order_reversal.py`, `crossover_d4_q8.json`, `spine_bridge_results.json` | Theorem 3 verification ($\delta \in [0, 200]$), exact rational base covers ($d \in \{5,6,7,8\}$), pure-Python $O(q)$ Shifted-Spine Lottery (`143,062` schedules/s at $q=16$), and 50,000-stream $\delta=4$ stopping tests ($q=8, 16$). |
| **Multi-Batch Deadlines & 5 SOTA Baselines** | `multi_batch_cover.py`, `multibatch_results.json`, `sota_baselines.py`, `sota_benchmark_results.json` | $O(rDn^2qb^4)$ bounded-horizon cut-sweep compiler (Theorem 4) and 5-paradigm SOTA benchmark (`Lossless-CG`, `StochProbe-Greedy`, `Dist-Greedy`, `BFS-Level Opt`, `EXP3 Bandit`) across $q=4$–$7$ and depth-6 50k stopping. |
| **Horizontal TCP Scaling (1–8 Workers)** | `worker_scaling_tcp.py`, `worker_scaling_results.json` | Multi-process OS TCP worker scaling ($W \in \{1,2,4,8\}$, 4 persistent `TCP_NODELAY` streams/worker, 1 ms reply delay) for $q=4$ and live depth-16 $O(q)$ Shifted-Spine probing (76,800 verified attempts). |
| **Correlated Gilbert–Elliott Burst Loss** | `burst_loss_study.py`, `burst_loss_results.json` | Exact Markov cut-sweep + deadline interaction ($q=6$), 50k cross-incident persistent Markov stopping, and live 8-worker OS TCP burst-drop sockets (143,360 verified attempts; Figure 5a, Table S10). |
| **Timing Study & Interactive Inspector** | `timing_study.py`, `offline_companion.html` | Baseline stopping/pricing reproduction (Table S1, Figure S2) and zero-dependency browser inspector for Figure 1, Plans A/B/C, deadline slack, and transcript scores. |

---

## Reproducing All Experiments

1. **Exact depth-8 rational certificate (`7/128`):**
   ```bash
   python verify_depth.py
   ```
   *(To regenerate `depth8.json` from scratch, run `OPENBLAS_NUM_THREADS=1 python depth.py`.)*

2. **Theorem 3 Spine-Depth Paradox, $O(q)$ sampler benchmark, and $\delta=4$ stopping bridge:**
   ```bash
   python order_reversal.py --reuse-q8
   ```
   *(Omit `--reuse-q8` to re-solve the depth-8 preorder LP from scratch.)*

3. **Theorem 4 multi-batch deadline compiler & rational certificates:**
   ```bash
   python multi_batch_cover.py
   ```

4. **Five-paradigm SOTA baseline benchmark ($q=4$–$7$ and depth-6 50k stopping):**
   ```bash
   python sota_baselines.py
   ```

5. **Horizontal 1-to-8 OS TCP worker scaling ($q=4$ and live depth-16 $O(q)$ Shifted-Spine):**
   ```bash
   python worker_scaling_tcp.py
   ```

6. **Correlated Gilbert–Elliott burst-loss study (Markov cut-sweep, 50k persistent stopping, 8-worker TCP burst drops):**
   ```bash
   python burst_loss_study.py
   ```

7. **Baseline stopping & deadline pricing (Table S1, Figure S2):**
   ```bash
   python timing_study.py
   ```

8. **Regenerate vector figures (`figure1.pdf`–`figure5.pdf`, `figureS1.pdf`):**
   ```bash
   python generate_figures.py
   ```

9. **Compile LaTeX PDFs (`pdflatex` + `bibtex`):**
   ```bash
   pdflatex main && bibtex main && pdflatex main && pdflatex main
   pdflatex supplementary && bibtex supplementary && pdflatex supplementary && pdflatex supplementary
   ```
