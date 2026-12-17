# Verified frontier coupons and survivor cohorts

This is an offline CPU-lab follow-up, not a deployment or a ready-to-merge
performance claim. Target decision is in the [acceptance protocol](WITNESS_ACCEPTANCE_PROTOCOL.md).
Prior J30 and J60 results are unchanged in [PR #5's report](FAIL_STOP_CONTINUATION.md).

## Model and invariants

Workers execute a known digest kernel for bounded, synthetic tasks;
application graph data supplies prerequisites and relative workload, never
executable user code. Phases and fault cases sample a single permanent
domain that rejects new work from its onset. A worker stops a packet at the
first reported rejection, or yields a not-yet-started suffix on a recorded
stop signal. This excludes silent/corrupt workers, arbitrary subprocess
loss and multiple-fault production settings.

**Prefix coupon.** A packet is an ordered list of locally valid task
dependencies. Every stage is tagged with packet epoch, task id and exact
effort, and its result is checked against the declared digest. The
coordinator accepts only a contiguous prefix, never one with an
intermediate failure. Validate predecessor counters before releasing any
external successor. The static offer for one optional cut is based on
the time saved before a sibling can be scheduled; it is a timing proxy,
not a real-time guarantee. In the `closed_cut` ablation the same wave
planner proposes continuations, but no intermediate evidence is sent and
no credit is returned early. Since future state changes when evidence is
withheld, the two policies need not produce the same downstream packets.

The smallest robust failed-work reservation of an uncompleted fail-stop
suffix is the largest allowed single-attempt charge on that suffix.
It is an upper bound because one rejection stops that packet, and is
tight in the model allowing onset just before its largest remaining
task, all earlier stages succeeding. Once the checked prefix has
succeeded, the same argument applies to the shorter suffix. Before the
first accepted failure a packet with an unseen failed task stays booked,
so first confirmed closure sees all still-possible losses in the
active reservations. No new packets enter that domain thereafter.
Different lanes may report in either order; within a lane the epoch and
prefix length determine which evidence is admissible. This proves a
bound for failed kernel work, not a cap on healthy computation, and
does not allow releasing credit on an unknown result or timeout.

**Survivor certificate.** If at most one domain can fail and an epoch-
valid report proves that domain `d` failed, the feasible incident set
is the singleton `{d}`. The failed-work cost of all *new* admissions to
the remaining domain is zero throughout this set. This says nothing
about their successful CPU cost. Pending reservations in the failed
domain stay closed to new use. No such deduction is allowed without a
confirmed failure or under a multi-domain failure contract.

**Matched two-lane tail solver.** Following a certificate, consider the
top four currently ready jobs and both surviving workers' remaining
occupied slots. For each of the at most 16 assignments, sort a lane's
cohort by decreasing delivery tail. The two-adjacent-job interchange is
valid even with differing lane speeds: if tail $q_i \ge q_j$, ordering
$i,j$ cannot increase $\max_k(C_k+q_k)$ relative to $j,i$ for the
same fixed lane assignment and start time. Enumerating assignments
therefore optimizes this **fixed ready-cohort surrogate**, not the whole
online DAG. Compute the same score constrained to the ordinary
first-choice heads, and deviate only if the predicted improvement
exceeds a measured round-trip proxy. The next forecast stays revocable;
only actually free workers receive jobs. `cert_fixed` is the ablation
with the same certificate accounting and original nominal first heads.

## Novelty check

- [Elshazly, Lordan, Ejarque and Badia](https://doi.org/10.1177/1094342021997558)
  already release data dependencies eagerly in PyCOMPSs. Earlier outputs
  and task chaining are not novel here. The narrower difference is an
  intermediate verified graph release with a tight suffix **failed-work**
  coupon, in a stated single-domain failure model.
- [Chen, Ferreira da Silva, Deelman and Fahringer](https://doi.org/10.1109/TCC.2015.2427200)
  already study dynamic fault-tolerant clustering and selective
  reclustering; [Bramas and Ketterlin](https://doi.org/10.7717/peerj-cs.247)
  already study acyclic task clustering with release and granularity
  tradeoffs. Our negative measurements do not negate their results.
- The descending-tail order itself is classical: [Jackson's semi-preemptive scheduling on a single machine](https://doi.org/10.1016/j.cor.2010.02.008)
  discuss Jackson's equal-release rule. The cohort search is a small
  exact specialization used only after certified closure, not a new
  optimal schedule for general DAGs.
- [Beránek et al.](https://doi.org/10.1007/s11227-022-04438-y) document
  sensitivity to scheduler/worker environment. These runs use real process
  clocks, but public DAG samples and synthetic faults are not deployment
  evidence. PSPLIB's original purpose is project scheduling
  ([Kolisch and Sprecher](https://doi.org/10.1016/S0377-2217(96)00170-1)).

## Development evidence (not held-out)

Every measured pilot is available losslessly: [A](results/witness_frontier/development-a.json.gz), [B](results/witness_frontier/development-b.json.gz), [C](results/witness_frontier/development-c.json.gz), [D](results/witness_frontier/development-d.json.gz). [Numeric contrasts, descriptive intervals and replay options](results/witness_frontier/development-summary.json).

| Pilot | Candidate | Fault P95 (ms) | Fastest required control (ms) | P95 change | Healthy change vs fastest | CPU change vs lowest |
|---|---|---:|---:|---:|---:|---:|
| A | coupon | 111.99 | 90.24 | +24.10% | +9.83% | -0.82% |
| A | closed_cut | 81.49 | 90.24 | -9.69% | +21.12% | -2.97% |
| B | coupon | 149.74 | 131.23 | +14.10% | +18.07% | +1.05% |
| B | closed_cut | 150.28 | 131.23 | +14.52% | +5.48% | -0.73% |
| C | cert_fixed | 194.26 | 171.36 | +13.36% | +14.28% | +4.01% |
| C | cert_fuse | 182.19 | 171.36 | +6.32% | +14.45% | +0.92% |
| C | cert_closed | 184.55 | 171.36 | +7.70% | +2.91% | +3.60% |
| D | cert_fixed | 209.99 | 185.23 | +13.37% | +12.10% | +1.73% |
| D | cert_dp | 201.32 | 185.23 | +8.69% | -3.96% | +2.80% |
| D | fixed_alias | 183.96 | 185.23 | -0.68% | +14.18% | -1.59% |

The comparisons above use 1,600 paired resamples only as developmental diagnostics; the different pilots are not pooled.
Pilot D includes `fixed_alias`, a second label for the identical fixed-max logic, as a diagnostic of timing dispersion; it is not a new comparator or optimization.
Historical J60 groups in pilots C/D were reused only for development; no J30 or J60 observations were treated as fresh confirmation.

A/B share the original pilot runtime; the subsequent certifying variants add stronger full-process CPU clock checks. Exact kernel runtimes depend on the host and no between-pilot differences are attributed to an algorithm.

Reproduce the final developmental design for pilot D on the same historical data with:

```sh
python -m research.witness_frontier_bench ../data ../witness-dev-d.json --historical-j60 --groups 10 --layouts 66,67,68 --repeats 2 --arms single,fixed_max,paced_sum,guard_max,paced_max,cert_fixed,cert_dp,fixed_alias
python -m research.witness_frontier_stats ../witness-dev-d.json --focal cert_dp --draws 1600
```

Other development commands plus input-source hashes are documented in the summary and the historical [development loaders](continuation_bench.py).

**Decision: no-go for enrollment.** No candidate passed the development point gate. Neither J90 nor J120 was opened or measured. No primary P95 or acceptance claim follows from these runs.

Total retained local worker observations: **5,000**. No cap or artifact invariant violations were recorded by the harness.
