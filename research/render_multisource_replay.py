"""Serialize only a locked, small public-facing case subset for offline HTML."""
import json
import itertools
from pathlib import Path
import sys

from research.multisource_replay import CASES,POLICIES,DEADLINE,decide,summarize

def export(source,destination,parity=None):
    rows=list(map(json.loads,Path(source).read_text().splitlines()))
    cases=[next(r for r in rows if r['group']==12 and r['rep']==0 and r['label']==c) for c in CASES]
    data=dict(summary=summarize(rows),cases=cases,limit_ms=DEADLINE)
    encoded=json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
    Path(destination).write_text('window.REPLAY_DATA='+encoded+';\n')
    if parity:
        samples=[]
        for index,r in enumerate(cases):
            for mask,p,t in itertools.product(itertools.product((False,True),repeat=3),POLICIES,range(31)):
                samples.append([index,mask,p,t,decide(r['log'],r['series'],r['graph'],t,p,mask)])
        Path(parity).write_text(json.dumps(samples))

if __name__=='__main__':export(*sys.argv[1:])
