import itertools
import random
import unittest
from concurrent.futures import Future

from research.placement import Placement, choose, recovery_completion, snapshot
from research.placement_bench import execute, fixture, shape
from research.placement_certificate import envelope
from dataclasses import replace
from research.worker_bench import worker


class ImmediatePool:
    def submit(self, executor, arg):
        f = Future()
        f.set_result(executor(arg))
        return f


def sample(seed):
    rng = random.Random(seed)
    duration = tuple(tuple(rng.randrange(1, 32) for _ in range(4)) for _ in range(5))
    tail = tuple(rng.randrange(30) for _ in range(5))
    return Placement(duration, tail, duration, (0, 0, 1, 1), 64, 8)


class PlacementTests(unittest.TestCase):
    def test_recovery_matches_discrete_time_oracle_with_idle(self):
        # One recovery worker may be faster for both jobs. Idling can be
        # needed if one early-release job would delay a critical later job.
        data = Placement(((3, 10), (1, 10)), (1, 9), ((3, 10), (1, 10)), (0, 1), 90, 4)
        for born in ((0, 0), (0, 2), (2, 0)):
            finishes = []
            for a, b in itertools.product(range(13), repeat=2):
                if a < born[0] or b < born[1] or not (a + 3 <= b or b + 1 <= a):
                    continue
                finishes.append(max(a + 4, b + 10))
            actual = recovery_completion(data, ((0, 0),), tuple(enumerate(born)), 0)
            self.assertEqual(actual, min(finishes))

    def test_minimax_defends_same_wave_without_sacrificing_best_cardinality(self):
        strict = 0
        for seed in range(100):
            data = sample(seed)
            snapshot_args = (data, (0, 1, 2, 3, 4), (0, 1, 2, 3), (), frozenset(), (0, 0))
            baseline, expected, robust = (choose(*snapshot_args, p) for p in ("nominal", "mean", "robust"))
            self.assertEqual(len(robust.placement), len(baseline.placement))
            self.assertEqual(len(robust.placement), len(expected.placement))
            self.assertLessEqual(robust.healthy * 100, 108 * baseline.healthy)
            self.assertLessEqual(max(robust.incidents), max(expected.incidents))
            self.assertLessEqual(max(robust.reserved), data.cap)
            strict += max(robust.incidents) < max(expected.incidents)
        self.assertGreater(strict, 0)

    def test_pruning_preserves_every_tie_and_worker_assignment(self):
        for seed in range(125, 205):
            data = sample(seed)
            args = (data, (0, 1, 2, 3, 4), (0, 2, 3),
                    ((4, 1, 12),), frozenset(), (13, 0))
            eager, exact = (choose(*args, mode) for mode in ("robust", "pruned"))
            self.assertEqual(eager, exact)

    def test_box_corners_bound_random_mixed_duration_errors(self):
        rng = random.Random(815)
        data = sample(91)
        picked = choose(data, (0, 1, 2, 3, 4), (0, 1, 2, 3), (), frozenset(), (0, 0), "pruned")
        box = envelope(data, picked.placement, (), (0, 0), 11)
        def jitter(t):
            return rng.randrange(t * 89 // 100, (t * 111 + 99) // 100 + 1)
        for _ in range(120):
            realized = replace(data, duration=tuple(tuple(map(jitter, row)) for row in data.duration),
                               feedback=jitter(data.feedback), tail=tuple(map(jitter, data.tail)))
            result = snapshot(realized, picked.placement, (), frozenset(), (0, 0), scenarios=True)
            self.assertLessEqual(box.nominal[0], result.healthy)
            self.assertLessEqual(result.healthy, box.nominal[1])
            self.assertLessEqual(box.worst_incident[0], max(result.incidents))
            self.assertLessEqual(max(result.incidents), box.worst_incident[1])

    def test_masked_worker_never_used_and_cap_is_shared(self):
        data = sample(91)
        masked = choose(data, (0, 1, 2), (0, 1, 2, 3), (), frozenset((0,)), (0, 0), "robust")
        self.assertTrue(masked.placement)
        self.assertEqual(masked.incidents, ())
        self.assertTrue(all(w >= 2 for _, w in masked.placement))
        for policy in ("nominal", "spread", "mean", "robust"):
            book = choose(data, (0, 1, 2, 3), (0, 1, 2, 3), (), frozenset(), (63, 63), policy)
            self.assertLessEqual(max(book.reserved), 64)

    def test_full_coordinator_does_not_unlock_until_verified_or_risk_more_than_cap(self):
        graph = (("a", 4, ()), ("b", 5, ("a",)), ("c", 3, ()), ("d", 5, ("b", "c")))
        prepared = fixture(graph, 41, 2300)
        for policy in ("nominal", "spread", "mean", "robust"):
            r = execute([ImmediatePool() for _ in range(4)], prepared, "initial1", 41, policy)
            self.assertEqual(r.completed, 4)
            self.assertLessEqual(r.max_domain_charge, prepared.data.cap)
            self.assertLessEqual(r.failed_rounds, prepared.data.cap)

    def test_synthetic_shapes_obey_ancestry_and_are_deterministic(self):
        for name in ("lane", "join", "layers", "mixed", "fork"):
            rows = shape(name, 36, 300)
            self.assertEqual(rows, shape(name, 36, 300))
            for task, _, parents in rows:
                self.assertTrue(all(int(p) < int(task) for p in parents))
