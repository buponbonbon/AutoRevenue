"""Recoverability-aware matching of ready DAG work to free worker slots."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations, permutations, product


Pair = tuple[int, int]


@dataclass(frozen=True)
class Placement:
    """Units of time may be arbitrary but must agree throughout one snapshot."""

    duration: tuple[tuple[int, ...], ...]  # task x worker, success estimate
    tail: tuple[int, ...]  # best-route critical tail excluding the task itself
    round_charge: tuple[tuple[int, ...], ...]
    domains: tuple[int, ...]
    cap: int
    feedback: int  # modeled extra failure-report time, no oracle for actual delays


@dataclass(frozen=True)
class Wave:
    placement: tuple[Pair, ...]
    healthy: int
    incidents: tuple[int, ...]
    reserved: tuple[int, ...]


def recovery_completion(
    data: Placement, available: tuple[tuple[int, int], ...],
    failed: tuple[tuple[int, int], ...], survived: int,
) -> int:
    """Exact fixed-wave rerouting, after the modeled failed replies.

    Surviving workers have fixed availability; no future tasks enter. Every
    non-preemptive feasible recovery is a collection of per-worker orders.
    Any such orders can be linearized as an enumerated permutation.
    """
    if not failed:
        return survived
    if not available:
        raise ValueError("Every modeled failure needs an alternate worker")
    best = None
    for order in permutations(failed):
        for routing in product(range(len(available)), repeat=len(order)):
            ends = [t for _, t in available]
            loss = survived
            for (task, release), slot in zip(order, routing):
                w = available[slot][0]
                ends[slot] = max(ends[slot], release) + data.duration[task][w]
                loss = max(loss, ends[slot] + data.tail[task])
                if best is not None and loss >= best:
                    break
            else:
                best = loss if best is None else min(best, loss)
    if best is None:
        raise ArithmeticError("No modeled recovery")
    return best


def snapshot(
    data: Placement, pairs: tuple[Pair, ...], running: tuple[tuple[int, int, int], ...],
    disabled: frozenset[int], exposure: tuple[int, ...], *, scenarios: bool,
) -> Wave:
    assigned = (*running, *((i, w, data.duration[i][w]) for i, w in pairs))
    active = {w: remaining for _, w, remaining in assigned}
    healthy = max((d + data.tail[i] for i, _, d in assigned), default=0)
    used = list(exposure)
    for i, w in pairs:
        used[data.domains[w]] += data.round_charge[i][w]
    incident = []
    if scenarios:
        for d in range(len(exposure)):
            # Single persistent failure model: once one is known, no new
            # failure scenario is fitted to the remaining slots.
            if disabled:
                break
            survivors = tuple((w, active.get(w, 0)) for w, other in enumerate(data.domains) if d != other)
            queued = tuple((i, time + data.feedback) for i, w, time in assigned if data.domains[w] == d)
            tail = max((t + data.tail[i] for i, w, t in assigned if data.domains[w] != d), default=0)
            incident.append(recovery_completion(data, survivors, queued, tail))
    return Wave(pairs, healthy, tuple(incident), tuple(used))


def optimistic_recovery(
    data: Placement, pairs: tuple[Pair, ...], running: tuple[tuple[int, int, int], ...],
) -> tuple[int, ...]:
    """Ignore contention among retries, but not first report/worker availability."""
    active = (*running, *((i, w, data.duration[i][w]) for i, w in pairs))
    occupied = {w: t for _, w, t in active}
    scores = []
    for domain in sorted(set(data.domains)):
        survivors = tuple(w for w, d in enumerate(data.domains) if d != domain)
        scores.append(max((
            (t + data.tail[i] if data.domains[w] != domain else
             min(max(t + data.feedback, occupied.get(v, 0)) + data.duration[i][v]
                 for v in survivors) + data.tail[i])
            for i, w, t in active
        ), default=0))
    return tuple(scores)


def choose(
    data: Placement, ready: tuple[int, ...], free: tuple[int, ...],
    running: tuple[tuple[int, int, int], ...], disabled: frozenset[int],
    exposure: tuple[int, ...], policy: str,
) -> Wave:
    """Maximum-cardinality matching in a bounded ready prefix, same for controls.

    Robust and mean use the very same alternatives and exact scenario score.
    The latter is a strong matched baseline, not an invocation of HEFT.
    """
    if policy not in ("nominal", "spread", "mean", "robust", "pruned"):
        raise ValueError("Unknown placement policy")
    free = tuple(w for w in free if data.domains[w] not in disabled)
    if not ready or not free:
        return snapshot(data, (), running, disabled, exposure, scenarios=False)
    front = ready[:len(free) + 1]
    choice = []
    for cardinality in range(min(len(free), len(front)), 0, -1):
        # Each subset appears in one topological-priority order; enumerate
        # worker permutations without redundantly permuting the tasks.
        for subset in combinations(front, cardinality):
            for workers in permutations(free, cardinality):
                match = tuple(zip(subset, workers))
                result = snapshot(data, match, running, disabled, exposure, scenarios=False)
                if max(result.reserved) <= data.cap:
                    choice.append(result)
        if choice:
            break
    if not choice:
        # Do not let the bounded prefix strand an entirely idle dispatch.
        match = next((((i, w),) for i in ready for w in free
                      if exposure[data.domains[w]] + data.round_charge[i][w] <= data.cap), ())
        return snapshot(data, match, running, disabled, exposure, scenarios=not disabled)

    def route_work(wave):
        return sum(data.round_charge[i][w] for i, w in wave.placement)

    normal = min(choice, key=lambda wave: (wave.healthy, route_work(wave), wave.placement))
    if policy == "nominal" or disabled or len(choice) == 1:
        return normal
    # Normal predicted critical-tail guard: <= 8% above exact nominal.
    guarded = [item for item in choice if item.healthy * 100 <= normal.healthy * 108]
    if policy == "spread":
        return min(guarded, key=lambda wave: (
            max(wave.reserved), wave.healthy, route_work(wave), wave.placement
        ))
    def robustness(wave):
        return (max(wave.incidents, default=wave.healthy), sum(wave.incidents),
                wave.healthy, route_work(wave), wave.placement)

    if policy == "pruned":
        best = snapshot(data, normal.placement, running, disabled, exposure, scenarios=True)
        for wave in guarded:
            if wave == normal:
                continue
            lower = optimistic_recovery(data, wave.placement, running)
            if (max(lower), sum(lower)) > robustness(best)[:2]:
                continue
            exact = snapshot(data, wave.placement, running, disabled, exposure, scenarios=True)
            if robustness(exact) < robustness(best):
                best = exact
        return best
    evaluated = [snapshot(data, wave.placement, running, disabled, exposure, scenarios=True)
                 for wave in guarded]
    if policy == "robust":
        return min(evaluated, key=robustness)
    return min(evaluated, key=lambda wave: (
        len(wave.incidents) * wave.healthy + sum(wave.incidents),
        wave.healthy, route_work(wave), wave.placement
    ))
