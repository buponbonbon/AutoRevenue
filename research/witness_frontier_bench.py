"""Matched physical CPU benchmark for verified-prefix frontier coupons."""

from __future__ import annotations

import argparse
import csv
import hashlib
import itertools
import json
import math
import multiprocessing as mp
import os
import platform
import statistics as stats
import time
from dataclasses import asdict, dataclass
from multiprocessing.connection import wait
from pathlib import Path

from research.continuation import POLICIES, form_wave, nominal_heads
from research.continuation_bench import resized, source_graphs
from research.placement_bench import CASES, DOMAINS, fixture
from research.survivor_risk import residual_heads, scheduling_view, survivor_safe
from research.witness_frontier import check_prefix, coupon_wave
from research.worker_bench import BLOCK, _hash

WITNESS_ARMS = (*POLICIES, "closed_cut", "coupon")
CERT_ARMS = ("cert_fixed", "cert_fuse", "cert_closed", "cert_dp")
ARMS = (*WITNESS_ARMS, *CERT_ARMS, "fixed_alias")
BASELINES = POLICIES
SEED = 20261217
FAULT_DELAY = {"initial": 2_500_000, "late": 6_000_000}


def expected_hashes(limit):
    state = BLOCK
    output = [b""]
    for _ in range(limit):
        digest = hashlib.sha256(state).digest()
        output.append(digest)
        state = digest + BLOCK
    return output


def lane(connection, masks, recall, cpu):
    if cpu is not None:
        os.sched_setaffinity(0, {cpu})
    while True:
        request = connection.recv()
        if request is None:
            return
        if request == "CLOCK":
            connection.send(time.process_time_ns())
            continue
        tx, work, domain, damage, onset, delay, at = request
        output = []
        count = 0
        for i, effort in work:
            if masks[domain].is_set() or (count and recall.is_set()):
                break
            failed = domain == damage and time.monotonic_ns() >= onset
            state = BLOCK
            for _ in range(effort):
                digest = hashlib.sha256(state).digest()
                state = digest + BLOCK
            if failed and delay:
                time.sleep(delay / 1e9)
            output.append((i, effort, None if failed else digest))
            count += 1
            if failed:
                break
            if count == at:
                connection.send((tx, False, tuple(output)))
                output.clear()
        connection.send((tx, True, tuple(output)))


@dataclass
class Flight:
    tx: int
    packet: tuple
    booked: int
    edge_time: int
    rounds: tuple
    cut: object
    offset: int = 0


@dataclass(frozen=True)
class Report:
    wall_ms: float
    cpu_ms: float
    worker_cpu_ms: float
    control_cpu_ms: float
    failed_rounds: int
    peak: int
    completed: int
    packets: int
    certificates: int
    coupon_credit: int
    retries: int
    recall_yields: int
    survivor_packets: int
    rollout_changes: int


def clocks(conns):
    for c in conns:
        c.send("CLOCK")
    pending = set(conns)
    result = {}
    while pending:
        observed = wait(pending, timeout=10)
        if not observed:
            raise RuntimeError("Worker clock snapshot timeout")
        for c in observed:
            result[c] = c.recv()
            pending.remove(c)
    return tuple(result[c] for c in conns)


def run(work, layout, case, mode, transport, conns, masks, recalls, expected,
        *, min_ipc=2, depth=3):
    if mode not in ARMS:
        raise ValueError("Unknown policy")
    a = work.data
    n = len(work.names)
    children = [[] for _ in range(n)]
    pending = [len(p) for p in work.depends]
    for i, ps in enumerate(work.depends):
        for p in ps:
            children[p].append(i)
    score = [p + min(q) for p, q in zip(a.tail, a.duration)]
    ready = {i for i, p in enumerate(pending) if not p}
    busy = {}
    reverse_conns = {c: w for w, c in enumerate(conns)}
    active, verified, retry, disabled, observed = set(), set(), set(), set(), set()
    book, waste = [0, 0], [0, 0]
    peak = tx = certificates = credit = retries = recall_yields = survivor_packets = rollout_changes = 0
    for ev in (*masks, *recalls):
        ev.clear()
    regime = case[:-1] if case != "healthy" else "healthy"
    damage = int(case[-1]) if case != "healthy" else -1
    delay = FAULT_DELAY.get(regime, 0)
    before = clocks(conns)
    start = time.monotonic_ns()
    cstart = time.process_time_ns()
    onset = start + (0 if regime == "initial" else (5 + layout % 4) * 1_000_000)
    evidence = ()
    while len(verified) < n:
        # Apply all available receipts in stable order, before any admission.
        for channel in sorted(evidence, key=reverse_conns.__getitem__):
            w = reverse_conns[channel]
            d = a.domains[w]
            b = busy[w]
            proto, done, reports = channel.recv()
            if b.tx != proto:
                raise RuntimeError("Unexpected packet epoch")
            end = check_prefix(b.packet, b.offset, reports, expected, b.rounds, not done, b.cut)
            if done:
                del busy[w]
                active.difference_update(b.packet[b.offset:])
                book[d] -= b.booked
                ready.update(i for i in b.packet[end:] if pending[i] == 0 and i not in verified)
                if recalls[w].is_set() and 0 < end < len(b.packet) and reports and reports[-1][2]:
                    recall_yields += 1
                if end < len(b.packet) and (not reports or reports[-1][2] is not None):
                    if not (masks[d].is_set() or (end and recalls[w].is_set())):
                        raise RuntimeError("Uncertified suffix abandonment")
            else:
                nominal_suffix = max(a.round_charge[i][w] for i in b.packet[end:])
                if nominal_suffix != b.cut.booked_suffix:
                    raise RuntimeError("Invalid suffix quote")
                suffix = 0 if b.booked == 0 else nominal_suffix
                if suffix > b.booked:
                    raise RuntimeError("Increased suffix charge")
                book[d] -= b.booked - suffix
                credit += b.booked - suffix
                b.booked = suffix
                b.offset = end
                certificates += 1
            for i, effort, artifact in reports:
                if artifact is None:
                    waste[d] += effort
                    retries += 1
                    retry.add(i)
                    if pending[i] != 0 or i in verified:
                        raise RuntimeError("Invalid retry state")
                    ready.add(i)
                    first = d not in disabled
                    disabled.add(d)
                    masks[d].set()
                    if first and mode == "paced_max":
                        candidates = [(slot.edge_time, v) for v, slot in busy.items()
                                      if a.domains[v] != d and len(slot.packet) > 1]
                        if candidates:
                            _, v = min(candidates)
                            recalls[v].set()
                else:
                    if pending[i] or i in verified:
                        raise RuntimeError("Task verified before parents or twice")
                    active.discard(i)
                    ready.discard(i)
                    verified.add(i)
                    retry.discard(i)
                    observed.add(d)
                    for j in children[i]:
                        pending[j] -= 1
                        if pending[j] == 0 and j not in active:
                            ready.add(j)
            if sum(book) < 0 or min(book) < 0 or max(book) > a.cap:
                raise RuntimeError("Illegal booked work")
        if len(verified) == n:
            break
        free = tuple(w for w in range(len(conns)) if w not in busy and a.domains[w] not in disabled)
        if ready and free:
            now = time.monotonic_ns()
            queued = tuple((b.packet[-1], w, max(1, b.edge_time - now))
                           for w, b in sorted(busy.items()) if a.domains[w] not in disabled)
            remaining = {w: delta for _, w, delta in queued}
            occupancy = tuple(remaining.get(w, 0) for w in range(len(conns)))
            priority = tuple(sorted(ready, key=lambda i: (i not in retry, -score[i], i)))
            disabled_view = frozenset(disabled)
            verified_view = frozenset(verified)
            active_view = frozenset(active)
            cert = mode in CERT_ARMS and len(disabled) == 1
            effective, charges = scheduling_view(a, disabled, book) if cert else (a, tuple(book))
            planning_mode = "fixed_max" if mode in (*CERT_ARMS, "fixed_alias") else mode
            heads = nominal_heads(effective, priority, free, queued, disabled_view, charges)
            if cert and mode == "cert_dp":
                alternative = residual_heads(effective, priority, free, occupancy, disabled_view, heads, transport)
                rollout_changes += alternative != heads
                heads = alternative
            if mode in {"coupon", "closed_cut"} or (cert and mode in {"cert_fuse", "cert_closed"}):
                planned = coupon_wave(effective, heads, priority, work.depends, children, verified_view,
                                      active_view, charges, occupancy, disabled_view, transport,
                                      depth=depth, min_ipc=min_ipc)
            else:
                planned = ((b, None) for b in form_wave(
                    effective, heads, priority, work.depends, children, verified_view, active_view,
                    charges, occupancy, disabled_view, transport, planning_mode, depth=depth,
                    cold=frozenset({0, 1} - observed)))
            for b, plan in planned:
                w, p = b.worker, b.tasks
                d = a.domains[w]
                if any(i in active or i in verified for i in p):
                    raise RuntimeError("Duplicate in-flight task")
                for idx, i in enumerate(p):
                    if any(parent not in verified and parent not in p[:idx] for parent in work.depends[i]):
                        raise RuntimeError("Packet cannot prove local parents")
                safe = cert and survivor_safe(d, disabled)
                if safe:
                    survivor_packets += 1
                actual_charge = 0 if safe else b.booked
                book[d] += actual_charge
                peak = max(peak, book[d])
                if peak > a.cap:
                    raise RuntimeError("Overbooked domain")
                rounds = tuple((work.nominal_rounds[i][w] *
                                (82 + _hash("continuation-work", layout, work.names[i], w) % 38) + 99) // 100
                               for i in p)
                if any(effort > a.round_charge[i][w] for i, effort in zip(p, rounds)):
                    raise RuntimeError("Actual work exceeded quotation")
                active.update(p)
                ready.difference_update(p)
                recalls[w].clear()
                tx += 1
                cut = plan if mode in {"coupon", "cert_fuse"} else None
                busy[w] = Flight(tx, p, actual_charge, time.monotonic_ns() + sum(a.duration[i][w] for i in p),
                                 rounds, cut)
                conns[w].send((tx, tuple(zip(p, rounds)), d, damage, onset, delay, cut.after if cut else -1))
        if not busy:
            raise RuntimeError("No admissible work")
        evidence = wait([conns[w] for w in busy], timeout=15)
        if not evidence:
            raise RuntimeError("Timed out waiting for bounded worker evidence")
    end = time.monotonic_ns()
    ccpu = time.process_time_ns() - cstart
    if busy or max(waste) > a.cap or verified != set(range(n)):
        raise RuntimeError("Final verification/exposure failed")
    wcpu = sum(n - p for p, n in zip(before, clocks(conns)))
    return Report((end - start) / 1e6, (ccpu + wcpu) / 1e6, wcpu / 1e6, ccpu / 1e6,
                  sum(waste), peak, len(verified), tx, certificates, credit, retries, recall_yields, survivor_packets, rollout_changes)


def collect(dataset, layouts, cases, modes, repeats, *, depth=3, min_ipc=2, journal=None):
    context = mp.get_context("spawn")
    mask = [context.Event() for _ in range(2)]
    recall = [context.Event() for _ in DOMAINS]
    available = sorted(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else []
    pinned = len(available) >= len(DOMAINS) + 1
    children, conns = [], []
    output = []
    try:
        for i in range(len(DOMAINS)):
            parent, remote = context.Pipe()
            p = context.Process(target=lane, args=(remote, mask, recall[i], available[i+1] if pinned else None))
            p.start()
            remote.close()
            conns.append(parent)
            children.append(p)
        if pinned:
            os.sched_setaffinity(0, {available[0]})
        # Same calibration and transport for all arms.
        clocks(conns)
        cpu = []
        ipc = []
        for c in conns:
            for _ in range(6):
                begin = time.monotonic_ns()
                c.send((0, ((0, 3000),), 0, -1, 0, 0, -1))
                a = c.recv()
                ref = a[2][0][2]
                c.send("CLOCK")
                stop = c.recv()
                c.send((0, ((0, 3000),), 0, -1, 0, 0, -1))
                assert c.recv()[2][0][2] == ref
                c.send("CLOCK")
                measured = c.recv() - stop
                cpu.append(measured / 3000)
                ipc.append(max(20_000, (time.monotonic_ns() - begin - measured * 2) // 2))
        ns, transport = round(stats.median(cpu)), round(stats.median(ipc))
        expected = expected_hashes(10_000)
        for family, source, graph in dataset:
            for layout in layouts:
                work = resized(fixture(graph, layout, ns), layout, ns, transport, "varied")
                for case, rep in itertools.product(cases, range(repeats)):
                    ordered = sorted(modes, key=lambda p: _hash(SEED, family, layout, case, rep, p))
                    for mode in ordered:
                        r = run(work, layout, case, mode, transport, conns, mask, recall, expected,
                                min_ipc=min_ipc, depth=depth)
                        row = dict(family=family, source=source, layout=layout, case=case,
                                   policy=mode, replicate=rep, cap=work.data.cap, tasks=len(graph), **asdict(r))
                        output.append(row)
                        if journal is not None:
                            with journal.open("a") as fd:
                                fd.write(json.dumps(row, sort_keys=True) + "\n")
            print(family, "matched", flush=True)
        return dict(platform=platform.machine(), python=platform.python_version(), workers=len(DOMAINS),
                    separate_affinity=pinned, ns_per_round=ns, transport_ns=transport, rows=output)
    finally:
        if pinned:
            os.sched_setaffinity(0, set(available))
        for p, connection in zip(children, conns):
            if p.is_alive():
                try:
                    connection.send(None)
                except (BrokenPipeError, OSError):
                    pass
            p.join(timeout=2)
            if p.is_alive():
                p.terminate()
                p.join()
            connection.close()


def dump(result, output):
    output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    with output.with_suffix(".csv").open("w", newline="") as fd:
        table = csv.DictWriter(fd, fieldnames=result["rows"][0].keys())
        table.writeheader()
        table.writerows(result["rows"])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("data", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--min-ipc", type=int, default=2)
    p.add_argument("--depth", type=int, default=3)
    p.add_argument("--groups", type=int, default=8)
    p.add_argument("--layouts", default="60,61,62")
    p.add_argument("--repeats", type=int, default=1)
    p.add_argument("--historical-j60", action="store_true", help="Known datasets only, for development")
    p.add_argument("--arms", default=",".join(WITNESS_ARMS))
    a = p.parse_args()
    data = source_graphs(a.data, "development")
    if a.historical_j60:
        from research.continuation_data import load
        old = load(a.data, manifest=Path(__file__).with_name("continuation_j60.json"))
        data.extend(old[::3])
    result = collect(data[:a.groups], tuple(int(i) for i in a.layouts.split(",")), CASES,
                     tuple(a.arms.split(",")), a.repeats,
                     min_ipc=a.min_ipc, depth=a.depth)
    result.update(config=dict(panel="development", groups=a.groups, layouts=a.layouts,
                              repeats=a.repeats, depth=a.depth, min_ipc=a.min_ipc,
                              modes=a.arms, historical_j60=a.historical_j60, seed=SEED))
    dump(result, a.output)


if __name__ == "__main__":
    main()
