# Prospective audit and lazy-credit comparison

Locked 17 December 2026 after observing only v2 outcomes and public input
metadata. This is a distinct experiment; it does not replace the archived
v2 negative result.

- Development uses Seismology and RASflow only. Evaluation uses [eight
  additional Nextflow-family DAGs](release_manifest.json) pinned to the same
  WfInstances revision, chosen by name and valid metadata, not outcomes.
  An ancestry-closed maximum-40 task slice chooses deeper tasks first.
  Repeated layouts are not empirical incident observations. Several source
  durations are zero and clamp to one input tick; graph times provide
  relative workload sizes only.
- Four local spawned processes; layouts 20–23; the same five exogenous
  timing/fault conditions and ordered gateway sampling as v2. Alternate
  charges capped at 3,400 and 5,200 hash rounds. Compare optimized rolling
  accounting, optimized eager frontier, lazy frontier, and v2 credit.
  No live workflow calls. Cost is timed CPU per attempt plus controller;
  measured wall includes worker IPC.
- **Virtual check:** identical event traces for eager and lazy under all
  paired event schedules, and no reference/candidate divergence on an audit
  trace without a pivotal reference admission. Count useful opportunities
  and calculate the finite-panel P95 bounds for arbitrary modifications to
  only those rows. This mathematical bound is for the virtual model, **not**
  for hostile ordering, OS timing noise or unavailable production logs.
- **Real check:** report all-condition P95 and total CPU-s for all four
  variants and paired family/layout 95% descriptive intervals; report how
  often the optimized ledgers actually scan the prefix. Separate each
  scenario. Compare lazy vs optimized rolling for the turnkey result and
  lazy vs optimized eager for accounting cost. The new measure must not
  become a replacement for the original v2 aggregate.
- Deployment gate: do not enable by default. A tighter finite-panel bound
  can rule out a proposed P95 improvement. A wide optimistic bound is
  inconclusive, not permission to enable. Require measured representative
  event data to make a deployment decision. The study has no instance source
  that supplies real gateway failures or ordered success telemetry.

After recording the CPU study, an analytic sensitivity calculation tightened
the virtual lower bound by preserving the shared, in-flight common prefix.
This used only replay metadata and verified the original rolling traces;
it did not change any policy or rerun or remove a wall-clock row.
