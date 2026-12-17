# Recoverability-aware worker placement

**Research prototype.** The earlier [release ceiling](RELEASE_CEILING.md)
held the worker order fixed. This experiment chooses *which* ready tasks
go to which workers. It retains that study and its negative result. The
target remains [The Journal of Supercomputing](https://link.springer.com/journal/11227/aims-and-scope);
neither production deployment nor submission is implied.

## Model

A verified dependency DAG is processed by non-preemptive workers in
shared failure domains. Each task has a declared execution-cost matrix
and an upper bound on attempted work for each worker. One permanent
domain failure may start at an unknown admission. A latent fault is
reported after the admitted task runs; after the first confirmed failure
in a domain no more primaries are launched there. A failed task can be
placed on an alternate remaining worker when its failed attempt returns.
A task's children become ready only on verified output.

Every policy uses the same rolling booked-risk limit. Before the first
visible failure, all launched attempts that will fail in that domain are
still unresolved. Their bounded charges fit the cap. After that report,
no new attempts are sent to that domain. Consequently the sum of failed
work from one such episode is no greater than the cap. A surviving
worker may be slower, but the proof concerns capped work, not clock time.

## Exact two-stage choice on a bounded ready wave

Let a legal wave assign distinct ready tasks to free workers within each
domain's residual cap. Nominal score is the maximum projected worker
completion plus that task's best-route downstream critical tail. A
bounded priority prefix and maximum matching cardinality are common to
all policies. An admissible wave must have a nominal score no greater
than 1.08 times the best nominal score in the candidate set.

For each possible failed domain, keep existing and new work on survivors
fixed. Assign the affected attempts an estimated failed-report release
time. For their recovery, enumerate all orders and assignments to
surviving workers. For a fixed per-worker job order, its earliest
feasible schedule minimizes every end time; each such order can be
linearized into an enumerated permutation. Thus the computed projected
tail score is exact for this **conditional, fixed wave**. The proposed
rule picks the wave that minimizes the largest of its per-domain
best-recovery scores, with deterministic tie breaking. The equally
informed mean control minimizes half-weighted nominal and half-weighted
conditional averages over the identical guarded candidates.

It follows that minimax cannot have a worse **predicted maximum wave
score** than the matched mean control on that same state. This is not a
dominance result for the adaptive whole-DAG trajectory. Future arrivals,
clock jitter, actual report times and later congested descendants need
not match the wave abstraction. Threats include a single host and the
enumerator's CPU cost; cost grows with the width of the ready prefix
and affected-domain worker count.

## An exact, cheaper search

For a tentative wave, relax contention *among recoveries* but keep
their release times, existing survivor occupancy and critical tails.
Each failed task can optimistically use its individually best survivor.
The maximum gives a lower bound on that scenario's exact recovery score.
The maximum and sum of these lower bounds are componentwise lower
bounds on the two first tie-break objectives. If that lexicographic pair
already exceeds the incumbent's exact pair, skip the wave. Always
evaluate ties, since health, charge or assignment IDs can break a tie.
The pruned algorithm returns the same wave as enumeration.

The optional error-envelope analysis varies every declared duration,
remaining time, report delay and tail in a box. For each fixed matching
all feasible continuation completion times are nondecreasing in those
parameters. Both minimization over recovery orders and maximum over
domains preserve monotonicity: evaluate the all-low and all-high
corners to bound the modeled worst score. A candidate's upper bound
lower than the comparator's lower bound certifies a strict improvement
**for this wave** under the declared error box. The intervals are not
empirical uncertainty estimates or a promise about production deadlines.

## Locked results

[Protocol](PLACEMENT_PROTOCOL.md) · [Pinned independent families](placement_manifest.json) ·
[Raw 1,200 observations](results/worker-placement/primary.csv) ·
[Paired summary](results/worker-placement/primary.json)

Four local CPU processes, 10 held-out DAG families (five independent
WfInstances applications and five explicitly generated shapes), five
scenarios and six layouts. No cap violations. These are real worker
timings with simulated admission failures and synthetic CPU kernels, not
failure times from WfInstances or distributed production evidence.

| Matched policy | P95, worse of both possible failed domains | Total timed CPU over both failed-domain trials |
|---|---:|---:|
| Exact nominal | **185.63 ms** | 41.215 s |
| Spread by exposure | 192.35 ms | **41.173 s** |
| Exact expected score | 196.19 ms | 41.527 s |
| Exact minimax | 192.29 ms | 41.821 s |

Minimax versus matched expected: **−1.99% P95, +0.71% CPU**.
Family/layout descriptive intervals are P95 **[−16.6%, +13.1%]** and
CPU **[−1.4%, +2.9%]**. The preregistered 5% practical P95 threshold
and an interval wholly below zero were not met. Nominal matching beat
minimax on pooled incident P95 and healthy P95 (117.24 versus 133.53 ms).
The worst-domain P95 for delayed onset was 204.35 → 194.44 ms versus
expected, but its interval also crosses zero. All adverse cells and the
separate trace/generated tables are retained. No overall baseline victory
or known acceptance probability follows.

### Positive scoped result: exactly the same placements at lower planner cost

[Separate protocol](PLACEMENT_EFFICIENCY_PROTOCOL.md) ·
[Auxiliary measurements](results/worker-placement/efficiency.json)

Across 400 seeded snapshots, pruning returned identical complete wave
selections and scores. It reduced exact recovery evaluations from
**6,736 to 2,072 (−69.2%)**, and median five-batch solver CPU from
**274.8 to 226.9 ms (−17.4%)**. In a separate 120-run real-worker check,
pruned minimax reduced controller CPU from 1.021 to 0.930 s (−8.9%)
relative to enumeration, but total CPU rose from 8.006 to 8.252 s and
P95 rose from 201.4 to 213.8 ms. Different observed report order and OS
noise can yield different actual trajectories despite identical rules
on the same snapshot. This is a verified **search-efficiency** result,
not an end-to-end speedup or a replacement for the locked study.

## Related work and positioning

- [Topcuoglu, Hariri and Wu, HEFT](https://doi.org/10.1109/71.993206):
  heterogeneous workflow ranking and early completion are established.
  The nominal control uses familiar critical-tail costs but uses exact
  ready-wave matching; it is not a full HEFT reimplementation.
- [DieHard](https://research.google/pubs/diehard-reliable-scheduling-to-survive-correlated-failures-in-cloud-data-centers/)
  already optimizes correlated-failure-aware placement and replication.
  This prototype does not launch duplicate copies; its measured
  comparison concerns conditional rerouting after failed reports.
- [FASTER (Zhu et al.)](https://doi.org/10.1109/TPDS.2016.2543731)
  already schedules primary/backup tasks with timing guarantees.
  [DARCS](https://www.sciencedirect.com/science/article/abs/pii/S1383762126003371)
  already handles agent-workflow deadlines, reliability, and correlated
  faults with admission and reassignment. Neither broad notion is novel
  here. The scoped difference is exact local max-over-domain recourse
  under the same ready-wave cap and nominal guard, with an equal-model
  expected-score ablation and an exact pruning certificate.
- [Anchor-robust project scheduling](https://doi.org/10.1287/opre.2022.2315)
  already studies robust baseline decisions and scenario recourse. This is
  an application/algorithm for an admission-failure observation regime,
  not a new general robust-optimization paradigm.

In the exploratory [250-snapshot box check](results/worker-placement/certificate.json),
the strict worst-domain improvement and nominal guard both certified 31
snapshots at zero modeling error, 13 at ±1%, and zero at ±5% or ±10%.
At ±5%, one snapshot still certified the worst-domain gain alone. This
is a calibration warning, not proof that errors of 5% are typical.

The fastest next falsification is to collect trustworthy measured
gateway and worker traces, test whether per-wave projected advantages
predict whole-DAG outcomes, and add uncertainty-aware multi-wave
planning only if that predictor calibrates. The present controls are
stronger than the prior fixed-worker study but do not certify superiority
on a production system.

```sh
python -m unittest discover -s tests -v
python -m research.placement_bench ../data --download --split evaluation --output ../placement.json
python -m research.placement_efficiency ../data ../placement-efficiency.json
python -m research.placement_certificate
```
