import unittest
from graphlib import CycleError

from research.pilot import report
from research.scheduler import Policy, Resources, Route, Task, World, run


class TestResearchScheduler(unittest.TestCase):
    def test_shared_observation_avoids_duplicate_blocked_attempts(self):
        cases = {case["case"]: case["policies"] for case in report()["cases"]}
        outage = cases["shared-outage"]
        local = outage["local_greedy"]
        shared = outage["shared_only"]
        self.assertGreater(local["blocker_attempts"], 1)
        self.assertEqual(shared["blocker_attempts"], 1)
        self.assertGreater(shared["verified_value"], local["verified_value"])
        self.assertEqual(
            cases["shared-available"]["local_greedy"],
            cases["shared-available"]["shared_only"],
        )

    def test_invalid_artifact_leaves_child_locked(self):
        prepare = Task("prepare", 1, (Route("wrong", "cpu", Resources(1, 0, 0)),))
        report_task = Task("report", 10, (Route("build", "cpu", Resources(1, 0, 0)),), ("prepare",))
        world = World(
            frozenset(),
            {"prepare": "synthetic-output/prepare", "report": "synthetic-output/report"},
            frozenset({("prepare", "wrong")}),
        )
        result = run((prepare, report_task), Resources(2, 0, 0), world, Policy(True, True))
        self.assertEqual([e.outcome for e in result.events], ["invalid_evidence"])
        self.assertEqual(result.verified_tasks, ())
        self.assertEqual(result.remaining, Resources(1, 0, 0))
        self.assertEqual(result.stop_reason, "no_feasible_action")

    def test_all_resource_dimensions_apply_before_attempt(self):
        task = Task("export", 10, (
            Route("paid", "vendor", Resources(1, 1, 0)),
            Route("approved-review", "review", Resources(1, 0, 1)),
            Route("local", "cpu", Resources(2, 0, 0)),
        ))
        world = World(frozenset(), {"export": "synthetic-output/export"})
        result = run((task,), Resources(2, 0, 0), world, Policy())
        self.assertEqual([e.route for e in result.events], ["local"])
        self.assertEqual(result.stop_reason, "all_verified")
        self.assertEqual(result.remaining, Resources(0, 0, 0))

    def test_failed_attempt_charges_budget_before_fallback(self):
        task = Task("export", 10, (
            Route("gateway", "gateway", Resources(1, 0, 0)),
            Route("local", "cpu", Resources(2, 0, 0)),
        ))
        world = World(frozenset({"gateway"}), {"export": "synthetic-output/export"})
        result = run((task,), Resources(2, 0, 0), world, Policy(share_blockers=True))
        self.assertEqual([e.route for e in result.events], ["gateway"])
        self.assertEqual(result.remaining, Resources(1, 0, 0))
        self.assertEqual(result.verified_value, 0)

    def test_rejects_cyclic_workflow(self):
        tasks = (Task("a", 1, (), ("b",)), Task("b", 1, (), ("a",)))
        world = World(frozenset(), {"a": "synthetic-output/a", "b": "synthetic-output/b"})
        with self.assertRaises(CycleError):
            run(tasks, Resources(1, 0, 0), world, Policy())
