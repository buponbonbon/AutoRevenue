import itertools
import random
import unittest

from research.envelope import compile_envelope, list_plan
from research.parallel import execute
from research.scheduler import Resources, Route, Task, World


def job(name, cap, d, parents=(), backup=None):
    return Task(name, 1, (
        Route("primary", cap, Resources(d, 0, 0)),
        Route("fallback", "isolated", Resources(backup or d, 0, 0)),
    ), parents)


def fixture(plan, fault=None, invalid=()):
    return World(
        frozenset() if fault is None else frozenset([fault]),
        {t.id: "synthetic-output/" + t.id for t in plan.tasks},
        frozenset(invalid),
    )


def indices(plan, *names):
    return frozenset(i for i, t in enumerate(plan.tasks) if t.id in names)


def coupled(duration, span):
    return list_plan((
        job("a", "q", 2), job("b", "q", 2), job("c", "r", duration),
        job("d", "r", duration, ("b",)), job("e", "other", span),
    ), 5)


class TestIncidentEnvelopes(unittest.TestCase):
    def test_nominal_slack_can_delay_a_different_incident(self):
        plan = coupled(10, 15)
        env = compile_envelope(plan)
        self.assertEqual(env.pinned, indices(plan, "b"))
        self.assertFalse(env.gates)
        self.assertEqual(execute(plan, fixture(plan), env.pinned).makespan, 15)
        world = fixture(plan, "r")
        self.assertEqual(execute(plan, world, env.pinned).makespan, 24)
        self.assertEqual(execute(plan, world, env.gates).makespan, 22)

    def test_avoided_descendant_attempt_makes_an_extra_gate_safe(self):
        plan = coupled(3, 7)
        env = compile_envelope(plan)
        self.assertEqual(env.conservative, indices(plan, "d"))
        self.assertEqual(env.gates, indices(plan, "b", "d"))
        world = fixture(plan, "q")
        self.assertEqual(execute(plan, world, env.conservative).failed_effort, 4)
        self.assertEqual(execute(plan, world, env.gates).failed_effort, 2)
        self.assertEqual(execute(plan, fixture(plan, "r"), env.gates).makespan, 7)

    def test_feedback_before_same_tick_launch_and_failed_try_charged(self):
        p = list_plan((job("a", "q", 2), job("b", "q", 2, ("a",)), job("c", "q", 2)), 2)
        r = execute(p, fixture(p, "q"), single_flight=True)
        self.assertEqual(r.failed_effort, 2)
        self.assertEqual(r.used, Resources(8, 0, 0))
        self.assertEqual(r.verified_value, 3)
        self.assertEqual(sum(a.route == 0 for a in r.attempts), 1)
        self.assertEqual(execute(p, fixture(p, "q"), local=True).failed_effort, 6)
        parallel = list_plan((job("a", "q", 2), job("b", "q", 2)), 2)
        slow = execute(parallel, fixture(parallel), single_flight=True)
        self.assertGreater(slow.makespan, parallel.makespan)

    def test_budget_reservations_and_invalid_evidence_do_not_unlock_children(self):
        task = Task("a", 3, (
            Route("primary", "x", Resources(5, 1, 1)),
            Route("fallback", "safe", Resources(7, 1, 1)),
        ))
        p = list_plan((task, job("b", "x", 2, ("a",)), job("c", "y", 3)), 2)
        bad = fixture(p, invalid=(("a", "primary"), ("a", "fallback")))
        r = execute(p, bad)
        self.assertEqual(r.verified, {"c"})
        self.assertEqual(r.failed_effort, 12)
        limited = execute(p, bad, budget=Resources(8, 1, 1))
        self.assertEqual(limited.used, Resources(8, 1, 1))
        self.assertEqual(limited.verified, {"c"})
        for b in (Resources(30, 0, 1), Resources(30, 1, 0), Resources(4, 1, 1)):
            self.assertEqual(execute(p, fixture(p), budget=b).verified, {"c"})
        self.assertEqual(execute(p, fixture(p), deadline=4).verified, {"c"})

    def test_bounded_skip_unblocks_worker_not_logical_dependency(self):
        p = list_plan((job("a", "q", 6), job("b", "q", 1, ("a",)), job("c", "q", 2)), 1)
        for kw in ({}, {"single_flight": True}):
            r = execute(p, fixture(p), budget=Resources(2, 0, 0), **kw)
            self.assertEqual(r.verified, {"c"})

    def test_inputs_are_not_silently_misinterpreted(self):
        t = job("a", "q", 2)
        for tasks, workers in (((t,), 0), ((), 1), ((t, t), 2),
                               ((job("b", "isolated", 1),), 1)):
            with self.assertRaises(ValueError):
                list_plan(tasks, workers)
        p = list_plan((t,), 1)
        with self.assertRaises(ValueError):
            execute(p, fixture(p), elapsed={(0, 0): 3}, deadline=2)

    def test_every_wait_subset_against_same_information_oracle(self):
        """No recurrence reused: evaluate all policies via the event loop."""
        rng = random.Random(718)
        for _ in range(100):
            n = rng.randrange(3, 9)
            tasks = tuple(
                job(str(i), rng.choice("abc"), rng.randint(1, 8),
                    tuple(str(p) for p in range(i) if rng.random() < 0.22),
                    backup=rng.randint(1, 12))
                for i in range(n)
            )
            plan = list_plan(tasks, rng.randint(1, 6))
            env = compile_envelope(plan)
            self.assertLessEqual(env.conservative, env.gates)
            self.assertLessEqual(env.gates, env.pinned)
            refs = {f: execute(plan, fixture(plan, f)) for f in plan.first}
            self.assertEqual(env.deadlines, {f: r.makespan for f, r in refs.items()})
            for f, ref in refs.items():
                actual = execute(plan, fixture(plan, f), env.gates)
                self.assertEqual(len(actual.verified), n)
                self.assertLessEqual(actual.makespan, ref.makespan)
                expected = sum(
                    plan.tasks[i].routes[0].cost.effort for i in env.exposed - env.gates
                    if plan.tasks[i].routes[0].capability == f
                )
                self.assertEqual(actual.failed_effort, expected)
                self.assertEqual(actual.used.effort, ref.used.effort - ref.failed_effort + expected)
            choices = sorted(env.exposed - set(plan.first.values()))
            union = set()
            for k in range(len(choices) + 1):
                for subset in itertools.combinations(choices, k):
                    gates = frozenset(subset)
                    ok = execute(plan, fixture(plan), gates)
                    ends = {a.index: a.end for a in ok.attempts}
                    if ok.makespan > plan.makespan or any(
                        ends[p] != plan.report[p] for p in plan.first.values()
                    ):
                        continue
                    if all(execute(plan, fixture(plan, f), gates).makespan <= ref.makespan
                           for f, ref in refs.items()):
                        union.update(gates)
            self.assertEqual(env.gates, union)

