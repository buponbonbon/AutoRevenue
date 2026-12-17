"""Bounded, fail-stop continuation in the offline CPU scheduling lab."""

from __future__ import annotations

from dataclasses import dataclass

from research.placement import Placement, Pair, choose


POLICIES = ("single", "fixed_max", "paced_sum", "guard_max", "paced_max")


@dataclass(frozen=True)
class Bundle:
    worker: int
    tasks: tuple[int, ...]
    booked: int


def charge(data: Placement, worker: int, tasks: tuple[int, ...], summed: bool) -> int:
    """Maximum (tight) failed work for one fail-stop bundle, or conservative sum."""
    q = tuple(data.round_charge[i][worker] for i in tasks)
    if not q or min(q) <= 0:
        raise ValueError("Nonempty bounded work required")
    return sum(q) if summed else max(q)


def form_wave(
    data: Placement, heads: tuple[Pair, ...], ready_order: tuple[int, ...],
    parents: tuple[tuple[int, ...], ...], children: tuple[tuple[int, ...], ...],
    verified: frozenset[int], active: frozenset[int],
    reservations: tuple[int, ...], occupied: tuple[int, ...], disabled: frozenset[int],
    dispatch_cost: int, mode: str, *, depth: int = 3,
    leaf_batch: bool = True, slack_factor: int = 1,
    cold: frozenset[int] = frozenset(),
) -> tuple[Bundle, ...]:
    """Keep exact nominal first-wave matching, then reserve local continuations.

    Internal successors require verified local inputs and cannot conceal a
    graph fanout to another worker. Independent leaf batching is allowed only
    from non-head, already-ready leaves, without deduplicating the work.
    """
    if mode not in POLICIES or depth < 1 or slack_factor < 0:
        raise ValueError("Unknown bundle policy or invalid depth")
    claimed = set(active) | {i for i, _ in heads}
    occupancy = list(occupied)
    committed = list(reservations)
    for i, w in heads:
        occupancy[w] = data.duration[i][w]
        committed[data.domains[w]] += data.round_charge[i][w]
    if max(committed) > data.cap:
        raise ValueError("Head matching violates the cap")
    summed = mode == "paced_sum"
    limited = mode != "fixed_max"
    result = []
    first_probe = set()
    nominal_head_tail = max((data.duration[i][w] + data.tail[i] for i, w in heads), default=0)
    for head, w in heads:
        d = data.domains[w]
        path = (head,)
        booked = data.round_charge[head][w]
        finish = data.duration[head][w]
        if mode == "paced_max" and depth > 1 and d in cold and d not in first_probe:
            # Spend only genuine nominal head slack to get a cheap early
            # report. Leaves are independent, already ready, and short.
            slack = nominal_head_tail - finish - data.tail[head]
            for j in sorted(ready_order, key=lambda i: (data.duration[i][w], i)):
                pj = data.duration[j][w]
                if (children[j] or j in claimed or pj > slack or pj * 2 > finish
                        or committed[d] - booked + max(booked, data.round_charge[j][w]) > data.cap):
                    continue
                updated = max(booked, data.round_charge[j][w])
                committed[d] += updated - booked
                booked = updated
                finish += pj
                occupancy[w] = finish
                path = (j, head)
                claimed.add(j)
                first_probe.add(d)
                break
        while mode != "single" and len(path) < depth:
            last = path[-1]
            eligible = []
            if len(children[last]) == 1:
                child = children[last][0]
                if (child not in claimed and child not in verified
                        and set(parents[child]) <= verified.union(path)):
                    eligible.append(child)
            elif not children[last] and leaf_batch:
                # Only batch siblings that would not expose more work.
                eligible.extend(i for i in ready_order if not children[i] and i not in claimed)
            chosen = None
            for i in eligible:
                cost = charge(data, w, (*path, i), summed)
                if committed[d] - booked + cost > data.cap:
                    continue
                if limited:
                    optimistic_alternate = min(
                        max(finish, occupancy[v] if v != w else finish) + data.duration[i][v]
                        for v, domain in enumerate(data.domains) if domain not in disabled
                    )
                    local = finish + data.duration[i][w]
                    if local > optimistic_alternate + slack_factor * dispatch_cost:
                        continue
                chosen = i, cost
                break
            if chosen is None:
                break
            i, cost = chosen
            committed[d] += cost - booked
            booked = cost
            finish += data.duration[i][w]
            occupancy[w] = finish
            path = (*path, i)
            claimed.add(i)
        result.append(Bundle(w, path, booked))
    return tuple(result)


def nominal_heads(data, ready, free, running, disabled, book):
    """Fast exactly equivalent single-free-worker case of nominal matching."""
    if len(free) != 1:
        return choose(data, ready, free, running, disabled, book, "nominal").placement
    w = free[0]
    d = data.domains[w]
    span = max((left + data.tail[i] for i, _, left in running), default=0)
    cand = [i for i in ready[:2] if book[d] + data.round_charge[i][w] <= data.cap]
    if cand:
        i = min(cand, key=lambda j: (max(span, data.duration[j][w] + data.tail[j]),
                                     data.round_charge[j][w], j))
        return ((i, w),)
    return next((((i, w),) for i in ready if book[d] + data.round_charge[i][w] <= data.cap), ())
