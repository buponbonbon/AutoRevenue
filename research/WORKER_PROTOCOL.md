# Ordered-evidence worker study: protocol v2

Internal analysis lock (17 December 2026). Development used the two families
already designated in wf_manifest.json. Inspect topology, durations and file
hashes; no outcomes on the v2 evaluation families were used to select these
policies. This is not external preregistration. This study is separate from the
virtual-time incident-envelope replay.

- Use the same 12 evaluation families and data hashes. Each run takes up to 36
  tasks in a deterministic topological prefix, simulates two capability domains
  and assigns fixed logical worker order. The prefix need not preserve the whole
  graph. Scale recorded durations to bounded CPU kernel iterations, with 0.75–1.50
  deterministic task jitter. Four spawned CPU processes execute jobs via IPC.
  Record process CPU time from each attempt **plus controller process CPU**, and
  monotonic elapsed time end-to-end including dispatch and evidence delays.
  Pool startup/warmup/calibration and plan construction are outside the timed
  interval, shared by all methods. Do not execute artifact code.
- Six deterministic layouts per family; task-to-domain hashing and case seed
  shared by all policies. Pair by family/layout/case, permute policy order
  deterministically within every pair block. Alternate caps at 3,400 and 5,200
  declared upper-bound hash iterations per open domain. These units are not
  CPU seconds. Charge primary iteration upper bound even if actual rounds are
  smaller. Do not discard wall-clock outliers or deadline misses.
- Every layout has five equally weighted conditions: no outage; onset at time
  zero with 1.1 ms or 6.5 ms report delay; one delayed onset at 10–13 ms with
  6.5 ms failure report delay; and the same delayed onset with an additional
  7.5 ms delay on a hash-selected third of otherwise successful reports.
  State is sampled at scheduler-to-worker gateway admission; workers reveal it
  only via the report. No network, actual uncontrolled incidents or job
  deployment. OS load and precise process scheduling remain non-deterministic.
- **Primary contrast:** evidence-credit cap versus equal-charge rolling cap
  without credit. Metrics: paired pooled P95 latency and total CPU-seconds
  across all cases; the skew condition is a prespecified mechanism slice. Report
  all conditions and any regressions. Use the eager shared breaker, one witness,
  P0 pinned and incident-envelope controls; report deadline guard and exact
  wave variants as distinct secondary policies, never pick the best post hoc.
- Resample whole families and within-family layouts with replacement using the
  same draws for both methods and preserve conditions inside each sampled layout.
  1,500 bootstrap replicates at seed 2285. Report 95% descriptive intervals for
  relative contrasts, not iid trial inferences. No publication probability.
- Decision: proceed with a development PR only if the exact exposure theorem
  passes oracle/hidden-onset tests, no exposure violations are observed, and
  either the all-condition paired comparison or the prespecified skew
  contrast yields a practically favorable result. Target >5% reduction in P95
  with at most +3% total CPU point estimate versus the matched rolling cap for
  a practical result; show the uncertainty and the all-condition result even
  if the skew contrast alone passes. If it fails, say the gain was inconclusive
  and do not classify the work as an 8/10 practical advance.
