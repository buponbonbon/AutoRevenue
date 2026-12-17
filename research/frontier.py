"""Finite-profile repair of nominal gates. No access to the actual future."""

from __future__ import annotations

import heapq
from dataclasses import dataclass, field
from itertools import count

from research.envelope import Plan, compile_envelope
from research.parallel import Replay, execute
from research.scheduler import World


@dataclass(frozen=True)
class Profile:
    failed: frozenset[str] = frozenset()
    elapsed: dict[tuple[int, int], int] = field(default_factory=dict)


@dataclass(frozen=True)
class Frontier:
    gates: frozenset[int]
    weight: int
    upper_bound: int
    explored: int
    replays: int

    @property
    def exact(self) -> bool:
        return self.weight == self.upper_bound


def _binding(plan: Plan, replay: Replay) -> set[int]:
    """Indices whose first dispatch was strictly delayed past all predecessors."""
    starts = {}
    ends = {}
    for attempt in replay.attempts:
        starts.setdefault(attempt.index, attempt.start)
        ends[attempt.index] = attempt.end
    return {
        i for i, deps in enumerate(plan.predecessors)
        if starts[i] > max((ends[p] for p in deps), default=0)
    }


def repair(plan: Plan, profiles: tuple[Profile, ...], max_states: int = 64) -> Frontier:
    """Maximize retained explicit gate weight over a finite scenario panel.

    Recheck every nominal single incident after deletions: safety need not be
    hereditary. On truncation return a validated incumbent and a live upper bound.
    """
    if type(max_states) is not int or max_states < 1:
        raise ValueError("max_states must be a positive integer")
    nominal = compile_envelope(plan).gates
    weights = [t.routes[0].cost.effort for t in plan.tasks]
    full = sum(weights[i] for i in nominal)
    evidence = {t.id: "synthetic-output/" + t.id for t in plan.tasks}
    panel = profiles + (Profile(),) + tuple(Profile(frozenset((key,))) for key in plan.first)
    cases = []
    for profile in panel:
        if not profile.failed <= plan.first.keys():
            raise ValueError("Unknown failed primary domain")
        if any(i not in range(len(plan.tasks)) or r not in (0, 1) for i, r in profile.elapsed):
            raise ValueError("Unknown elapsed-time override")
        world = World(profile.failed, evidence)
        baseline = execute(plan, world, elapsed=profile.elapsed)
        cases.append((world, profile.elapsed, baseline))

    replays = len(cases)
    serial = count()
    queue = [(-full, next(serial), nominal)]
    seen = {nominal}
    best = frozenset()
    best_weight = explored = 0
    # Try a low-loss deletion path for an early incumbent; preserve all other
    # branches in the priority queue and then close the gap largest bound first.
    descent = None
    while (descent is not None or queue) and explored < max_states:
        if descent is not None:
            negative, _, candidate = descent
            descent = None
        else:
            negative, _, candidate = heapq.heappop(queue)
        weight = -negative
        if weight <= best_weight:
            break
        explored += 1
        for world, clock, baseline in cases:
            result = execute(plan, world, candidate, elapsed=clock)
            replays += 1
            if (result.makespan > baseline.makespan or result.verified != baseline.verified
                    or not result.used.fits(baseline.used)):
                conflict = _binding(plan, result)
                if not conflict or not conflict <= candidate:
                    raise ArithmeticError("Inconsistent binding-wait trace")
                for i in sorted(conflict, key=lambda j: (weights[j], j)):
                    child = candidate - {i}
                    if child in seen or weight - weights[i] <= best_weight:
                        continue
                    seen.add(child)
                    node = (weights[i] - weight, next(serial), child)
                    if descent is None and not best:
                        descent = node
                    else:
                        heapq.heappush(queue, node)
                break
        else:
            best, best_weight = candidate, weight

    upper = max(best_weight, -queue[0][0] if queue else 0, -descent[0] if descent else 0)
    return Frontier(best, best_weight, upper, explored, replays)
