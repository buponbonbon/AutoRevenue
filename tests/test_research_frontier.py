import hashlib
import itertools
import json
import random
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from research.envelope import compile_envelope, list_plan
from research.frontier import Profile, repair
from research.parallel import execute
from research.profiles import profiles
from research.replay import read_graph, workload
from research.scheduler import World


def fixture_plan():
    lengths = (2, 1, 6, 8, 7, 4, 11)
    graph = [(str(i), d, ()) for i, d in enumerate(lengths)]
    jobs = workload(graph, 2, 0)
    return list_plan(tuple(
        replace(t, routes=(replace(t.routes[0], capability=key), t.routes[1]))
        for t, key in zip(jobs, "aababba")
    ), len(jobs))


class TestFiniteProfiles(unittest.TestCase):
    def test_repair_does_not_report_a_truncated_search_as_exact(self):
        plan = fixture_plan()
        panel = profiles(plan)
        limited = repair(plan, panel, 1)
        complete = repair(plan, panel)
        self.assertEqual(complete.weight, 10)
        self.assertTrue(complete.exact)
        self.assertFalse(limited.exact)
        self.assertLessEqual(limited.weight, complete.weight)
        self.assertGreaterEqual(limited.upper_bound, complete.weight)
        self.assertEqual(limited.explored, 1)
        with self.assertRaises(ValueError):
            repair(plan, (Profile(frozenset(("missing",))),))
        with self.assertRaises(ValueError):
            repair(plan, (Profile(elapsed={(0, 2): 1}),))

    def test_binding_conflict_pruning_matches_all_subsets(self):
        rng = random.Random(218)
        for index in range(35):
            graph = [(str(i), rng.randint(1, 10),
                      tuple(str(j) for j in range(i) if rng.random() < 0.08))
                     for i in range(7)]
            plan = list_plan(workload(graph, 2, index), rng.randint(3, 7))
            panel = profiles(plan)
            envelope = compile_envelope(plan)
            result = repair(plan, panel, max_states=128)
            self.assertTrue(result.exact)
            expected = {t.id: "synthetic-output/" + t.id for t in plan.tasks}
            cases = []
            for s in (*panel, Profile(), *(Profile(frozenset([d])) for d in plan.first)):
                world = World(s.failed, expected)
                cases.append((world, s.elapsed, execute(plan, world, elapsed=s.elapsed)))
            valid = {}
            for k in range(len(envelope.gates) + 1):
                for combo in itertools.combinations(envelope.gates, k):
                    subset = frozenset(combo)
                    for world, clock, ref in cases:
                        run = execute(plan, world, subset, elapsed=clock)
                        if (run.makespan > ref.makespan or not run.used.fits(ref.used)
                                or run.verified != ref.verified):
                            break
                    else:
                        valid[subset] = sum(plan.tasks[i].routes[0].cost.effort for i in subset)
            self.assertIn(result.gates, valid)
            self.assertEqual(max(valid.values()), result.weight)
            self.assertEqual(valid[result.gates], result.weight)

    def test_hash_and_edges_checked_before_simulation(self):
        data = {"workflow": {
            "specification": {"tasks": [{"id": "i", "parents": [], "children": []}]},
            "execution": {"tasks": [{"id": "i", "runtimeInSeconds": 0}]},
        }}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "toy.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            self.assertEqual(read_graph(path, digest), (("i", 1, ()),))
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                read_graph(path, "0" * 64)
            data["workflow"]["specification"]["tasks"][0]["children"].append("gone")
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "dependency"):
                read_graph(path, hashlib.sha256(path.read_bytes()).hexdigest())
