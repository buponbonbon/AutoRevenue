import unittest
from research.signal_payoff import forecast,eligible
from research.signal_payoff_analysis import forecast_outcomes

class PayoffTest(unittest.TestCase):
    def test_labels_from_structure_not_fault(self):
        chain=[(1000,{i-1} if i else set(),None) for i in range(5)]
        spread=[(1000,set(),None) for _ in range(5)]
        self.assertEqual(forecast(chain)[0],'yes')
        self.assertEqual(forecast(spread)[0],'no')
    def test_sham_cannot_treat_refusal_as_routing_information(self):
        self.assertTrue(eligible('sham',(False,True),1000))
        self.assertFalse(eligible('gated',(False,True),1000))
    def test_gated_result_does_not_determine_benefit_label(self):
        def s(arm,f,w):return dict(arm=arm,case=f,wall_ms=w,cpu_ms=1,probes=0,label='no')
        x=[s(a,f,10 if a=='off' else (9 if a=='forced' else 1000))
           for a in ('off','forced','gated') for f in ('fault_early','healthy')]
        self.assertEqual(forecast_outcomes([x])['no'],[True])
