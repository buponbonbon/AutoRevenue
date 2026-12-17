# Measure the ceiling before enabling speculative credit

The [ordered evidence extension](ORDERED_EVIDENCE.md) admitted a hidden
onset and arbitrary report order, but its locked worker study did not
show a practical latency win. This follow-up preserves that result.
It asks whether a credit-only policy can move the tail of a given
trace panel and does not change production defaults.

## Audit the first admission that credit can change

Let C be total unfinished primary charge, E be the charge of unfinished
IDs above the largest confirmed-success ID, q be the next primary
charge, and B be the domain cap. First check readiness, worker capacity
and domain state. A decision can first differ only if:

    E + q <= B < C + q .

If C + q <= B, both admit; if E + q > B, neither admits. Log this
condition on the **reference** rolling schedule using only already
confirmed replies. Under a common exogenous event model, all decisions
before the first such observation and all reports they caused are
identical. Induct on completions and decisions: a reference trace
without a pivotal admission is unchanged. This does not cover direct
controller overhead, clock noise, cancellation, changed worker placement,
or data-dependent actions outside the modeled policy class.

## Bound the best possible P95

For n traces retain the virtual completion time of each unchanged
trace. Replace each pivotal time with zero. The r-th order statistic
(r = ceil(0.95 n)) is the sharp optimistic lower bound if those
changed times may be anywhere in the nonnegative range. Replace
them with infinity for the matching upper bound. These are finite-panel
identification bounds, not confidence intervals. High prevalence of
pivotal decisions need not imply an improvable tail.

For a stronger floor, freeze the admitted prefix at each first pivotal
timestamp. Already-running replies and their unavoidable work cannot
finish earlier. Each untouched task may optimistically choose its
quicker route, ignore outages and omit future report delay. Keep the
logical and worker-order edges. The longest path in this relaxed suffix
is a lower bound for any credit-only policy that verifies the whole
DAG and shares this prefix. P95 over these per-row floors plus exact
unaffected spans is a lower bound on candidate P95. It need not be
attainable; it does not bound policies that cancel work, change worker
placement or intentionally diverge before a credit-only admission.

## Defer exact credit until needed

The lazy ledger reclaims through an older confirmed watermark, so
cached outstanding charge overestimates exact exposure. When a
candidate fits the cache, both lazy and eager safely admit. When
it does not fit, refresh through the newest confirmed success and
retest. This gives identical decisions to eager under the same event
sequence. Pending IDs are inserted once and removed on a reply or
prefix advance, giving amortized constant frontier work per ID with
memory proportional to unresolved operations. Earlier credit never
refunds occupied slots or work already charged.

## Prospective results

[Protocol](RELEASE_PROTOCOL.md) · [Manifest](release_manifest.json) ·
[Raw worker observations](results/ordered-evidence-v3/worker.csv) ·
[Summary and virtual audit](results/ordered-evidence-v3/summary.json) ·
[Prefix-preserving ceiling](results/ordered-evidence-v3/ceiling.json)

- Eight additional Nextflow workflow families, 160 settings and **640
  actual worker runs** on four local processes. Job CPU work, feedback
  delay and admission faults were simulated. No production gateway or
  commercial workflow ran.
- Lazy made **538** frontier updates, versus **3,045** for optimized
  eager (−82.3%), without an exposure-cap violation. This is not an
  82% CPU or latency reduction.
- Against optimized rolling at the same cap, real P95 was **164.1 →
  167.2 ms**, measured CPU **25.37 → 24.82 s**. Paired descriptive
  intervals: P95 [−18.7%, +16.1%], CPU [−4.6%, +0.3%]. Optimized eager
  recorded 161.1 ms and 24.91 s; its paired contrast with lazy was also
  inconclusive. CPU includes timed worker attempts and controller;
  excludes warmup and worker IPC outside the attempt timer.
- All 160 virtual lazy/eager event traces were identical. The rolling
  audit identified **75/160** pivotal traces. Credit decreased makespan
  on 53, increased it on three and tied on 19. The other 85 preserved
  the complete event trace, not just the makespan.
- Virtual P95 stayed **153.51 ms**. Replacing even all 75 pivotal spans
  by zero yields **148.11 ms** (optimistic gain 3.52%). Preserving their
  common prefixes raises the floor to **149.47 ms** (optimistic gain
  **2.63%**). A 5% P95 improvement is therefore impossible on this modeled
  panel in this policy class, not in all systems or production.

## Prior work, limits and next decision

[Laroche et al., SPIBB](https://proceedings.mlr.press/v97/laroche19a.html)
already use baseline policies under uncertainty. The result here is
admission equivalence, not RL or a statistical safety promise.
[Curtsinger and Berger, Coz](https://www.usenix.org/conference/atc16/technical-sessions/presentation/curtsinger)
study bottlenecks through virtual speedups. This audit instead proves the
support of one specific policy change and uses it to bound a quantile.
The generic order statistic is elementary, not new. The proposed
workflow contribution is the admission witness, common-prefix floor
and exact lazy accounting. See the [prior review on reservations and
watermarks](ORDERED_EVIDENCE.md) for accounting overlaps.

Keep the method disabled by default. The next evidence needed is real
gateway admission IDs, verified outcome types, charges, reply order and
actual capacity-induced stalls. Revalidate onset semantics there before
testing production policies. [The Journal of Supercomputing](https://link.springer.com/journal/11227/aims-and-scope)
remains the target, but the benchmark does not prove submission readiness.

```sh
python -m unittest discover -s tests -v
python -m research.release_study ../wf-data --download --split evaluation --output ../release-run.json
python -m research.release_ceiling ../wf-data research/results/ordered-evidence-v3/summary.json
```
