"""Fixed-wave error envelopes (not end-to-end guarantees)."""

from __future__ import annotations

import argparse
import json
import random
from dataclasses import dataclass, replace

from research.placement import Placement, Pair, choose, snapshot


@dataclass(frozen=True)
class Bounds:
    nominal: tuple[int, int]
    worst_incident: tuple[int, int]


def envelope(
    data: Placement, pairs: tuple[Pair, ...], running: tuple[tuple[int, int, int], ...],
    exposure: tuple[int, ...], percent: int,
) -> Bounds:
    """Bounds when each declared duration, remaining time, tail and delay lies in its box.

    The time recourse rule optimizes after the true modeled scenario is known.
    No scheduler may read these bound corners as predictions of the next fault.
    Charges, ready candidates and selected matches are held fixed.
    """
    if type(percent) is not int or not 0 <= percent < 100:
        raise ValueError("Use an integer error percentage from 0 to 99")

    def floor(q):
        return q * (100 - percent) // 100

    def ceil(q):
        return (q * (100 + percent) + 99) // 100

    scores = []
    for corner in (floor, ceil):
        model = replace(data, duration=tuple(tuple(corner(q) for q in row) for row in data.duration),
                        feedback=corner(data.feedback), tail=tuple(map(corner, data.tail)))
        prefix = tuple((i, w, corner(q)) for i, w, q in running)
        scores.append(snapshot(model, pairs, prefix, frozenset(), exposure, scenarios=True))
    return Bounds((scores[0].healthy, scores[1].healthy),
                  (max(scores[0].incidents), max(scores[1].incidents)))


def coverage():
    """Exploratory stage-only robustness diagnostic, preselected simulated snapshots."""
    rng = random.Random(70051)
    result = {e: {"checked": 0, "strict_worst": 0, "strict_and_healthy_guard": 0} for e in (0, 1, 5, 10)}
    for j in range(250):
        duration = tuple(tuple(rng.randrange(900, 9000) for _ in range(4)) for _ in range(6))
        tail = tuple(rng.randrange(1000, 18000) for _ in range(6))
        data = Placement(duration, tail, duration, (0, 0, 1, 1), 16000, 8500)
        exposure = (0, 0) if j % 3 == 0 else (5000, 0)
        free = (0, 1, 2, 3) if not exposure[0] else (0, 2, 3)
        running = () if not exposure[0] else ((5, 1, rng.randrange(1000, 8000)),)
        a, b, n = (choose(data, (0, 1, 2, 3, 4), free, running, frozenset(), exposure, pol)
                   for pol in ("pruned", "mean", "nominal"))
        for e, totals in result.items():
            totals["checked"] += 1
            if a.placement == b.placement:
                continue
            x = envelope(data, a.placement, running, exposure, e)
            y = envelope(data, b.placement, running, exposure, e)
            ref = envelope(data, n.placement, running, exposure, e)
            if x.worst_incident[1] < y.worst_incident[0]:
                totals["strict_worst"] += 1
                if 100 * x.nominal[1] <= 108 * ref.nominal[0]:
                    totals["strict_and_healthy_guard"] += 1
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    print(json.dumps(coverage(), indent=2))


if __name__ == "__main__":
    main()
