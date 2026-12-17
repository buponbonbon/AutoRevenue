"""One-certified-fault posterior risk accounting in the synthetic lab."""

from dataclasses import replace


def survivor_safe(domain, confirmed, one_fault_contract=True):
    """A failed result is a certificate, never a scheduler timeout."""
    return bool(one_fault_contract and len(confirmed) == 1 and domain not in confirmed)


def scheduling_view(data, confirmed, reservations):
    """Suppress only risk in a certified-safe survivor; do not alter its cost."""
    if len(confirmed) != 1:
        return data, tuple(reservations)
    scale = max(max(row) for row in data.round_charge)
    # At most one max-charged packet per lane; this removes the planner cap.
    enough = len(data.domains) * scale
    return replace(data, cap=max(data.cap, enough)), tuple(
        0 if survivor_safe(d, confirmed) else booked for d, booked in enumerate(reservations)
    )


def residual_heads(data, ready, free, occupancy, disabled, reference, transport, *, width=4):
    """Exact surrogate minimax tail completion for a ready two-lane cohort.

    Fix each subset assignment and sort each lane by descending delivery
    tail. The adjacent-swap inequality makes that lane ordering optimal
    when the cohort is ready now and lane release times are fixed. We
    choose a first dispatch only for lanes that are actually free; the
    rest of the cohort is a forecast, not a promise to reserve.
    """
    lanes = tuple(w for w, d in enumerate(data.domains) if d not in disabled)
    if len(lanes) != 2 or not reference or len(ready) < 2:
        return reference
    pool = tuple(sorted(ready[:width], key=lambda i: (-data.tail[i], i)))
    if not {i for i, _ in reference} <= set(pool):
        return reference
    x, y = lanes
    current_heads = {w: i for i, w in reference}

    def predict(mask, force=False):
        ends = [occupancy[x], occupancy[y]]
        first = [None, None]
        peak = 0
        total = 0
        if force:
            for side, w in enumerate(lanes):
                i = current_heads.get(w)
                if i is not None:
                    if ((mask >> pool.index(i)) & 1) != side:
                        return None
                    first[side] = i
                    duration = data.duration[i][w]
                    ends[side] += duration
                    total += duration
                    peak = max(peak, ends[side] + data.tail[i])
        for j, i in enumerate(pool):
            if force and i in current_heads.values():
                continue
            side = (mask >> j) & 1
            w = lanes[side]
            if first[side] is None:
                first[side] = i
            duration = data.duration[i][w]
            ends[side] += duration
            total += duration
            peak = max(peak, ends[side] + data.tail[i])
        seeds = tuple((i, w) for i, w in zip(first, lanes) if i is not None and w in free)
        return (peak, total, -len(seeds), mask), seeds

    best = incumbent = None
    for mask in range(1 << len(pool)):
        proposal = predict(mask)
        shadow = predict(mask, force=True)
        if shadow is not None and (incumbent is None or shadow < incumbent):
            incumbent = shadow
        if best is None or proposal < best:
            best = proposal
    # Require a strict gain larger than estimated message overhead.
    if incumbent is None or best[0][0] + transport >= incumbent[0][0]:
        return reference
    # A plan may wait for a busy survivor, but cannot deadlock two idle lanes.
    return best[1] if best[1] or any(occupancy[w] for w in lanes) else reference
