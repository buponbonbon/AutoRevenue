import unittest
from research.applied_signal import eligible, digest

class SignalTests(unittest.TestCase):
    def test_policy_boundary(self):
        self.assertTrue(eligible("terminal",True,2000))
        self.assertFalse(eligible("simple",True,1000))
        self.assertTrue(eligible("bounded",True,1200))
        self.assertFalse(eligible("bounded",True,1201))
        self.assertTrue(all(eligible(a,False,2200) for a in ("terminal","simple","bounded")))

    def test_work_digest(self):
        self.assertEqual(digest(650),digest(650))
        self.assertNotEqual(digest(650),digest(651))
