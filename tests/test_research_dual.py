import itertools
import random
import unittest

from research.dual import decide, Exposure, one_route_deadline, select_wave
from research.envelope import list_plan
from research.scheduler import Resources, Route, Task
from research.worker_bench import Job, worker


class ExposureTests(unittest.TestCase):
    def test_only_confirmed_in_order_state_releases_exposure_not_worker_slots(self):
        led = Exposure(9, early_credit=True)
        first, second = led.admit(5), led.admit(3)
        with self.assertRaises(ValueError):
            led.admit(2)
        led.observe(second, True)
        self.assertEqual(led.used, 0)
        self.assertIn(first, led.pending)
        third = led.admit(9)
        self.assertGreater(third, led.watermark)
        led.observe(third, False)
        with self.assertRaises(ValueError):
            led.admit(1)
        led.observe(first, True)
        with self.assertRaises(ValueError):
            led.observe(first, True)

    def test_contradiction_rejected(self):
        a = Exposure(4, True)
        x, y = a.admit(2), a.admit(2)
        a.observe(y, True)
        with self.assertRaisesRegex(ValueError, "contradicts"):
            a.observe(x, False)

    def test_watermark_matches_worst_consistent_failure_prefix(self):
        for weights in ((1, 2, 4, 8), (3, 2, 1, 2, 3)):
            n = len(weights)
            for observed in range(1 << n):
                a = Exposure(sum(weights), True)
                for w in weights:
                    a.admit(w)
                verified = [i + 1 for i in range(n) if (1 << i) & observed]
                for i in reversed(verified):
                    a.observe(i, True)
                candidates = [sum(w for i, w in a.pending.items() if i >= f)
                              for f in range(1, n + 2) if all(i < f for i in verified)]
                self.assertEqual(a.used, max(candidates))

    def test_hidden_onset_and_out_of_order_reports(self):
        rng = random.Random(739)
        for mode in (False, True):
            for _ in range(150):
                a = Exposure(16, mode)
                cutoff, failed, calls = rng.randrange(1, 15), 0, 0
                for _ in range(35):
                    charge = rng.randrange(1, 7)
                    if a.first_failed is None and a.used + charge <= 16 and rng.random() < 0.8:
                        calls += 1
                        a.admit(charge)
                        if calls >= cutoff:
                            failed += charge
                    elif a.pending:
                        i = rng.choice(tuple(a.pending))
                        a.observe(i, i < cutoff)
                    self.assertLessEqual(failed, 16)


class AdmissionTests(unittest.TestCase):
    def test_reserve_retry_window_or_backup(self):
        kwargs = dict(finish=40, primary=15, backup=13, status="unknown",
                      reserved=1, risk=2, cap=5, live=1, try_parallel=True)
        self.assertEqual(decide(now=12, **kwargs).choice, "primary")
        held = decide(now=13, **kwargs)
        self.assertEqual(held.choice, "hold")
        self.assertEqual(held.wake, 27)
        self.assertEqual(decide(now=27, **kwargs).choice, "backup")
        self.assertEqual(decide(now=1, **{**kwargs, "status": "failed"}).choice, "backup")
        self.assertEqual(decide(now=1, **{**kwargs, "reserved": 4, "live": 0}).choice, "backup")

    def test_reverse_deadline_respects_worker_and_logical_edges(self):
        routes = (Route("a", "d", Resources(2, 0, 0)), Route("b", "safe", Resources(2, 0, 0)))
        p = list_plan((Task("a", 1, routes), Task("b", 1, routes),
                       Task("j", 1, routes, ("a", "b"))), 2)
        primary, backup = (4, 3, 5), (6, 4, 5)
        horizon = one_route_deadline(p, primary, backup, 11)
        for i, parents in enumerate(p.predecessors):
            for j in parents:
                self.assertLessEqual(horizon.finish[j], horizon.finish[i] - max(primary[i], backup[i]))
        with self.assertRaises(ValueError):
            one_route_deadline(p, primary, backup, 10)

    def test_wave_exact_even_when_density_greedy_loses(self):
        selected = select_wave(((0, 3, 5), (1, 2, 3), (2, 2, 3)), 4)
        self.assertEqual(selected, {1, 2})
        rng = random.Random(395)
        for _ in range(120):
            cases = tuple((i, rng.randrange(1, 10), rng.randrange(1, 20)) for i in range(7))
            cap = rng.randrange(15)
            got = select_wave(cases, cap)
            expected = max(sum(value for _, _, value in group)
                           for n in range(len(cases) + 1) for group in itertools.combinations(cases, n)
                           if sum(cost for _, cost, _ in group) <= cap)
            self.assertEqual(sum(value for i, _, value in cases if i in got), expected)
            self.assertLessEqual(sum(cost for i, cost, _ in cases if i in got), cap)

    def test_worker_failure_is_not_verified_as_success(self):
        self.assertEqual(worker(Job(20, 0, True, 7))[1], None)
        self.assertEqual(worker(Job(20, 0, False, 7))[1], 7)
