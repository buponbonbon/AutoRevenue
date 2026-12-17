# Incident-envelope replay protocol v1 (2026-12-17)

Internal analysis lock, **not** a third-party preregistration. Set after inspecting
graph sizes, dependency consistency, reported durations, machine availability and
hashes, before evaluating outcomes on the 12 evaluation families. Development:
Seismology and RASflow, hand cases and generated DAGs. The two development
families never enter the primary estimate. The seven P0 fixtures remain separate.

- One fixed execution per family in [the manifest](wf_manifest.json), pinned by
  WfInstances commit and SHA-256. Use only the DAG and recorded durations for the
  primary experiment. Round seconds to nearest millisecond, minimum one tick.
  Two Nextflow traces report zero durations; also report the mean excluding both.
  These are replay inputs, not independent observations of failures.
- Fixed bottom-level list order. Cross 4, 16 and 32 parallel slots, 2 and 4
  synthetic shared domains, and seeds 0 through 15. Hash each task ID with
  its seed to allocate domains. Replay the healthy case and each single
  persistent domain outage, **not** a sampled or estimated outage distribution.
  Primary and isolated backup use the same duration, a unit value per verified
  task and zero spend/human cost. No concurrency fee or communication delays.
- The primary endpoint is the fraction of **failed primary effort avoided**
  against the eager shared breaker. Sum failed effort across single incidents
  within each fixed layout before taking the ratio; average layouts equally
  within a family, then average families equally. This measures wasted work,
  not percent speedup, actual energy, or the P0 verified-value hypothesis.
  Report total effort separately. Conditional on an incident, not fleet-wide.
- Practical development gate: at least 5% macro reduction, strict improvement
  in at least six evaluation families, no full-replay time or spend regression
  on any healthy/single case, identical verified outputs, and agreement with
  enumeration on generated small cases. This is a **PR gate only**.
- Controls: local fallback without sharing; eager sharing; one actual witness
  per domain before others (single-flight); nominal pinned slack alone;
  conservative scenario slack with no avoided descendant credit; full envelope.
  Count healthy and incident overruns against eager, including ties as ties.
  Report any negligible incremental gains of exact over conservative waits.
- Secondary endpoint from the original track: verified fraction under a hard
  effort budget of 100% of nominal work, with a completion deadline of 110%
  of nominal makespan. Compare envelope to eager on the same single incidents.
  Report losses as well as wins. No claim of bounded-value dominance.
- Stress outside the theorem: paired outages of domains 0 and 1; deterministic
  independently perturbed elapsed times in [80%,120%] of declared times with
  one failed domain (0); count slower replays. Charges remain at booking cost.
  Also replay 1.5x backup latency for a separate in-model sensitivity.
- Report a deterministic percentile interval from 10,000 bootstrap draws of
  entire family means with replacement, seed 71623. This interval describes
  heterogeneity of this selected panel, not a population-level guarantee.
  The seeds, widths, placements and incidents are repeated measures.
- All replays run locally with no external side effects. Never use business
  records, raw traces in Git, stored authentication, or observed order values.

