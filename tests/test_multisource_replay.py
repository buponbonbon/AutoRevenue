import unittest
from research.multisource_replay import dag, decide, evidence, slack

class ReplayEvidence(unittest.TestCase):
    def test_future_log_and_series_excluded(self):
        l=[dict(ms=35,kind='wait',id='late')]
        s=[dict(ms=32,done=0,id='s')]
        self.assertEqual(evidence(l,s,20)['refs'],[])
        self.assertEqual(decide(l,s,dag(0),20,'fusion')['action'],'unknown')

    def test_graph_context_never_claims_a_failure(self):
        r=decide([],[],dag(0),20,'fusion')
        self.assertFalse(r['alarm'])
        self.assertIsInstance(r['slack'],int)
        self.assertEqual(r['action'],'unknown')

    def test_cpm_uses_independent_parallel_branch(self):
        g=dict(nodes=[{'id':'a','ticks':3},{'id':'b','ticks':7},{'id':'c','ticks':1}],
               edges=[('a','c'),('b','c')],target='a')
        self.assertEqual(slack(g),4)

    def test_conflicting_progress_blocks_fusion_but_not_or(self):
        logs=[dict(ms=i,kind='wait',id=str(i)) for i in (12,17)]
        ticks=[dict(ms=12,done=0,id='a'),dict(ms=18,done=2,id='b')]
        mask=(True,True,False)
        self.assertEqual(decide(logs,ticks,dag(0),20,'simple',mask)['action'],'reroute')
        self.assertEqual(decide(logs,ticks,dag(0),20,'fusion',mask)['action'],'stay')
