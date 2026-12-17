# Placement experiment: internal preregistration

Locked on 17 December 2026 before opening any evaluation timing results.
This is not a third-party registration. Seismology and RASflow were used
for initial implementation/pilot only; no pilot outcome is pooled below.
Previous fixed-order studies remain unchanged.

## Paired input and executable

- Four dedicated local CPU processes, two simulated capability domains.
  Five new pinned WfInstances workflow families not used in any prior
  timing panel, plus five separately labeled deterministic synthetic DAG
  shapes. Use ancestry-closed slices of at most 36 tasks. Zero trace
  durations clamp to one tick. Trace times scale only the synthetic CPU
  demand; no historical fault truth or workflow code is executed.
- Six layouts (40–45). Vary task affinity and domain speed by the declared
  three-factor setting in the executable. Alternate cap 7,400/9,600
  upper-bound hash rounds. Everybody receives the same declared matrix,
  readiness, nonpreemption, fallback and rolling exposure rule.
- Cross five cases for every family/layout: healthy, each domain failed
  from the start, and each domain failed at the matched 10–13 ms delayed
  onset. Inject 9.5/17 ms of report latency in initial/late fixtures. Every
  first fault is revealed only by returning the job's verified outcome;
  the online placement policy does not receive the latent fault. Report
  timestamp ordering is outside any claimed hard wall-clock guarantee.
- Compare exact bounded-wave nominal critical-tail matching, a balanced
  exposure baseline within the same healthy guard, exact mean-objective
  completion matching under the same guarded candidates, and minimax
  recovery-aware matching. The matched mean baseline models the same
  fault scenarios with equal conditional weight and half the score weight
  on healthy operation. None is represented as a complete reimplementation
  of HEFT, DARCS, or an unconstrained production executor.
- Permute policy order deterministically per case and pair by
  family/layout/case. Measure real P95 wall time and total timed CPU
  (worker attempt CPU plus controller, not setup or worker IPC outside
  the job timer). Keep all latency samples regardless of host interruptions.

## Primary and secondary results

The primary latency endpoint is P95 of the **per-block maximum wall time**
over the two possible failed domains, using separately the initial and
delayed onset and then pooling those two block-level maxima. This directly
challenges the minimax policy against the exact matched mean baseline.
For this endpoint, CPU is the sum across the actual paired domain trials,
not the CPU of a fitted maximum. Secondary results: all-run P95 and CPU,
healthy P95, failed work, each source slice and each failure-time regime.
Require a 5% primary P95 point reduction and at most 3% CPU increase to
call the point estimate practically favorable; require a paired latency
interval excluding zero for a robust positive claim. To say "beat all
matched baselines", these checks must hold against each. Report any case
where nominal/mean/spread wins. A favorable modeled wave score cannot
substitute for the real endpoint.

1,500 descriptive bootstrap draws resample entire workflow families and
within-family layout blocks, paired across policies and preserving cases
within each layout. The panel is selected and small; these intervals are
not random-sample claims about all production DAGs. No result is filtered
by an unreported convenience threshold or used to tune the locked policy.
