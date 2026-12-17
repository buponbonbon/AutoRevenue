# Incident envelopes for parallel workflows

**Research decision, 17 December 2026.** Target [The Journal of Supercomputing](https://link.springer.com/journal/11227/aims-and-scope)
for the algorithm and scheduling evidence, not an autonomous-agency case study.
P0's persistent shared breaker is useful but overlaps prior systems. The next
question is narrower: **which primaries can wait for a shared failure report
without finishing the workflow later, even in the failed case?** The result
below is conditional on a fixed worker order. It is a development result, not
a publication decision or a claim of precedence over all related work.

## Replay from the repository root

Python 3.10+ standard library. The optional download fetches only checksum-pinned
JSON from [WfInstances](https://github.com/wfcommons/WfInstances/tree/2ad063fa93db9e6803c34b5644ca91d175d061a4)
([dataset DOI](https://doi.org/10.5281/zenodo.12510982)). Leave raw inputs
outside Git. Omit `--download` to use an existing local checkout offline.

```sh
python -m unittest discover -s tests -p 'test_research*.py' -v
python -m research.replay ../wf-data --download --split development
python -m research.replay ../wf-data --download --split evaluation --jobs 4 --output ../replay-out --raw ../layouts.csv
python -m research.profiles ../wf-data --jobs 4
python -m research.scale
```

[Protocol](REPLAY_PROTOCOL.md) · [Input hashes](wf_manifest.json) ·
[Family results](results/incident-v1/families.csv) · [Summary](results/incident-v1/summary.json) ·
[Secondary study](results/incident-v1/profiles.json)

## What is fixed, and what is observed?

A bottom-level list schedule assigns each task to one logical slot. Add the
slot's order edges to the true dependency DAG. A task needs all dependency
outputs verified and the slot released. There is no migration, preemption,
communication overhead or duplicate execution. The primary uses a shared
capability; the isolated fallback uses the same slot. Durations are positive
integer ticks, equal to booked effort in the nominal model. Each launch,
including failed work, reserves the entire nonnegative (effort, spend, human)
vector. A failure is reported at completion, before same-tick launches; it
does not kill work already running. The fallback succeeds and uses its own
declared duration. The nominal result assumes enough resources to finish,
no invalid artifacts, exact durations and at most one persistent domain outage
from time zero. Neither compiler nor dispatcher receives the realized outage.

**Eager** launches each primary as soon as ready, switches to fallback after
a failure, and bypasses diagnosed primaries. In the healthy plan let `a_i`
be task i's start, `p_i` its primary duration, `b_i` its fallback duration,
`c_i` its domain, and `T_c = min(a_i + p_i)` in domain c. Fix one witness
attaining each minimum (ID tie-break). Only tasks with `a_i < T_c` are
exposed. A gate postpones that task until `T_c` or the **first observed
outage of any domain**, whichever comes first. Releasing a wait never bypasses
the failed-domain check. No independent probes are free or required.

## Result: the greatest safe set of waits

Among these binary wait policies, pin each healthy witness to its original
completion time. Require that the healthy makespan and **each** single-outage
makespan do not exceed the corresponding eager makespan. There is a unique
greatest feasible set by inclusion, not merely a locally maximal set.
[The compiler](envelope.py) obtains it in `O(K(V+E))` time and `O(KV+E)`
space after planning, for K domains and the augmented DAG of V tasks and E
edges. This is not global optimality over placements, unpinned witnesses,
arbitrary waits, dynamic reordering or finite-budget utility.

1. In the healthy graph propagate latest starts backwards, with the eager
   makespan as the sink bound and each witness finish pinned to its `T_c`.
   A release is feasible iff it is no later than its latest start. All eligible
   releases fit together: earliest finishes are maxima of release times plus
   path lengths, not sums of the separate holds.
2. For fault f, first detection stays at `T_f`: until then execution matches
   the healthy schedule, and the witness is pinned. A held task has release
   `min(T_c, T_f)`. On the eager trace task length is `p_i` outside f and
   `b_i + p_i · 1[a_i < T_f]` inside f. A longest-path pass gives that
   scenario's eager makespan `D_f`.
3. For each f initialize latest finish bounds `L_if = D_f`. Scan vertices
   in reverse topological order. Admit a nominally eligible wait iff, for
   every f, `min(T_c, T_f) + (b_i if c_i = f else p_i) <= L_if`. Pass
   `L_if - length_i(f)` to each predecessor by minimum. Use eager length,
   **except** an admitted task in f only needs its fallback. This credit for
   an avoided downstream attempt can make an additional upstream wait safe.
4. **Why sufficient.** For any choice of waits preserving the witnesses,
   the lengths used above upper-bound actual lengths: an ungated exposed task
   may also avoid an attempt by arriving late. An unexposed task cannot launch
   before diagnosis, because the pre-diagnosis prefix matches a delayed
   healthy schedule. The backwards tests enforce every release-to-sink bound;
   paths starting at zero fit because no length exceeds its eager counterpart.
   Every input still verifies. The only removed launches are failed primaries,
   so no resource dimension increases.
5. **Why greatest.** Close any feasible set by adding every originally exposed
   task whose healthy start already reaches its report time. This changes no
   run: before detection all scenarios share the healthy prefix and after it
   all holds have expired. For a closed set the scenario lengths are exact.
   In reverse order assume the compiler already includes its successor waits.
   The compiler's successor tails can only be shorter, so its latest-finish
   bounds are at least as permissive. Every wait in the closed set must pass
   the compiler's test. Induction proves inclusion. Applying closure to the
   compiler's own feasible set also proves its predicted failed effort exact.

Two five-task [counterexamples](../tests/test_research_envelope.py) matter.
Nominal slack alone can turn a 22-tick incident into 24 despite no healthy
overrun. Conversely, refusing credit for a saved descendant can need two
failed launches instead of one. CI enumerates all admissible wait subsets
on 100 small generated DAGs and compares their feasible union to the compiler.

## What the locked evaluation shows

12 distinct evaluation applications, one recorded DAG each (67–310 tasks).
The data supply dependencies and elapsed times, **not** observed incidents.
Domain placement, outage, fallback, resource charges and string verifiers
are simulated. In 1,152 layouts, replay every single-domain incident (3,456)
and a healthy execution. Average per-layout ratios equally within and then
across families. Bootstrap whole families, not seeds.

| Policy vs eager sharing | Failed effort avoided | Total effort avoided | Slower healthy / 1,152 | Slower single / 3,456 |
|---|---:|---:|---:|---:|
| One witness before same-domain followers | 75.30% | 4.58% | 1,044 | 1,162 |
| Nominal pinned slack | 24.44% | 1.01% | 0 | 0 |
| Conservative incident limits | 24.40% | 1.01% | 0 | 0 |
| Incident envelope | 24.44% | 1.01% | 0 | 0 |

- **24.44% of failed work**, family bootstrap interval 11.19–38.83%, is
  **not** a 24% speedup. Total effort fell by 1.01% on average. The mean
  incident makespan ratio was 0.99254. All 12 family means improved, but
  only 696/1,152 layouts strictly reduced waste. At 4/16/32 slots the
  reductions were 11.33/29.90/32.10%. With a 1.5× fallback: 24.11%.
- The main table **ties the pinned ablation**. Only 10 layouts beat the
  conservative rule on failed work. The argument for the full sweep is its
  guarantee and counterexamples, not a large incremental average benefit.
  Single-flight can be preferable if slowdowns are tolerable.
- Sensitivity matters. Dropping both traces with zero durations gives 17.09%.
  Exploratory pooling by raw ticks rather than equal weighting gives only
  5.04% less failed and 0.30% less total work. Grouping by recorded machine
  instead of hashed domains gives 7.67% less failed work across nine eligible
  families, with three ties. These are still hypothetical machine outages.
- Under the separate fixed budget and deadline, verified task fraction rose
  from 82.96% to 84.17% (+1.21 percentage points): 693 incident wins, 23
  losses, 2,740 ties. Do not infer pointwise dominance or revenue.
- With two failed domains, 46/1,152 runs slowed down; with unseen independent
  timing perturbations, 43/1,152 did. Worst ratios: 1.054 and 1.072.
- Diagnostic median compiler time (five measured calls after one warm-up,
  Python 3.12.16 x86-64, 32 logical slots) rose from 3.9 ms at 512 tasks to
  342 ms at 32,768 for K=4, and 15.1 ms to 1.27 s for K=16. Synthetic layers,
  single-process compiler only; excludes ordering, verification and repair.

## Follow-up: finite-profile repair, separate from the locked study

[Repair](frontier.py) takes a **declared** set of stress profiles, not the
realized deployment outcome. It starts with nominal gates and seeks a subset
maximizing the sum of explicitly retained primary efforts, a proxy, subject
to no worse time, output coverage or resource use in every profile. Always
recheck healthy and single-failure traces: deleting a descendant gate can
invalidate an ancestor. The empty set is always safe.

A violated replay supplies a **local conflict**: gates where first dispatch
was strictly later than the last predecessor finish (or zero for a source).
Within this search node, deleting only nonbinding gates cannot change the
trace. At a first divergent launch the deleted gate would have had to delay
dispatch, contradicting nonbinding status. Branch on removing each binding
gate; do not reuse the conflict unconditionally outside this subtree. Keep
other branches ordered by retained weight after an initial descent. At the
state cap return the best validated incumbent and largest outstanding bound.
Worst case is exponential. Equality certifies the **finite-panel objective**
only. CI checks the search against full subset enumeration on small cases.

[Secondary experiment](profiles.py): same 12 families, new seeds 16–23, 576
layouts. Screen all pairs of failures plus 80%/120% common elapsed-time
multipliers under each single failure. The original gates violated 188 of
5,472 specified checks. Repair passed all **in-panel** checks and salvaged
nonempty waits in 103/104 rejected layouts. The 64-state cap closed the gap
in 528/576 layouts. Nominal single-incident waste savings were 24.69% before
repair, 17.09% after, and 13.09% when disabling all waits on any rejection.
On separate per-task jitter not used to select gates, slower runs fell from
38 to 23 of 576. This is not evidence of universal robustness.

## What remains before a manuscript

See [overlap review](NOVELTY.md). Obtain a second, independently selected
trace panel, measured correlated incidents and replay on actual parallel
workers. Model contention, transfer costs, report delay, transient faults and
imperfect observations; compare tuned adaptive admission against the same
budget and disclose all regressions. Have the fixed-order theorem reviewed
independently. Release versioned code and provenance, not raw customer data.
Use the journal's [current submission instructions](https://link.springer.com/journal/11227/submission-guidelines)
for the eventual source and PDF. No submission or acceptance is implied.
