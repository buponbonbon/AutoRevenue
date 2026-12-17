# Ordered evidence for bounded speculative workflow dispatch

This is a follow-up to the [incident envelope](INCIDENT_ENVELOPES.md).
The previous model knew that outages began before the workflow and assumed
exact report times. Here an outage may start at an arbitrary **admission**
boundary, and reports may arrive in any order. The scope is one worker
scheduler inside an offline experiment, not an internet scanning, trading,
or business action system.

## Model and precise contribution

Fix a domain and a gateway with atomic, monotonically increasing admission
sequence IDs. Unknown cutoff f is the first ID whose admission encounters a
single persistent outage: requests with i < f are admitted while healthy
and those with i >= f fail. The gateway records that classification for
the request. A report can arrive late, in any order. The coordinator knows
the ID, reserved work charge q_i, and confirmed outcomes, not the cutoff.
A successful artifact and a failing domain report are separate states;
corruption or timeout does not certify a healthy domain. No later admission
occurs after the coordinator processes a confirmed domain failure.

Let S be the greatest ID with a confirmed success or zero, and U the set of
known in-flight, unacknowledged primary attempts. There are two independent
quantities: actual occupied worker slots and outstanding **domain-failure
exposure**. The latter equals the sum of q_i over i in U with i > S,
before the first observed failure. The worker slot and underlying cost
remain booked even when the domain-risk reservation is released.

### Tightness and episode bound

- **Upper bound.** Any candidate cutoff consistent with observations is
  larger than S. Therefore pending IDs at or below S cannot belong to the
  failed admission suffix. Each newer pending attempt can cost at most q_i.
- **Tightness with these observations.** With no confirmed failure and no
  other constraints on the unknown cutoff, choose f = S + 1 (or the first
  admission after S). This agrees with every success and makes every pending
  ID above S fail. If charges may attain their declared upper limits, no
  smaller universal bound follows from the outcome/ID observations alone.
  Arrival times could refine this bound in a stronger model; not assumed here.
- **Admit or hold.** Admit a primary only if this exposure plus its charge
  fits B. To prove total domain-failed work in one episode stays within B,
  take the instant just before observing the first failure. Every primary
  that truly failed is still unacknowledged and has ID > S. Every later
  dispatch bypasses that domain. Therefore the same cap bounds the complete
  episode, even if the outage began after earlier successes. For multiple
  domains the statement is per domain, not an aggregate cap.

Example: older request 1 holds five work units and newer request 2 holds three.
Budget is nine. When request 2 succeeds, request 1 still occupies a worker,
but no longer consumes any *failed-admission* budget. A nine-unit request can
start on a free worker. A plain pending-work ledger retains request 1's five
units and cannot admit it. This is not a refund of CPU or money.

### Deadline guard and wave choice

The runtime also explores a separate conditional deadline guard. A backward
pass on true dependencies plus worker-order edges sets each task's latest
finish F_i using a one-successful-route envelope. A primary is admitted
only if its outcome bound plus the full backup bound fit before F_i, as well
as its risk charge. A held task wakes at the latest unconditional backup
start, or sooner on evidence. With exact declared upper bounds, bounded
scheduler reaction included in those bounds, and a guaranteed backup, the
guard inductively meets the declared horizon; if the independent duration
or reaction bound fails, there is no wall-clock guarantee. The CPU benchmark
uses estimates, leaves overruns in the data, and does not convert timestamps
into absolute deadlines guaranteed on Linux.

For a ready wave the code can find an exact subset maximizing declared local
benefit under the remaining exposure cap. Work charge and benefit are integer
and positive. Dynamic programming prunes a state when a cheaper one already
has no smaller benefit. The retained highest benefit is exact for that
**wave preference**, not overall DAG utility, wall makespan or a future
resource optimum. Prefer the simpler capped policy if the added deadline
and selection logic has high measured cost.

## Reproduction and boundaries

See [frozen protocol](WORKER_PROTOCOL.md) and [WfInstances hashes](wf_manifest.json).
The worker CPU kernel is synthetic and uses the primary data only for DAG
structure and relative durations. Faults and sequenced gateway state are
injected. Every baseline runs on the same machine, worker capacity, jobs,
fallback and verification, not on public infrastructure. The experiment
measures local CPU- and latency trade-offs, not real cluster throughput,
money saved, end-user delays, or external reliability.

```sh
python -m unittest discover -s tests -v
# Populate pinned WfInstances under ../wf-data if first run:
python -m research.replay ../wf-data --download --split evaluation --jobs 4
python -m research.worker_bench ../wf-data --split evaluation --output ../worker-results.json
```

The monotone model fits some gateway-admission restrictions that are stable
within one episode. It **does not** make a still-running process safe from
a future node failure, authorize an arbitrary retry or treat any recent
success as permission to waive the cap. A mid-execution failure, recovery
followed by re-failure, uncontrolled start ordering or a false success
can invalidate the evidence inference. Do not enable early credit for those
regimes. A later contradictory report is detectable in the prototype
but cannot retroactively undo already admitted work.

## Novelty boundaries and target venue

- **Do not claim invention of reservations or concurrent speculation.**
  [Hopper (Ren et al.)](https://www.microsoft.com/en-us/research/publication/speculation-aware-cluster-scheduling/)
  jointly schedules original and duplicate copies rather than metering one
  latent failed-admission suffix. [Incremental inference admission](https://datatracker.ietf.org/doc/html/draft-das-incremental-ai-inference-admission-00)
  and [uncertain-completion exposure](https://datatracker.ietf.org/doc/html/draft-das-ai-inference-exposure-settlement-00)
  already distinguish unsettled resource reservations from occupancy. These
  are Internet-Draft proposals, not RFCs. Their reservations concern total
  unsettled consumption, which this study cannot and does not refund.
- **Do not claim a novel streaming watermark.**
  [Akidau et al.'s Dataflow Model](https://research.google/pubs/the-dataflow-model-a-practical-approach-to-balancing-correctness-latency-and-cost-in-massive-scale-unbounded-out-of-order-data-processing/)
  formalizes progress despite out-of-order events. The specific result here
  is a tight weighted worst-case amount of *failed admission* conditioned
  on a confirmed success prefix, while actual workers remain booked.
- **Do not claim a new DAG or recovery scheduler in general.**
  [Zhu et al.'s FASTER](https://doi.org/10.1109/TPDS.2016.2543731) already
  schedules primary/backup copies with deadlines. [Devaraj, Nair and
  Moulik's DARCS](https://www.sciencedirect.com/science/article/pii/S1383762126003371)
  accounts for correlated agent-DAG failures in placement and reliability.
  Here placement is fixed and the question is the amount of unknown
  failed work allowed before feedback. These results complement the prior
  [AutoRevenue overlap review](NOVELTY.md); they do not prove priority.
- **Journal fit.** [The Journal of Supercomputing](https://link.springer.com/journal/11227/aims-and-scope)
  remains the design target, with a more precise systems question than
  measuring agency revenue. Before submission validate against recorded
  gateway telemetry, multiple hosts with relevant incident semantics,
  independent theory review, broader DAG slices and existing production
  policies. Fixed local CPU kernels cannot establish those claims.

The separate [release-ceiling audit](RELEASE_CEILING.md) tests a lazy implementation
and evaluates whether a credit-only policy can move the virtual P95 at all.

## Locked worker results (17 December 2026)

Four local Python processes on one x86-64 cloud host, 12 held-out workflow
families, 72 layout blocks, five conditions, nine policies, 3,240 runs.
Reported total CPU is timed worker-attempt CPU plus controller process CPU.
Worker-side IPC outside the attempt timer and one-time pool warmup/planning
are excluded. Elapsed time includes IPC, scheduling, and report delays.
Three breadth-first prefixes have only independent tasks; no graph family
was silently removed.

### Focal comparison: watermark versus matched rolling cap without credit

| Scenario | P95 before → after (ms) | Total CPU before → after (s) |
|---|---:|---:|
| All | 140.0 → 143.6 (+2.6%) | 57.02 → 57.67 (+1.1%) |
| Healthy | 130.2 → 126.9 (−2.6%) | 9.47 → 9.49 |
| Short failure report delay | 149.9 → 127.1 (−15.2%) | 12.30 → 12.37 |
| Long failure report delay | 122.1 → 134.9 (+10.5%) | 11.91 → 12.11 |
| Delayed fault onset | 142.5 → 149.6 (+5.0%) | 11.73 → 11.98 |
| Delayed onset + deliberately reordered reports | 158.8 → 181.5 (+14.3%) | 11.61 → 11.70 |

All-condition family/layout bootstrap 95% descriptive intervals:
P95 **[−8.4%, +9.2%]**, CPU **[−0.9%, +3.4%]**. On the prespecified
reordered-report slice P95 interval is [−14.7%, +25.9%]. The large
individual-condition differences should not be called stable gains.

No exposure invariant violations in any of the five capped policies.
Under the focal policy, the maximum observed failed work in one run was
4,037 hash iterations against that run's booked cap; the matched rolling
cap observed 4,014, eager observed 8,424, current incident envelope 8,424,
and single-flight-until-first-success 10,352. The last three policies have
no continuing hard exposure cap; their speed is not directly fungible with
the bounded result. There were 1,385 actual early risk releases in the
focal policy. The deadline guard used more CPU and did not reliably meet
its nominal horizon: focal credit-only overran 293/360 declared estimates,
and watermark plus deadline-constrained wave overran 336/360. The local
model's duration bounds are not production deadlines. Under the conditional
wave, P95 was 131.9 versus 142.4 ms for the same wave without credit, but
CPU 67.83 versus 67.73 seconds; this secondary comparison was not the gate.

### Bounded positive check, separate from the gate

```sh
python -m research.watermark_demo --pairs 40
```

A hand-built 11-task DAG contains an older slow report, a newer fast
witness, and a chain that is otherwise budget-blocked. Same two processes
and 3,300 booked rounds for both policies. Over 40 paired runs per regime,
late-onset P95 fell **100.9 → 56.9 ms (−43.6%)** with CPU **1.645 →
1.652 s (+0.4%)**. Both had a maximum of 1,200 wasted rounds. Healthy P95
fell 95.1 → 56.7 ms, at CPU 1.499 → 1.565 s (+4.4%). This controlled
example verifies that the mechanism can improve the latency–risk
trade-off, not that a typical DAG will realize the gain.

### Decision

The declared gate was not met on the entire held-out panel or the planned
reordered-report slice. Retain the mathematical result and negative
benchmark. The follow-up draft is for code review as requested, not a pass
of the experiment gate. Do **not** claim an 8/10 practical advance or
reframe the hand-built check as independent confirmation. The
most useful next design input is real gateway traces with admission
sequence, reply order, per-task resource cost and the time spent stalled
because of unresolved exposure. Measure frequency before optimizing the
dispatch logic again. All 49 repository tests pass locally.
