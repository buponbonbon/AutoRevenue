from __future__ import annotations

import unittest

from research.placement import Placement
from research.survivor_risk import residual_heads, scheduling_view, survivor_safe
from research.witness_frontier import check_prefix, select_cut
from research.witness_frontier_bench import collect, expected_hashes
from research.witness_frontier_stats import groups, report


class FrontierCoupons(unittest.TestCase):
    def placement(self):
        return Placement(
            ((200, 230, 240, 260), (510, 580, 640, 500), (250, 320, 330, 340),
             (150, 130, 140, 160)),
            (500, 250, 0, 100), ((80, 90, 100, 110), (50, 55, 60, 45),
                                (55, 65, 69, 70), (44, 45, 64, 69)),
            (0, 0, 1, 1), 190, 0,
        )

    def test_certificate_exposes_only_external_children_with_all_parents(self):
        data = self.placement()
        p = ((), (0,), (0,), (0, 1))
        c = ((1, 2, 3), (3,), (), ())
        opt = select_cut(data, 0, (0, 1), set(), set(), p, c, 40,
                         occupied=(0, 40, 50, 60))
        self.assertEqual((opt.after, opt.booked_suffix, opt.released), (1, 50, (2,)))
        self.assertIsNone(select_cut(data, 0, (0, 1), set(), {2}, p, c, 40,
                                     occupied=(0, 40, 50, 60)))
        self.assertIsNone(select_cut(data, 0, (0, 1), set(), set(), p, c, 40,
                                     occupied=(0, 800, 800, 800)))

    def test_prefix_and_suffix_are_validated_across_messages(self):
        data = self.placement()
        p, c = ((), (0,), (0,), (0, 1)), ((1, 2, 3), (3,), (), ())
        cut = select_cut(data, 0, (0, 1), set(), set(), p, c, 40, occupied=(0, 10, 10, 10))
        cache = expected_hashes(12)
        n = check_prefix((0, 1), 0, ((0, 10, cache[10]),), cache, (10, 12), True, cut)
        self.assertEqual(n, 1)
        self.assertEqual(check_prefix((0, 1), n, ((1, 12, None),), cache, (10, 12), False, cut), 2)
        with self.assertRaisesRegex(ValueError, "ordered"):
            check_prefix((0, 1), 1, ((0, 10, cache[10]),), cache, (10, 12), False, cut)
        with self.assertRaisesRegex(ValueError, "Incorrect"):
            check_prefix((0, 1), 0, ((0, 10, cache[12]),), cache, (10, 12), True, cut)
        with self.assertRaisesRegex(ValueError, "terminate"):
            check_prefix((0, 1), 0, ((0, 10, None),), cache, (10, 12), True, cut)

    def test_posterior_credit_requires_exactly_one_certificate_and_contract(self):
        data = self.placement()
        a, book = scheduling_view(data, (), (90, 120))
        self.assertIs(a, data)
        self.assertEqual(book, (90, 120))
        a, book = scheduling_view(data, {0}, (90, 120))
        self.assertEqual(book, (90, 0))
        self.assertEqual(a.duration, data.duration)
        self.assertFalse(survivor_safe(0, {0}))
        self.assertFalse(survivor_safe(1, {0}, one_fault_contract=False))
        self.assertFalse(survivor_safe(1, {0, 1}))
        self.assertEqual(scheduling_view(data, {0, 1}, (90, 120)), (data, (90, 120)))

    def test_residual_starts_only_on_verified_survivors_and_falls_back(self):
        data = self.placement()
        self.assertEqual(residual_heads(data, (0, 1, 2, 3), (0, 1, 2, 3), (0, 0, 0, 0),
                                        (), ((0, 0), (1, 1)), 1), ((0, 0), (1, 1)))
        result = residual_heads(data, (0, 1, 2, 3), (2, 3), (0, 0, 0, 0), {0},
                                ((0, 2), (1, 3)), 1)
        self.assertTrue(result)
        self.assertTrue(all(w in (2, 3) for _, w in result))

    def test_real_local_workers_restart_affected_pieces_and_verify_all_arms(self):
        data = (("smoke", "synthetic", (
            ("a", 2000, ()), ("b", 800, ("a",)), ("c", 1000, ("a",)),
            ("d", 1000, ("b", "c")), ("e", 600, ()), ("f", 200, ("d", "e")),
        )),)
        result = collect(data, (60,), ("healthy", "initial0", "initial1"),
                         ("fixed_max", "coupon", "cert_dp"), 1)
        self.assertEqual(result["workers"], 4)
        self.assertEqual(len(result["rows"]), 9)
        self.assertTrue(all(r["completed"] == 6 and r["peak"] <= r["cap"] for r in result["rows"]))
        self.assertTrue(any(r["retries"] > 0 for r in result["rows"] if r["case"] != "healthy"))

    @staticmethod
    def cells():
        cases = ("healthy", "initial0", "initial1", "late0", "late1")
        return [dict(family="A", layout=1, case=k, policy=a, replicate=0, completed=2,
                     tasks=2, cap=10, failed_rounds=4, peak=6,
                     wall_ms=10 if a == "control" or k == "healthy" else 8,
                     cpu_ms=10)
                for k in cases for a in ("candidate", "control")]

    def test_stats_require_complete_pairs_with_unviolated_budget(self):
        rows = self.cells()
        with self.assertRaisesRegex(ValueError, "unpaired|Missing"):
            groups(rows[:-1])
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            groups(rows + [rows[0]])
        with self.assertRaisesRegex(ValueError, "unsafe"):
            groups([dict(rows[0], failed_rounds=11), *rows[1:]])

    def test_gate_requires_each_panel_and_both_guardrails(self):
        rows = self.cells()
        r = report({"P1": rows, "P2": rows}, "candidate", ("control",), draws=20)
        self.assertTrue(r["all_quantitative_metrics_pass"])
        weak = [dict(x, wall_ms=11) if x["case"] != "healthy" and x["policy"] == "candidate" else x
                for x in rows]
        self.assertFalse(report({"P1": rows, "P2": weak}, "candidate", ("control",), draws=20)
                         ["metric_pass"]["fault_p95_ms"])
        expensive = [dict(x, cpu_ms=10.31) if x["policy"] == "candidate" else x for x in rows]
        self.assertFalse(report({"P1": expensive, "P2": expensive}, "candidate", ("control",), draws=20)
                         ["metric_pass"]["total_cpu_ms"])


if __name__ == "__main__":
    unittest.main()
