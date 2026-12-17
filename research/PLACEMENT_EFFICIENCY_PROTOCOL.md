# Auxiliary exact-pruning check

Declared while the primary CPU trial was still running, before inspecting
its results. This does not tune or replace the locked placement protocol.

- Compare exhaustive and lower-bound-pruned minimax matchers on 400
  seeded snapshots containing all-free and partially occupied waves.
  Record equality of the full chosen plan and score, exact recovery
  evaluations, and process CPU time of five counterbalanced batches.
- Pruning uses only a bound preceding failure outcome: ignore contention
  among retries, but keep release times, surviving worker availability
  and critical tails. Do not prune a candidate tied on the retained bound
  where later tie breakers may change the exact answer.
- Separately check 120 real worker runs on RNaseq, Sarek, Lane and Mixed
  with new layouts 46–47 and the same five conditions. Compare exact mean,
  exact minimax and pruned minimax; report controller and total CPU, P95
  and all rows. This small CPU run is descriptive, not a new primary
  endpoint or a general end-to-end superiority claim.
