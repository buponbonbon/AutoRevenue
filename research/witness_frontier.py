"""Verified prefix coupons for bounded offline CPU continuations."""

from __future__ import annotations

from dataclasses import dataclass

from research.continuation import Bundle, form_wave


@dataclass(frozen=True)
class Cut:
    after: int
    booked_suffix: int
    released: tuple[int, ...]
    gain: int


def select_cut(data, worker, packet, verified, unavailable, parents, children,
               transport, *, occupied=(), disabled=(), min_ipc=2) -> Cut | None:
    """Best single cut of a fixed packet under a declared, local delay proxy.

    A witness is an external child whose last outstanding parent is in the
    verified prefix. If workers stay occupied until after the packet finishes,
    the proxy correctly assigns no dispatch benefit (apart from estimation
    error). The resulting suffix coupon does not depend on the proxy being
    accurate.
    """
    if len(packet) < 2:
        return None
    # Local durations include one IPC estimate per task even when fused.
    times = [max(1, data.duration[i][worker] - transport) for i in packet]
    finish = sum(times)
    earliest_other = min((left for w, left in enumerate(occupied)
                          if w != worker and data.domains[w] not in disabled),
                         default=finish)
    outside = tuple(sorted({j for i in packet for j in children[i]}
                           .difference(packet, verified, unavailable)))
    if not outside:
        return None
    now = 0
    prefix = set(verified)
    choices = []
    for k, (i, duration) in enumerate(zip(packet[:-1], times), 1):
        prefix.add(i)
        now += duration
        wakes = tuple(j for j in outside if all(p in prefix for p in parents[j]))
        if not wakes:
            continue
        gain = finish - max(now + transport, earliest_other)
        if gain < min_ipc * transport:
            continue
        coupon = max(data.round_charge[j][worker] for j in packet[k:])
        choices.append(Cut(k, coupon, wakes, gain))
    return max(choices, key=lambda c: (c.gain, len(c.released), -c.booked_suffix, -c.after), default=None)


def coupon_wave(data, heads, priority, parents, children, verified, active, book,
                occupancy, disabled, transport, *, depth=3, leaf_batch=True, slack_factor=1,
                min_ipc=2):
    """Extend at pivotal graph fanouts, retaining exact nominal head assignment."""
    packs = list(form_wave(data, heads, priority, parents, children, verified, active,
                           book, occupancy, disabled, transport, "guard_max",
                           depth=depth, leaf_batch=leaf_batch, slack_factor=slack_factor))
    committed = list(book)
    occupied = list(occupancy)
    claimed = set(active)
    for b in packs:
        committed[data.domains[b.worker]] += b.booked
        occupied[b.worker] = sum(max(1, data.duration[i][b.worker] - transport) for i in b.tasks)
        claimed.update(b.tasks)
    result = []
    for b in packs:
        w = b.worker
        d = data.domains[w]
        path = b.tasks
        selected = None
        if len(path) < depth and len(children[path[-1]]) > 1:
            available = set(verified).union(path)
            extensions = sorted((i for i in children[path[-1]]
                                 if i not in claimed and i not in verified
                                 and all(p in available for p in parents[i])),
                                key=lambda i: (-(data.tail[i] + min(data.duration[i])), i))
            for j in extensions:
                proposal = (*path, j)
                reserved = max(b.booked, data.round_charge[j][w])
                if committed[d] - b.booked + reserved > data.cap:
                    continue
                # Do not hold an extension behind a slower route unless its
                # projected delay fits the existing transport slack.
                end = occupied[w]
                alt = min(max(end, left if v != w else end) + data.duration[j][v]
                          for v, left in enumerate(occupied) if data.domains[v] not in disabled)
                if end + data.duration[j][w] > alt + slack_factor * transport:
                    continue
                cut = select_cut(data, w, proposal, verified, claimed,
                                 parents, children, transport, occupied=occupied,
                                 disabled=disabled, min_ipc=min_ipc)
                if cut is not None:
                    rank = (cut.gain + max(data.tail[i] for i in cut.released), len(cut.released), -j)
                    if selected is None or rank > selected[0]:
                        selected = rank, Bundle(w, proposal, reserved), cut
        if selected is None:
            result.append((b, None))
        else:
            _, nxt, cut = selected
            committed[d] += nxt.booked - b.booked
            claimed.update(nxt.tasks)
            occupied[w] += max(1, data.duration[nxt.tasks[-1]][w] - transport)
            result.append((nxt, cut))
    return tuple(result)


def check_prefix(packet, offset, reports, expected, rounds, partial, cut):
    """Reject stale, failed, duplicate, truncated or reordered intermediate evidence."""
    if not 0 <= offset < len(packet) or offset + len(reports) > len(packet):
        raise ValueError("Packet suffix outside reservation")
    ids = tuple(r[0] for r in reports)
    if ids != packet[offset:offset + len(reports)]:
        raise ValueError("Evidence is not an ordered, contiguous prefix")
    if partial and (offset or cut is None or len(reports) != cut.after):
        raise ValueError("Unexpected intermediate certificate")
    for k, (i, used, artifact) in enumerate(reports):
        if used != rounds[offset + k]:
            raise ValueError("Charge does not match dispatched work")
        if artifact is None:
            if partial or k + 1 != len(reports):
                raise ValueError("Failure did not terminate the suffix")
        elif artifact != expected[used]:
            raise ValueError("Incorrect synthetic artifact")
    return offset + len(reports)
