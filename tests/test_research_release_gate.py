import itertools
import math
import random
import unittest

from research.release_gate import PivotalExposure, tail_box
from research.release_sim import virtual
from research.worker_bench import make_plan, make_scenario, quantile


class ReleaseGateTests(unittest.TestCase):
    def test_refresh_only_when_it_can_change_admission(self):
        lazy = PivotalExposure(10, "lazy")
        older, newer = lazy.admit(6), lazy.admit(2)
        lazy.observe(newer, True)
        self.assertTrue(lazy.may_admit(3))
        self.assertEqual(lazy.refreshes, 0)
        self.assertTrue(lazy.may_admit(9))
        self.assertEqual(lazy.refreshes, 1)
        self.assertIn(older, lazy.pending)
        self.assertEqual(lazy.used, 0)
        lazy.admit(9)
        self.assertFalse(lazy.may_admit(2))
        lazy.observe(older, True)
        self.assertEqual(lazy.used, 9)

    def test_memory_not_episode_length_when_no_pressure(self):
        ledger = PivotalExposure(2, "lazy")
        for _ in range(1024):
            ledger.observe(ledger.admit(1), True)
        self.assertEqual(ledger.used, 0)
        self.assertFalse(ledger._ordered)
        self.assertEqual(ledger.refreshes, 0)

    def test_lazy_matches_eager_and_only_conservative_cache(self):
        rng = random.Random(4403)
        for _ in range(250):
            lazy, eager = PivotalExposure(15, "lazy"), PivotalExposure(15, "eager")
            cutoff = rng.randrange(2, 10)
            for _ in range(70):
                charge = rng.randrange(1, 9)
                self.assertEqual(lazy.may_admit(charge), eager.may_admit(charge))
                self.assertGreaterEqual(lazy.used, eager.used)
                if lazy.may_admit(charge) and rng.random() < .7:
                    self.assertEqual(lazy.admit(charge), eager.admit(charge))
                elif lazy.pending:
                    i = rng.choice(tuple(lazy.pending))
                    lazy.observe(i, i < cutoff)
                    eager.observe(i, i < cutoff)

    def test_pair_trace_diagnostic_not_only_final_span(self):
        rng = random.Random(291)
        for k in range(60):
            graph = [(str(i), rng.randrange(1, 100),
                      tuple(str(j) for j in range(i) if rng.random() < .09))
                     for i in range(8)]
            plan = make_plan(graph, 2, 3, k)
            for case in ("healthy", "short", "onset", "skew"):
                jobs = make_scenario(plan, k, case)
                rolling, eager, lazy = (virtual(plan, jobs, 3400, m)
                                        for m in ("rolling", "eager", "lazy"))
                self.assertEqual(eager, lazy)
                self.assertEqual(bool(rolling.pivotal), rolling.events != lazy.events)
                self.assertLessEqual(rolling.pivot_floor_ns, lazy.span_ns)
                self.assertLessEqual(rolling.pivot_floor_ns, rolling.span_ns)

    def test_tail_box_tight_against_exhaustive_unknown_latencies(self):
        for n in range(1, 5):
            retained = tuple(range(2, 2 + n))
            for m in range(4):
                for p in (0.5, 0.8, 0.95):
                    possibilities = [quantile(retained + extra, p)
                                     for extra in itertools.product((0, math.inf), repeat=m)]
                    self.assertEqual(tail_box(retained, m, percentile=p),
                                     (min(possibilities), max(possibilities)))
