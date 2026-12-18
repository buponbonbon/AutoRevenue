import unittest
from research.admission_contrast import signals,eligible
class AdmissionContrast(unittest.TestCase):
    def test_age_and_negative_admission_are_not_the_same(self):
        now=12_000_000
        stale=signals(2*6_000_000,now)
        refusal=signals(2*11_000_000+1,now)
        self.assertEqual(stale,(True,False))
        self.assertEqual(refusal,(False,True))
        self.assertFalse(eligible('union',stale,1000))
        self.assertTrue(eligible('explicit',stale,1000))
        self.assertFalse(eligible('explicit',refusal,1000))
        self.assertTrue(eligible('off',refusal,1000))
