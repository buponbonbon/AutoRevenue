# Fail-stop continuation with maximum-charge exposure

This is an offline scheduling study. The [worker-placement study](WORKER_PLACEMENT.md)
changed which workers execute a ready wave but did not beat the fastest
whole-DAG control. [The old fixed-order ceiling](RELEASE_CEILING.md)
did not apply to local continuation. Here a worker may keep up to three
tasks together, checking predecessors locally and returning a verified
prefix. No production defaults are changed.

## A tighter reservation for a different action

For a packet B of tasks and worker w let q(i,w) upper-bound the work that
task i can spend before reporting failure. Require that a packet executes
its tasks in order and terminates after the first recognized failed
attempt. A valid packet may report a successful prefix and at most one
failure, or yield without failure and report a verified prefix. The
remainder was not attempted. Results and charges are validated before
the coordinator releases the packet and verifies DAG edges.

**One-packet result.** Failure work in a packet is at most
max(i in B) q(i,w), since only one attempt can fail. This is sharp in
the information model where all predecessors can succeed, the largest
task can be the first to fail, and it may spend its full charge. The sum
bounds all booked work but is unnecessarily pessimistic for *failed*
work under the stop contract. This is not a refund of CPU already used,
a billing claim, or permission to execute an unverified successor.

**Episode result.** Sum those maximums over unsettled packets in a domain,
and never exceed B_cap. Just before the first acknowledged failure in an
episode, every packet that can contribute a failed attempt is unsettled
or not yet admitted; any already settled packet had no failure. Remove
the domain from new admissions as soon as that failure is acknowledged.
The old packets, including delayed replies, can then spend at most their
currently reserved failed charges in total. This proof does not need
the *order* of verified replies or a one-time successful call to certify
health. It still requires recognized failures, faithful stop behavior,
bounded attempts and no silent timeout refunds. The replay injects one
permanent outage at admission; it does not measure those assumptions
on production hardware.

Feasibility can improve strictly. With m equivalent workers, equal
size-k packets each containing k equal q-charge tasks, and free cap B,
maximum-charge booking permits up to min(m, floor(B/q)) packets,
versus min(m, floor(B/(kq))) with sum booking, subject to ready tasks.
For k=2 and B=2q, two workers can start both available packets instead
of one. This is a resource/decision result, not a universal makespan claim.

## Preserve correctness and recovery capacity

1. All variants start with the same exact nominal first-wave matching.
   A single-free-worker fast path is oracle-checked against general
   enumeration. The variant then extends the matching by a short
   exclusive chain or an already-ready leaf with no exposed consumers.
   A child cannot be hidden behind an external fanout or missing input.
2. The paced variants reject a proposed local route if its estimated
   completion exceeds the earliest projected alternative by more
   than one calibrated IPC cost. Verified work during the packet is
   not remotely visible until its report. If a nominal head leaves
   sufficient slack, the focal variant can move an independent short
   leaf ahead of it in one cold domain slot as an early report.
3. After confirmed failure, the focal variant asks one survivor
   already executing a longer packet to return at its next task
   boundary. It does not cancel the running task. A flag arriving
   just after the check may allow the task whose admission was
   already in progress, but not further tasks after the next check.
   The resulting prefix is verified normally and unstarted tasks
   may be reassigned. The timing benefit depends on the return path
   and actual OS scheduling; it is not a hard wall-clock bound.

Research conditions: no crashed worker process pretending to return
a complete packet, no recovered prefix that requires a lost local
state, and no untrusted artifacts. Production would need durable
prefix receipts, versioned input verification and explicit failure
classification. The result for admission failure is not a guarantee
for a killed process, an unknown result, or all domains being down.

## Closest prior work

[Dask task fusion](https://docs.dask.org/en/stable/optimize.html) already
reduces large per-task scheduling overhead by coarsening graphs.
[Chen, Ferreira da Silva, Deelman and Fahringer](https://doi.org/10.1109/TCC.2015.2427200)
already model task-clustering failure tradeoffs and propose selective,
dynamic and vertical reclustering. Task clustering, preserving successful
work and knowing that granularity affects runtime are not new claims.
The narrower contribution is a tight **pre-feedback failed-work** charge
for first-failure-stop local continuations, with a shared-cap feasibility
comparison and a separate survivor-recall control. This is distinct from
making end-to-end guarantees about total unsettled consumption. See also
[uncertain reserve-and-settle accounting](https://datatracker.ietf.org/doc/html/draft-das-ai-inference-exposure-settlement-00),
an Internet-Draft proposal, and the earlier [ordered-evidence audit](ORDERED_EVIDENCE.md).

The independent dimensions use the [PSPLIB benchmark](https://doi.org/10.1016/S0377-2217(96)00170-1)
only for graph structures/duration weights. It supplies no real worker
faults, fault-report latencies, or deployment claims. [Beránek et al.](https://doi.org/10.1007/s11227-022-04438-y)
explain why scheduler evaluation is sensitive to environment model details;
this prototype times actual local worker processes but injects its own
faults and cannot establish cluster-level performance.

```sh
python -m unittest discover -s tests -v
python -m research.continuation_bench ../data ../continuation.json --panel evaluation --profile varied --repeats 2 --download
```

## Results: 3,600 held-out CPU runs on J30

[Lock](CONTINUATION_PROTOCOL.md) · [All data](results/continuation/j30-rows.csv.gz) · [Summary](results/continuation/j30-summary.json) · [Development, including negative pilots](results/continuation/development-summaries.json)

| Arm | Worse-domain P95, medians paired (ms) | Healthy P95 (ms) | Fault CPU (s) | All packets |
|---|---:|---:|---:|---:|
| fixed_max | 87.28 | 64.98 | 43.89 | 19,376 |
| guard_max | 100.90 | 69.61 | 44.28 | 19,568 |
| paced_max | 92.00 | 68.96 | 44.31 | 19,579 |
| paced_sum | 96.20 | 62.71 | 45.46 | 20,537 |
| single | 92.32 | 77.44 | 44.92 | 22,741 |

The focal paced_max did **not** pass the locked 5% end-to-end P95 test.
Compared with single, median-based worst-domain P95 changed -0.35%, descriptive interval [-17.33%, +8.27%]. Compared with paced_sum it changed -4.36%, interval [-18.43%, +2.10%].
Healthy P95 was also worse than paced_sum. fixed_max had a better point estimate on the primary endpoint; it was not the locked focal variant.
There were zero observed cap violations, 53 recalls and 29 worker yields.

Raw-repetition P95 (worst domain per matched repetition, healthy separately):

| Arm | Raw worse-domain (ms) | Raw healthy (ms) |
|---|---:|---:|
| fixed_max | 93.22 | 65.07 |
| guard_max | 98.27 | 71.50 |
| paced_max | 95.75 | 71.96 |
| paced_sum | 106.38 | 64.08 |
| single | 95.73 | 80.48 |

Secondary bookkeeping-only contrast on late faults: guard_max vs paced_sum CPU
22.59 versus 23.62 seconds (−4.38%; descriptive paired interval −8.94% to −0.68%).
This is a discovered secondary CPU result, not the failed J30 P95 claim.

## Independent check of the CPU finding: J60

[Replication lock](CONTINUATION_REPLICATION.md) · [All 1,296 observations](results/continuation/j60-rows.csv.gz) · [Summary](results/continuation/j60-summary.json)

| Arm | Total late-fault CPU (s) | Controller late CPU (s) | Worse late P95 (ms) | Healthy P95 (ms) | Late packets |
|---|---:|---:|---:|---:|---:|
| guard_max | 40.46 | 7.57 | 170.42 | 100.35 | 14,953 |
| paced_sum | 40.93 | 8.00 | 171.86 | 99.90 | 16,177 |
| single | 41.40 | 8.53 | 172.72 | 110.83 | 17,855 |

Matched guard_max versus paced_sum CPU change **-1.16%**; paired interval **[-2.97%, +0.64%]**.
**The predeclared CPU replication gate did not pass.**
Worse-late P95 contrast interval [-20.60%, +12.17%]; healthy P95 contrast interval [-35.32%, +11.33%].
Exploratory controller-only CPU change -5.37%, interval [-9.35%, -1.17%]; packet count change -7.57%, interval [-9.92%, -5.50%]. Neither is a substitute for the total-CPU replication endpoint.
No observed cap violations. This comparison tests booked exposure under injected admission faults on one host, not measured correlation from PSPLIB or production.
The two panels include 4,896 actual local-worker observations.

Replay J60 using the linked lock and: python -m research.continuation_replicate ../data ../continuation-j60.json --download.
