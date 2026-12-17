# Failure-stop continuation: locked held-out study

Internal lock before opening PSPLIB benchmark outcomes (17 December 2026).
This is not an external preregistration, nor a refinement of the already
reported fixed-worker or nominal/minimax benchmark. The old evidence stays.

## Development gate and variant selection

Use only Seismology, RASflow and four generated shapes for development.
Pilot A introduced bounded prefixes and max/sum booking. Pilot B added
affinity-aware lookahead and an independent short early report advanced
only within nominal head slack; all policies received the same one-free-
worker fast matcher and CPU affinity. Pilot C also lets a survivor yield
an unfinished continuation at a verified task boundary after a confirmed
fault. Non-preemptible work is never cut off. Pilot C's tracked candidate
is paced_max; fixed_max and guard_max are reported as component
ablations, not cherry-picked replacements after the evaluation.

The practical development gate was at least 5% lower worst-fault P95
versus both independently feasible alternatives (single, paced_sum),
at most +3% timed CPU and no >5% healthy P95 slowdown. Pilot C cleared
the point gate: 146.07 ms vs 163.16/163.32 ms, plus lower CPU and healthy
P95. Pilots A/B and cases where candidate lost remain reported. No
PSPLIB timing was examined at development time.

## Sealed comparison

- Use the [pinned PSPLIB J30 archive and 12 distinct parameter groups](continuation_manifest.json).
  Select instance 7 in groups 3, 7, ... 47 before timing. Drop the two
  zero-duration dummy jobs, retain all real precedence and duration weights.
  Project durations serve only to scale benign synthetic CPU jobs.
  There is no execution of external workflow code, data, or production traffic.
- Four persistent CPU processes, two logical fault domains. Use disjoint
  CPU affinity if available and report it. Layouts 75–80, with balanced
  task scales 24/52/100% of normalized task weights and two capped-budget
  settings. Test healthy, both initial failures and both later failures.
  The late fault onset is 5–8 ms after workflow launch and failure-report
  latency is 2.5 ms (initial) or 6 ms (late). Domain at admission is
  decided by the synthetic worker. Use two repetitions, rotate and pair
  policy order by fixture and repetition.
- Identical exact nominal first-wave placement/rolling accounting, CPU
  processes and IPC in all arms. single admits one task at a time.
  paced_sum uses the same affinity and verified continuation eligibility
  as guard_max but charges the sum. guard_max instead books the maximum
  of a failure-stop bundle. fixed_max ablates affinity-aware truncation.
  paced_max adds slack-guarded early probes and a confirmed-fault boundary
  recall. Every variant uses the same retry priority and child verifier.
  Do not claim an effect of max booking alone from the full variant;
  compare guard_max with paced_sum to isolate that change.

## Endpoints and reporting

Primary P95 is the nearest-rank P95 of the worse of the two fault domains
within each family/layout/onset. Use the preregistered median wall time of
two repetitions for each paired cell. Disclose raw repetitions and raw
P95, every scenario, healthy P95, total CPU (worker attempts plus parent
controller), packet count, failed work and adverse points. Healthy P95
is not pooled with faults. Keep all runs, including slow OS outliers.
Planner setup, worker spawn/warm-up and worker IPC outside the timed
attempt are excluded from CPU measurement. Actual IPC is in wall time.

A robust end-to-end latency win means at least 5% primary point reduction
and a bootstrap interval below zero against both independent controls,
at most +3% CPU point increase and at most +5% healthy P95 point slowdown.
Intervals are 1,000 family/layout-block bootstrap draws, paired across
all comparable cells and preserving both domains within onset. If CPU,
frontier accounting or any narrower comparison succeeds on its own, report
it explicitly as a scoped result, not a substitute for this primary claim.
The panel is synthetic CPU with injected fault notifications. It cannot
establish production where admission failures, crash-consistency, ordering
or capability isolation differ.
