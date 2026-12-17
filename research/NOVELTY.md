# Novelty audit: shared failures and parallel dispatch

**17 December 2026 · Targeted primary-source review, not an exhaustive systematic
review or guarantee of novelty.** Search axes: correlated failure domains,
fault-tolerant scientific DAGs, primary/backup slack, precedence posting, temporal
networks under uncertainty, robust scheduling and conflict-based repair.
The review distinguishes related *decisions*, not just keywords. The controls
in this repository isolate mechanisms; they are not reimplementations of
the complete systems below.

| Closest work | Overlap to concede | Distinction to test / reviewer challenge |
|---|---|---|
| [Resilience4j circuit breaker](https://resilience4j.readme.io/docs/circuitbreaker) | Sharing failures, rejection, and restricted trial calls are established. | Why not allow only one call? Single-flight saves more failed effort here but often increases the makespan. The target is the set of waits satisfying all incident deadlines, not breaker design. |
| [DieHard](https://research.google/pubs/diehard-reliable-scheduling-to-survive-correlated-failures-in-cloud-data-centers/) | Shared failure sources and reliability-aware scheduling predate this project. | Replica count and placement for reliability differ from withholding primaries before information arrives on a fixed order. No new correlation model is claimed. |
| [Zhu et al., FASTER](https://faculty.cc.gatech.edu/~lingliu/papers/2016/FaultTolerantWorkflow.pdf) | Real-time workflow dependencies, primary/backup overlap, single-host faults, and timing analysis. | This model does not provision or place backups. Its contribution would be the greatest safe pre-feedback waits relative to an eager comparator. Restrict any claim to its simpler failure and resource assumptions. |
| [Lombardi, Milano and Benini](https://cris.unibo.it/handle/11585/108917) | Offline/online precedence posting, timing guarantees and deliberate idle time already exist. | The distinction is the endogenous removal of a failed launch from a successor's critical tail. Check if a known dominance result already subsumes the reverse sweep. |
| [Conditional temporal networks with uncertainty and decisions](https://doi.org/10.4230/LIPIcs.TIME.2017.23) | Conditional constraints and execution following observations are general prior art. | Expressiveness is not novelty. Show the restricted fixed-witness problem admits a greatest feasible set in one reverse decision sweep, not a new general controllability algorithm. |
| [DARCS](https://www.sciencedirect.com/science/article/pii/S1383762126003371) | Deadline, reliability, correlated shocks and repair in agentic workflow scheduling. | Its admission and reassignment decisions differ from fixed worker order and per-incident non-regression. A generic claim about reliable agent DAGs would be too broad. |
| [Recoverable robust scheduling](https://doi.org/10.1007/s10951-024-00828-7) | Planning with bounded recourse after uncertainty resolves. | No permutation swaps: only pre-observation waits and immediate route bypass. No general robust optimum. |
| [Reiter](https://doi.org/10.1016/0004-3702(87)90062-2) and [temporal conflicts](https://ijcai.org/proceedings/2005/153) | Conflict search and hitting-set ideas are established. | A trace-derived binding gate conflict is local to descendants of a search node. Its soundness and finite-profile trade-off, not branching itself, are the relevant claims. |
| [Beránek et al., The Journal of Supercomputing](https://doi.org/10.1007/s11227-022-04438-y) | Reproducible simulation of scheduling and sensitivity to implementation assumptions. | Controls for observation delay, transfer costs and imperfect duration estimates are needed before deployment claims. The observed timing regressions are a warning. |

**Decision.** P0 alone is not a strong algorithmic novelty claim. The strongest
candidate now is the fixed-order, pinned-witness theorem and its exact
counterfactual successor credit. The full rule tied nominal slack in the
main panel, so a paper must foreground the guarantee, limits and the
[measured trade-off](INCIDENT_ENVELOPES.md), not claim general superiority.
If the theorem reduces directly to a known result, pivot to an empirical study
of where incident guarantees fail, only after independent replication.
