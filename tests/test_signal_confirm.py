import unittest
from research.signal_confirm import graph,fresh_refusal
from research.signal_confirm_analysis import classify,contrast

class ConfirmationTests(unittest.TestCase):
    def test_refusal_requires_fresh_reply(self):
        self.assertTrue(fresh_refusal(2*20_000_000+1,22_000_000))
        self.assertFalse(fresh_refusal(2*20_000_000+1,27_000_000))
        self.assertFalse(fresh_refusal(2*20_000_000,22_000_000))
        self.assertFalse(fresh_refusal(2*20_000_000+1,19_000_000))

    def test_graphs_are_ordered_unique_and_reproducible(self):
        self.assertEqual(graph(3),graph(3))
        self.assertNotEqual(graph(4),graph(8))
        for g in range(4):
            tasks,_=graph(g)
            self.assertTrue(all(all(p<i for p in x[1]) for i,x in enumerate(tasks)))

    def test_five_percent_is_not_zero_or_equivalence(self):
        self.assertEqual(classify(-2,4.99),'excludes_ge_5')
        self.assertEqual(classify(-2,5),'inconclusive_at_5')
        self.assertEqual(classify(5.01,10),'benefit_gt_5')

    def test_contrast_reports_benefit_with_correct_sign(self):
        s=[{'a':dict(fault=9,healthy=[10],cpu=12),'b':dict(fault=10,healthy=[10],cpu=10)}]
        r=contrast(s,'a','b')
        self.assertAlmostEqual(r['fault_benefit'],10)
        self.assertAlmostEqual(r['cpu_increase'],20)
