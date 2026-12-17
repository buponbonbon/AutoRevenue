# AutoRevenue acceptance study: two fresh panels, conditional enrollment

## Frozen owner criteria

This follows merged PR #5, revision
[75efe239](https://github.com/buponbonbon/AutoRevenue/commit/75efe2393d8c13ff01246a0544cd6278c9ca21d3).
J30 and J60 are historical results, **not** the new holdout. Nothing here
changes any production path or executes a workflow payload.

**No-go rule before enrollment:** take any candidate further only if a
full development screen shows at least a 5% point improvement versus
every fixed required baseline on the same fault P95 estimator, and point
estimates within +3% for total CPU and healthy P95. A development screen
does not establish formal acceptance. Do not use either proposed holdout
to select a method, cut width, family, comparator, fault, or threshold.
If no candidate passes development, preserve every measured pilot and
keep the PR draft without opening either holdout.

**Lock before enrollment:** the accompanying JSON fixes groups, instances,
layouts, case set, comparators and seeds before holdout reading. If
development warrants enrollment, commit the exact selected implementation,
one ablation differing at the relevant feature, both official archive and
member checksums, and runnable input manifests before measuring either
panel. No result-dependent dataset substitutions, interim checks to extend
the schedule, or switching methods after measurement. The two collections
come from one PSPLIB benchmark generator at different problem sizes, not
independent external installations or fault telemetry.

## Measurement and statistical decision

- Four actual local CPU process workers and a controller, separate
  affinities if possible; same hashing work, synthetic matched transport,
  layout, jitter, admission fault, seed-based policy order and failed-work
  cap for every arm. The fault is isolated to one domain per execution;
  initial at release, otherwise pre-existing PR #5 offsets of 5–8 ms after
  release. Healthy is an explicit separate stratum.
- Reference code imported from main: exact nominal singleton `single`;
  matched sum-booking `paced_sum`; previous P95-leading `fixed_max`; and
  both main alternatives `guard_max` and `paced_max`. The private pipes,
  digest verification and clock accounting are shared by every arm. The
  historical ProcessPool numbers are not pooled with this experiment.
- Throttle/allocation scope: same task eligibility, worker count,
  heterogeneous demand and physical work ceiling. A zero posterior booking
  after a verified domain failure concerns future **failed work** under an
  at-most-one-fault assumption. It does not enlarge CPU resources or change
  the allowed realized failure damage.
- End-to-end time starts at workflow release and stops after the last
  verified output, including recovery. For each group/layout/repetition,
  take the worse of the two fault domains within each onset regime, then the
  median across repetitions. Compute nearest-rank P95 across the equally
  weighted resulting initial/late scenario samples. Also show both onset
  strata and raw-repeat P95 as diagnostics, not alternate endpoints.
- Paired 95% percentile interval: 4,000 family-cluster bootstrap draws
  stratified by panel; sample the same entire families for all policies
  and retain all layouts, cases and repetitions within them. Ratio is
  candidate divided by comparator minus one. The pooled P95 point ratio
  must be at most −5% versus **each** baseline, its interval upper bound
  must be strictly below zero, and both panels must improve versus each.
- Guardrails: pooled total CPU (worker plus controller, all arms' matched
  healthy and fault cells) and healthy end-to-end P95 both must have a
  paired interval upper bound at or below +3% versus every required
  baseline. Controller CPU, packet reduction, ablations and per-scenario
  detail cannot substitute for these measures.
- Each task must complete once with valid digests and verified
  predecessors under the declared synthetic semantics, and realized
  failed work may not exceed cap. Any unsafe/incomplete row, missing
  pair, or replay/test/CI failure is a no-go. Preserve full raw measurements,
  software revision and process-calibration data. Draft if any item is
  not fulfilled; no automatic merge.

Layout/instance selections for the two unmeasured panels are in the
[reservation](WITNESS_ACCEPTANCE_LOCK.json). The reservation is not
confirmation or evidence that either evaluation was run.
