import random
import unittest
from concurrent.futures import Future
from threading import Event

from research.continuation import charge, form_wave, nominal_heads
from research.continuation_bench import Payload, consume, execute, resized, setup
from research.continuation_data import parse
from research.placement import Placement, choose
from research.placement_bench import fixture


def model(cap=12, rounds=((6, 6, 6, 6),) * 4):
    n = len(rounds)
    return Placement(rounds, tuple(0 for _ in range(n)), rounds, (0, 0, 1, 1), cap, 1)


class Immediate:
    def submit(self, f, arg):
        answer = Future()
        answer.set_result(f(arg))
        return answer


class ContinuationTests(unittest.TestCase):
    def test_max_charge_strictly_enlarges_feasible_batch(self):
        d = model()
        # Two exclusive chains, both headed on different workers in one domain.
        heads = ((0, 0), (2, 1))
        ps = ((), (0,), (), (2,))
        cs = ((1,), (), (3,), ())
        args = (d, heads, (0, 2), ps, cs, frozenset(), frozenset(), (0, 0),
                (0, 0, 0, 0), frozenset(), 1)
        conservative = form_wave(*args, "paced_sum")
        capped = form_wave(*args, "guard_max")
        self.assertEqual([p.tasks for p in conservative], [(0,), (2,)])
        self.assertEqual([p.tasks for p in capped], [(0, 1), (2, 3)])
        self.assertEqual(sum(p.booked for p in capped), 12)
        self.assertEqual(charge(d, 0, (0, 1), True), 12)

    def test_external_fanout_and_unproved_parent_block_continuation(self):
        d = model(cap=100)
        heads = ((0, 0),)
        base = (d, heads, (0,), ((), (0,), (0,), ()), ((1, 2), (), (), ()),
                frozenset(), frozenset(), (0, 0), (0, 0, 0, 0), frozenset(), 1)
        self.assertEqual(form_wave(*base, "fixed_max")[0].tasks, (0,))
        base = (d, heads, (0,), ((), (0, 3), (), ()), ((1,), (), (), (1,)),
                frozenset(), frozenset(), (0, 0), (0, 0, 0, 0), frozenset(), 1)
        self.assertEqual(form_wave(*base, "fixed_max")[0].tasks, (0,))

    def test_worker_stops_on_first_failed_admission(self):
        events = (Event(), Event())
        setup(events)
        _, reports = consume(Payload(((0, 3), (1, 3), (2, 3)), 0, 0, 0, 0))
        self.assertEqual(reports, ((0, None, 3),))
        events[0].set()
        _, reports = consume(Payload(((0, 3), (1, 3)), 0, 0, 0, 0))
        self.assertEqual(reports, ())

    def test_recall_releases_only_the_unstarted_suffix(self):
        closed = (Event(), Event())
        recall = (Event(), Event(), Event(), Event())
        setup(closed, recall=recall, slot=0)
        recall[0].set()
        _, reports = consume(Payload(((0, 3), (1, 3), (2, 3)), 0, -1, 0, 0))
        self.assertEqual(reports, ((0, 1, 3),))

    def test_all_variants_recover_and_verify_exactly_once_under_cap(self):
        graph = (("a", 4, ()), ("b", 5, ("a",)), ("c", 3, ()), ("d", 5, ("b", "c")))
        plan = resized(fixture(graph, 60, 2300), 60, 2300, 1000, "varied")
        for mode in ("single", "fixed_max", "guard_max", "paced_sum", "paced_max"):
            events = (Event(), Event())
            setup(events)
            result = execute([Immediate() for _ in range(4)], events, plan, mode, "initial0", 60, 1000)
            self.assertEqual(result.completed, 4)
            self.assertLessEqual(result.peak, plan.data.cap)
            self.assertLessEqual(result.failed_rounds, plan.data.cap)

    def test_exact_cheap_nominal_agrees_with_general_matching(self):
        rng = random.Random(398)
        for _ in range(150):
            d = model(14, tuple(tuple(rng.randrange(1, 15) for _ in range(4)) for _ in range(5)))
            book = (rng.randrange(15), rng.randrange(15))
            args = (d, (0, 1, 2, 3), (0,), ((4, 3, 8),), frozenset(), book)
            self.assertEqual(nominal_heads(*args), choose(*args, "nominal").placement)

    def test_balanced_probe_only_spends_nominal_head_slack(self):
        d = model(100, ((12,)*4, (23,)*4, (4,)*4))
        ps = ((), (), ())
        cs = ((), (), ())
        args = (d, ((0, 0), (1, 2)), (0, 1, 2), ps, cs, frozenset(), frozenset(),
                (0, 0), (0, 0, 0, 0), frozenset(), 1)
        self.assertEqual(form_wave(*args, "paced_max", cold=frozenset({0}))[0].tasks, (2, 0))
        self.assertEqual(form_wave(*args, "guard_max", cold=frozenset({0}))[0].tasks, (0, 2))

    def test_psplib_parser_drops_only_zero_cost_dummies(self):
        raw = """PRECEDENCE RELATIONS:
1 1 1 2
2 1 1 3
3 1 1 4
4 1 0
REQUESTS/DURATIONS:
1 1 0 0
2 1 3 1
3 1 7 1
4 1 0 0
RESOURCEAVAILABILITIES:
"""
        self.assertEqual(parse(raw), (("2", 3000, ()), ("3", 7000, ("2",))))
