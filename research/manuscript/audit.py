"""Run from manuscript/ against the frozen trace archive. Count logical source accesses."""
import gzip,json,sys
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from research.multisource_replay import decide, evidence, slack

def query(row,t,logs_first):
    graph=row['graph']
    if slack(graph)>4:
        return False,0
    if logs_first:
        x=evidence(row['log'],[],t)
        if x['seen_log'] and x['log']<2:
            return False,1
    else:
        x=evidence([],row['series'],t)
        if x['series_n']>=2 and not x['stalled']:
            return False,1
    return decide(row['log'],row['series'],graph,t,'fusion')['action']=='reroute',2

rows=[r for r in map(json.loads,gzip.open(Path(__file__).resolve().parents[1]/'results/multisource_replay/captures.jsonl.gz')) if r['split']=='eval']
assert len(rows)==192
for t in range(31):
    for first in (True,False):
        counts=Counter()
        for r in rows:
            y,c=query(r,t,first)
            assert y==(decide(r['log'],r['series'],r['graph'],t,'fusion')['action']=='reroute')
            counts[c]+=1
        if t in (10,15,20,25,30):
            print(t,'logs first' if first else 'progress first',dict(counts),counts[1]+2*counts[2])
