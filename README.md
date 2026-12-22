# When Depth Beats Breadth
## Scheduling Expiring Diagnostic Probes for Distributed SLA Verification

**Tran An Khang** · FPT University, Ho Chi Minh City, Vietnam


[Original V5 artifact cited in the manuscript](https://github.com/buponbonbon/AutoRevenue/tree/artifact/cluster-computing-v5)
[Manuscript](main.pdf) · [Supplementary information](supplementary.pdf) · [Figures](figures/) · [Offline companion](offline_companion.html)

A coordinator has a limited number of reads per incident. It can schedule several probes before receiving replies, but skipped slots expire. Which order preserves the most evidence for detecting an SLA improvement?

With two reliable batches, breadth-first level order minimizes the budget for preserving all evidence. For each fixed surplus δ = b − q ≥ 3, depth-first preorder eventually retains more worst-case evidence as depth q grows. The crossover depends on δ. At δ = 4 the ratio of coverage constants is 16/13. It approaches two as δ grows.

To explore the four-level example without installing Python, download [offline_companion.html](offline_companion.html) and open it locally. Compare plans A, B and C with Figures 1–2.

## Verify two depth-8 results

Use Python 3.10+ with assertions enabled. The commands below use a POSIX shell. If you already have this branch checked out, start at the virtual environment step in its root.

```bash
git clone --single-branch --branch artifact/cluster-computing-v5 https://github.com/buponbonbon/AutoRevenue.git sla-probes
cd sla-probes
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python verify_depth.py
```

**Budget 10.** The verifier prints `exact` for the two-batch preorder optimum 7/128 using [depth8.json](depth8.json). The retained fraction is 1/W(T). Under the paper's assumptions, W(T) gives the sharp worst-case multiplier for expected incidents at fixed error.

**Budget 12.** Run the following in the same directory to check the crossover without rerunning the stopping simulations. The final line shows the certified preorder lower bound, approximately 0.105498, above the level-order ceiling 13/128 ≈ 0.101563.

```bash
python - <<'PY'
import json
from fractions import Fraction
from pathlib import Path
import cover_pricing as cp
from order_reversal import certify_preorder_for_depth

cert = json.loads(Path("crossover_d4_q8.json").read_text())
ceiling = cp.price(cp.tree(8, "level"), 12, [1.0] * 128, 1.0)[0]
assert round(ceiling) == 13
lower = certify_preorder_for_depth(8, delta=4, reuse_cert=cert)["min_cov"]
assert lower > Fraction(13, 128)
print(float(lower), ">", 13 / 128)
PY
```

## Find the evidence

Appendices A–C cover the statistical model and proofs. Appendix H, Table S16 indexes the files below. Follow the links to inspect saved outputs before launching benchmarks.

| Question | Paper location | Saved evidence |
|---|---|---|
| When does preorder overtake level order? | Theorem 3, Fig. 3, Appendix C.12 | [Crossover certificate](crossover_d4_q8.json) · [Base covers, sampler and stopping runs](spine_bridge_results.json) |
| How do deadlines change the ranking? | Tables 1–2, Fig. 4, Appendix C.11 | [Multi-batch results](multibatch_results.json) · [Baseline comparisons](sota_benchmark_results.json) |
| How does throughput scale across workers? | Fig. 5b, Table S9 | [Loopback TCP measurements](worker_scaling_results.json) |
| What changes when losses persist? | Fig. 5a, Appendix F.4, Table S10 | [Burst simulations and socket tests](burst_loss_results.json) |

- **Stopping.** At depth 16 with δ = 4, Shifted-Spine averaged 34,391 incidents versus 37,572 for the level-order ceiling benchmark across 50,000 streams per arm. The 8.5% reduction measures incidents, not elapsed time.
- **Deadlines.** At depth 7, three-batch Cut-Sweep Opt retained 12.71% versus 1.58% for three-batch Lossless-CG. Two-batch BFS led at depths 4–6. The depth-6 means of 74.84 versus 528.73 compare the two three-batch designs.
- **Persistent loss.** The fresh-incident Gilbert–Elliott optimality argument assumes independent initialization. In the persistent model, q₂ is the probability of issuing batch 2 after batch 1 survives. Appendix F.4 uses 2/3 for worst-route stopping and 5/6 for balanced-route TCP.
- **Scope.** Appendices D–E describe archive and workflow studies. Appendix G reports five Linux guests under QEMU. This branch does not include the full archive or guest replay harnesses. The worker scripts measure local TCP processes.

## Rerun selected experiments

Run individual commands from the branch root in a disposable copy. Some scripts overwrite tracked JSON or figures. TCP runs need local sockets and multiple processes. Latency and throughput depend on the host.

| Command | Purpose |
|---|---|
| `OPENBLAS_NUM_THREADS=1 python depth.py` | Recompute the budget-10 certificate before running the verifier again |
| `python order_reversal.py --reuse-q8` | Recheck the saved crossover and run the sampler and stopping study. Omit the flag to solve the crossover LP again |
| `python multi_batch_cover.py` | Compute reliable and deadline-aware covers |
| `python sota_baselines.py` | Compare scheduling policies at depths 4–7 |
| `python worker_scaling_tcp.py` | Run 1–8 worker tests at depths 4 and 16 |
| `python burst_loss_study.py` | Run burst-loss studies, including eight-worker TCP |
| `python timing_study.py` | Run the baseline timing study |
| `python generate_figures.py` | Regenerate Figures 1–5 and S1. Figures S2–S6 are supplied as PDFs |

For bounded delay horizon D, the cut-sweep cost O(rDn²qb⁴) applies to one pricing call. Total runtime also depends on column-generation iterations and master LP solves.

## Build the papers

Use a LaTeX installation with pdfLaTeX and BibTeX. The branch includes the Springer class, bibliography style and [references](references.bib).

```bash
pdflatex main && bibtex main && pdflatex main && pdflatex main
pdflatex supplementary && bibtex supplementary && pdflatex supplementary && pdflatex supplementary
```
