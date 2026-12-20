"""Real multi-process loopback TCP scaling benchmark up to 8 independent worker processes.

Measures horizontal scaling across W in {1, 2, 4, 8} independent OS worker processes (4 persistent
TCP_NODELAY connections per worker -> 4, 8, 16, 32 concurrent streams; 1.0 ms per-batch network
wait per reply) for two workloads:
  1. Deep 16-stage microservice diagnostic tree (q=16, b=20, delta=4; 32,768 routes):
       - Interactive 16-round polling (r=16, 16 reads)
       - O(q) Base-Seeded Shifted-Spine Lottery (r=2, b<=20, live coordinator schedule draws)
       - Worker-local delegation (r=1, reference upper bound)
  2. Standard 4-level SLA retry tree (q=4, b=6, delta=2; 8 routes):
       - Four singles (r=4, 4 reads)
       - Three batches 1+1+3 (r=3, 5 reads)
       - Balanced two-batch cover A/B/C (r=2, b<=6)
       - Worker-local delegation (r=1, reference upper bound)

Verifies 100% answer exactness against ground-truth tapes on every completed incident and writes
worker_scaling_results.json.

Run from research/manuscript with Python 3.10+, numpy:
    python worker_scaling_tcp.py
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
import multiprocessing as mp
from pathlib import Path
import random
import socket
import struct
import sys
import threading
import time
if sys.platform == "win32":
    import ctypes

import numpy as np

import order_reversal as orv

# Wire protocol (binary, fixed-size header for low framing overhead):
# Request:  !BBHH  (cmd: 1=probe_batch, 2=worker_local, 255=shutdown; q; tape_id; n_slots)
#           followed by n_slots uint32 slot IDs (1-based preorder coordinates)
# Reply:    !HBB   (tape_id; status: 1=ok, 0=expired; n_bits)
#           followed by ceil(n_bits/8) or raw bytes (1 byte per bit for simplicity & clarity)
REQ_HDR = struct.Struct("!BBHH")
REP_HDR = struct.Struct("!HBB")


def _recv_exact(conn: socket.socket, n: int) -> bytes:
    buf = bytearray()
    while len(buf) < n:
        chunk = conn.recv(n - len(buf))
        if not chunk:
            raise EOFError("Socket closed")
        buf.extend(chunk)
    return bytes(buf)


def _eval_tape_bit(tape_seed: int, q: int, slot_1based: int) -> int:
    """Deterministic fast bit lookup on a depth-q preorder tape without storing 2^16 bits per tape.

    Each tape is uniquely determined by its realized leaf_bits in [0, 2^{q-1}-1] plus outcome Y in {0,1}:
      - Along the unique root-to-leaf diagnostic path of length q-1, each internal node returns the
        exact routing bit matching leaf_bits; the realized terminal leaf returns outcome Y.
      - Off-path slots return deterministic hash bits.
    """
    leaf_bits = tape_seed & ((1 << (q - 1)) - 1)
    y_bit = (tape_seed >> (q - 1)) & 1
    # Walk from root (1) down to slot_1based in O(q) integer ops
    node = 1
    h = q
    on_path = True
    for step in range(q - 1):
        if slot_1based == node:
            if on_path:
                return (leaf_bits >> (q - 2 - step)) & 1
            return ((tape_seed ^ (slot_1based * 2654435761)) >> 17) & 1
        right_root = node + (1 << (h - 1))
        path_bit = (leaf_bits >> (q - 2 - step)) & 1
        if slot_1based < right_root:
            # Target lies in left subtree (bit == 0)
            if path_bit != 0:
                on_path = False
            node = node + 1
        else:
            # Target lies in right subtree (bit == 1)
            if path_bit != 1:
                on_path = False
            node = right_root
        h -= 1
    # Reached terminal leaf
    if on_path and slot_1based == node:
        return y_bit
    return ((tape_seed ^ (slot_1based * 2654435761)) >> 17) & 1


def _worker_main(port_queue: mp.Queue, tapes_by_q: dict[int, list[int]], reply_delay_s: float) -> None:
    """Independent OS worker process serving concurrent persistent TCP client streams."""
    if sys.platform == "win32":
        ctypes.windll.winmm.timeBeginPeriod(1)
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", 0))
    port = srv.getsockname()[1]
    srv.listen(64)
    port_queue.put(port)
    stop_evt = threading.Event()

    def handle_conn(conn: socket.socket) -> None:
        conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        try:
            while not stop_evt.is_set():
                hdr = _recv_exact(conn, REQ_HDR.size)
                cmd, q, tape_id, n_slots = REQ_HDR.unpack(hdr)
                if cmd == 255:
                    stop_evt.set()
                    break
                slots = struct.unpack(f"!{n_slots}I", _recv_exact(conn, 4 * n_slots)) if n_slots else ()
                if reply_delay_s > 0.0:
                    time.sleep(reply_delay_s)
                seed = tapes_by_q[q][tape_id]
                if cmd == 2:
                    # Worker-local delegation: execute adaptive tree locally in O(q), return 1 outcome bit
                    y_bit = (seed >> (q - 1)) & 1
                    conn.sendall(REP_HDR.pack(tape_id, 1, 1) + bytes([y_bit]))
                else:
                    bits = bytes(_eval_tape_bit(seed, q, sl) for sl in slots)
                    conn.sendall(REP_HDR.pack(tape_id, 1, len(bits)) + bits)
        except (EOFError, ConnectionResetError, OSError):
            pass
        finally:
            conn.close()

    threads: list[threading.Thread] = []
    srv.settimeout(0.2)
    while not stop_evt.is_set():
        try:
            conn, _ = srv.accept()
            th = threading.Thread(target=handle_conn, args=(conn,), daemon=True)
            th.start()
            threads.append(th)
        except socket.timeout:
            continue
        except OSError:
            break
    srv.close()
    for th in threads:
        th.join(timeout=1.0)
    if sys.platform == "win32":
        ctypes.windll.winmm.timeEndPeriod(1)


def _rpc_probe(sock: socket.socket, cmd: int, q: int, tape_id: int, slots: list[int]) -> bytes:
    payload = REQ_HDR.pack(cmd, q, tape_id, len(slots))
    if slots:
        payload += struct.pack(f"!{len(slots)}I", *slots)
    sock.sendall(payload)
    rep = _recv_exact(sock, REP_HDR.size)
    r_id, status, n_bits = REP_HDR.unpack(rep)
    assert r_id == tape_id and status == 1
    return _recv_exact(sock, n_bits) if n_bits else b""


# Exact 1-based preorder Plans A, B, C for q=4, b=6 (matching Figure 1 and Figure 2)
def _run_q4_balanced(sock: socket.socket, tape_id: int, plan_idx: int) -> tuple[bool, int | None, int]:
    """Run Plan A (0), B (1), or C (2) over real TCP; returns (complete, outcome_bit, reads)."""
    if plan_idx in (0, 1):
        b1 = [1, 2]
        bits1 = _rpc_probe(sock, 1, 4, tape_id, b1)
        # Note: in our preorder encoding, bit==0 goes left (node+1), bit==1 goes right (node+2^(h-1)).
        # Map cleanly: left branch (0) is slots 2..8, right branch (1) is slots 9..15.
        if bits1[0] == 0:
            b2 = [3, 4, 5] if bits1[1] == 0 else [6, 7, 8]
            bits2 = _rpc_probe(sock, 1, 4, tape_id, b2)
            # Determine terminal leaf outcome from bits2[0] (diag) -> bits2[1] (0) or bits2[2] (1)
            return True, (bits2[1] if bits2[0] == 0 else bits2[2]), 5
        else:
            b2 = [9, 10, 11, 12] if plan_idx == 0 else [9, 13, 14, 15]
            bits2 = _rpc_probe(sock, 1, 4, tape_id, b2)
            if plan_idx == 0:
                if bits2[0] == 0:
                    return True, (bits2[2] if bits2[1] == 0 else bits2[3]), 6
                return False, None, 6
            else:
                if bits2[0] == 1:
                    return True, (bits2[2] if bits2[1] == 0 else bits2[3]), 6
                return False, None, 6
    else:
        b1 = [1, 9]
        bits1 = _rpc_probe(sock, 1, 4, tape_id, b1)
        if bits1[0] == 0:
            # Early subtree expired!
            return False, None, 2
        b2 = [10, 11, 12] if bits1[1] == 0 else [13, 14, 15]
        bits2 = _rpc_probe(sock, 1, 4, tape_id, b2)
        return True, (bits2[1] if bits2[0] == 0 else bits2[2]), 5


def _run_q4_three_calls(sock: socket.socket, tape_id: int) -> tuple[bool, int | None, int]:
    """Three-batch 1+1+3 schedule (5 reads, 100% complete)."""
    b0 = _rpc_probe(sock, 1, 4, tape_id, [1])[0]
    node = 2 if b0 == 0 else 9
    b1 = _rpc_probe(sock, 1, 4, tape_id, [node])[0]
    sub = (node + 1) if b1 == 0 else (node + 4)
    bits = _rpc_probe(sock, 1, 4, tape_id, [sub, sub + 1, sub + 2])
    return True, (bits[1] if bits[0] == 0 else bits[2]), 5


def _run_interactive(sock: socket.socket, q: int, tape_id: int) -> tuple[bool, int | None, int]:
    """q sequential single-probe round trips (100% complete)."""
    node = 1
    h = q
    for step in range(q - 1):
        bit = _rpc_probe(sock, 1, q, tape_id, [node])[0]
        node = (node + 1) if bit == 0 else (node + (1 << (h - 1)))
        h -= 1
    y = _rpc_probe(sock, 1, q, tape_id, [node])[0]
    return True, y, q


def _run_q16_shifted_spine(
    sock: socket.socket,
    tape_id: int,
    sampler: orv.ShiftedSpineSampler,
    rng: random.Random,
) -> tuple[bool, int | None, int]:
    """Execute live O(q) Base-Seeded Shifted-Spine Lottery (q=16, b<=20) over real TCP sockets."""
    q = 16
    batch1, mode, payload = sampler.sample_schedule(q, rng)
    bits1 = _rpc_probe(sock, 1, q, tape_id, batch1)
    obs = dict(zip(batch1, bits1))
    cut = batch1[-1]

    # Walk down the diagnostic tree using observed batch-1 bits until reaching an unobserved slot or leaf
    node = 1
    h = q
    for step in range(q - 1):
        if node not in obs:
            break
        bit = obs[node]
        node = (node + 1) if bit == 0 else (node + (1 << (h - 1)))
        h -= 1
    else:
        if node in obs:
            return True, obs[node], len(batch1)

    entry = node
    if entry <= cut:
        return False, None, len(batch1)

    # Compute conditional Batch 2 slots from mode and entry frontier
    batch2: list[int] = []
    if mode == "spine":
        s0, d, masks = payload
        found = False
        for j in range(sampler.delta):
            u_j = s0 + j + (1 << (d - 1 - j))
            if entry == u_j:
                batch2 = sampler._canonical_xor_union(u_j, d - 1 - j, sampler.f_vals[j], masks[j])
                found = True
                break
        if not found:
            left_deep = s0 + sampler.delta + 1
            right_deep = s0 + sampler.delta + (1 << (d - 1 - sampler.delta))
            if entry == left_deep:
                batch2 = sampler._canonical_xor_union(left_deep, d - 1 - sampler.delta, sampler.f_vals[sampler.delta], masks[sampler.delta])
            elif entry == right_deep:
                batch2 = sampler._canonical_xor_union(right_deep, d - 1 - sampler.delta, sampler.f_vals[sampler.delta], masks[sampler.delta + 1])
    elif mode == "base":
        s0, d, plan = payload
        rel_entry = str(entry - s0)
        if rel_entry in plan["second"]:
            batch2 = [c + s0 for c in plan["second"][rel_entry]]

    if not batch2:
        return False, None, len(batch1)

    bits2 = _rpc_probe(sock, 1, q, tape_id, batch2)
    obs.update(zip(batch2, bits2))

    # Continue walking from (entry, h) using observed batch-2 bits
    cur = entry
    cur_h = h
    while cur_h > 1:
        if cur not in obs:
            return False, None, len(batch1) + len(batch2)
        bit = obs[cur]
        cur = (cur + 1) if bit == 0 else (cur + (1 << (cur_h - 1)))
        cur_h -= 1
    if cur in obs:
        return True, obs[cur], len(batch1) + len(batch2)
    return False, None, len(batch1) + len(batch2)


def benchmark_arm(
    ports: list[int],
    tapes: list[int],
    q: int,
    arm: str,
    streams_per_worker: int,
    incidents_per_stream: int,
    sampler: orv.ShiftedSpineSampler | None = None,
) -> dict:
    """Run one matched concurrent TCP block across len(ports) workers."""
    n_workers = len(ports)
    n_streams = n_workers * streams_per_worker
    total_attempts = n_streams * incidents_per_stream

    # Open persistent sockets first so connection setup is outside timed window
    socks: list[socket.socket] = []
    for s_idx in range(n_streams):
        port = ports[s_idx % n_workers]
        sk = socket.create_connection(("127.0.0.1", port))
        sk.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        socks.append(sk)

    barrier = threading.Barrier(n_streams + 1)
    lat_lists: list[list[float]] = [[] for _ in range(n_streams)]
    stats = [[0, 0] for _ in range(n_streams)]  # [complete, total_reads]

    def worker_stream(s_idx: int) -> None:
        sk = socks[s_idx]
        rng = random.Random(94017 + s_idx * 1009)
        lats = lat_lists[s_idx]
        comp = 0
        tot_reads = 0
        n_tapes = len(tapes)
        barrier.wait()
        for k in range(incidents_per_stream):
            tid = (s_idx * incidents_per_stream + k) % n_tapes
            expected_y = (tapes[tid] >> (q - 1)) & 1
            t0 = time.perf_counter()
            if arm == "worker_local":
                y = _rpc_probe(sk, 2, q, tid, [])[0]
                ok, ans, rds = True, y, q
            elif arm == "interactive":
                ok, ans, rds = _run_interactive(sk, q, tid)
            elif arm == "q4_three":
                ok, ans, rds = _run_q4_three_calls(sk, tid)
            elif arm == "q4_balanced":
                ok, ans, rds = _run_q4_balanced(sk, tid, rng.randrange(3))
            elif arm == "q16_spine":
                assert sampler is not None
                ok, ans, rds = _run_q16_shifted_spine(sk, tid, sampler, rng)
            else:
                raise ValueError(arm)
            lats.append((time.perf_counter() - t0) * 1000.0)
            tot_reads += rds
            if ok:
                assert ans == expected_y, f"Exactness mismatch on arm={arm}, tid={tid}"
                comp += 1
        stats[s_idx][0] = comp
        stats[s_idx][1] = tot_reads

    with ThreadPoolExecutor(max_workers=n_streams) as pool:
        futs = [pool.submit(worker_stream, i) for i in range(n_streams)]
        barrier.wait()
        t_start = time.perf_counter()
        for f in futs:
            f.result()
        elapsed = time.perf_counter() - t_start

    for sk in socks:
        sk.close()

    all_lats = np.array([x for sub in lat_lists for x in sub], dtype=float)
    total_comp = sum(x[0] for x in stats)
    total_reads = sum(x[1] for x in stats)
    return {
        "workers": n_workers,
        "streams": n_streams,
        "attempts": total_attempts,
        "complete": total_comp,
        "complete_pct": 100.0 * total_comp / total_attempts,
        "mean_reads": total_reads / total_attempts,
        "elapsed_s": elapsed,
        "attempts_per_sec": total_attempts / elapsed,
        "complete_per_sec": total_comp / elapsed,
        "p50_ms": float(np.percentile(all_lats, 50)),
        "p95_ms": float(np.percentile(all_lats, 95)),
    }


def main() -> None:
    # Build base-seeded O(q) Shifted-Spine sampler for q=16 using certified d<=8 base covers
    cert8 = json.loads(Path("crossover_d4_q8.json").read_text())
    base_certs = {}
    for d in (5, 6, 7, 8):
        base_certs[d] = orv.certify_preorder_for_depth(d, delta=4, limit=600, reuse_cert=(cert8 if d == 8 else None))
    sampler16 = orv.ShiftedSpineSampler(max_q=16, delta=4, base_certs=base_certs)

    rng_tapes = np.random.default_rng(94017)
    tapes_q4 = [int(x) for x in rng_tapes.integers(0, 1 << 4, size=4096)]
    tapes_q16 = [int(x) for x in rng_tapes.integers(0, 1 << 16, size=4096)]

    # Start 8 independent OS worker processes once and test W in {1, 2, 4, 8}
    # Use 1.0 ms reply delay per batch (matching Table 4)
    reply_delay_s = 0.001
    port_q: mp.Queue = mp.Queue()
    tapes_by_q = {4: tapes_q4, 16: tapes_q16}
    procs = []
    ports = []

    print("Spawning 8 independent OS TCP worker processes...", flush=True)
    for _ in range(8):
        p = mp.Process(target=_worker_main, args=(port_q, tapes_by_q, reply_delay_s))
        p.start()
        ports.append(port_q.get(timeout=15))
        procs.append(p)

    results = {"q4_scaling": [], "q16_scaling": [], "reply_delay_ms": 1.0, "streams_per_worker": 4}
    try:
        # Workload 1: q=4 (b=6) across W in {1, 2, 4, 8} workers (4 streams/worker -> 4, 8, 16, 32 streams)
        print("\n=== Q=4 CONCURRENT TCP SCALING (W = 1, 2, 4, 8 WORKERS; 1 ms reply delay) ===", flush=True)
        for W in (1, 2, 4, 8):
            for arm in ("interactive", "q4_three", "q4_balanced", "worker_local"):
                r = benchmark_arm(ports[:W], tapes_q4, 4, arm, streams_per_worker=4, incidents_per_stream=320)
                r["arm"] = arm
                results["q4_scaling"].append(r)
                print(
                    f"  W={W} ({r['streams']:2d} streams) | {arm:13s} | "
                    f"att/s={r['attempts_per_sec']:8.1f} | comp/s={r['complete_per_sec']:8.1f} | "
                    f"p95={r['p95_ms']:5.2f}ms | reads={r['mean_reads']:.2f}",
                    flush=True,
                )

        # Workload 2: Deep q=16 (b=20, delta=4) live O(q) Shifted-Spine TCP scaling across W in {1, 2, 4, 8}
        print("\n=== Q=16 DEEP-TREE CONCURRENT TCP SCALING (W = 1, 2, 4, 8 WORKERS; 1 ms reply delay) ===", flush=True)
        for W in (1, 2, 4, 8):
            for arm in ("interactive", "q16_spine", "worker_local"):
                inc = 100 if arm == "interactive" else 320
                r = benchmark_arm(
                    ports[:W], tapes_q16, 16, arm,
                    streams_per_worker=4, incidents_per_stream=inc, sampler=sampler16
                )
                r["arm"] = arm
                results["q16_scaling"].append(r)
                print(
                    f"  W={W} ({r['streams']:2d} streams) | {arm:13s} | "
                    f"att/s={r['attempts_per_sec']:8.1f} | comp/s={r['complete_per_sec']:8.1f} | "
                    f"p95={r['p95_ms']:5.2f}ms | reads={r['mean_reads']:.2f}",
                    flush=True,
                )
    finally:
        # Cleanly shut down all 8 worker processes
        for port in ports:
            try:
                sk = socket.create_connection(("127.0.0.1", port), timeout=2.0)
                sk.sendall(REQ_HDR.pack(255, 0, 0, 0))
                sk.close()
            except OSError:
                pass
        for p in procs:
            p.join(timeout=3.0)
            if p.is_alive():
                p.terminate()

    Path("worker_scaling_results.json").write_text(json.dumps(results, indent=2) + "\n")
    print("\nSaved worker_scaling_results.json (100% exactness verified)", flush=True)


if __name__ == "__main__":
    main()
