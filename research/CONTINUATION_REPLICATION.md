# Independent late-outage CPU replication (locked after J30, before J60)

This confirms a specific secondary J30 finding, not a second try at the
failed J30 primary P95 test. The J30 main outcome and its negative cases
stay unchanged. Under the two late-onset conditions, guard_max used
22.589 s vs 23.623 s for paced_sum and its paired interval was
[−8.9%, −0.7%]. Both variants have identical affinity-aware continuation
and verification; only booked failed-work charge is different. The
focal full J30 controller also reduced late-case CPU against paced_sum
but had different early-probe and recall decisions, so it is not the
replication target.

- Twelve previously unmeasured official PSPLIB J60 instances. Pick
  instance 9 in parameter groups 2, 6, ... 46, with pinned archive and
  entry SHA-256. Use all 60 real jobs, both late domains, and healthy.
  Keep the same varied scaling and alternating exposure caps, layouts
  90–95, two repetitions, four spawned local process workers.
- Primary contrast: guard_max versus paced_sum **total timed CPU over
  both late-domain cases** for each family/layout. Require a reduction
  of at least 3% and a paired descriptive 95% interval entirely below
  zero for the measured CPU finding to replicate. Preserve the matched
  singleton baseline as context, not as the only comparison.
- Also disclose healthy P95, P95 of worse late domain, packet count,
  worker and controller CPU, failed work, nonverification, cap violations
  and raw repetitions. Do not claim a general workflow win if P95 is worse
  or inconclusive. No route/state/model tuning after seeing the J60 output.
- Use 1,500 paired family/layout-cluster bootstrap draws (seed 2879)
  and medians of the two repeats for latency. CPU sums include both
  attempts. Results transfer at most between these selected project-graph
  panels with injected faults and real local CPU, not to production.
