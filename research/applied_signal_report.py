"""Deterministic analysis of the locked local pilot."""
import json, math, statistics, sys, random
from pathlib import Path

def p95(xs):
    return sorted(xs)[math.ceil(.95*len(xs))-1]

def analyze(path):
    rows=list(map(json.loads,Path(path).read_text().splitlines()))
    keys={(r['group'],r['case'],r['rep'],r['arm']) for r in rows}
    assert len(rows)==len(keys)==288
    assert all(r['done']==40 and max(r['failed_rounds'])<=2200 for r in rows)
    out={}
    for a in ('terminal','simple','bounded'):
        z=[r for r in rows if r['arm']==a]
        f=[r for r in z if r['case'].startswith('fault')]
        h=[r for r in z if not r['case'].startswith('fault')]
        lead=[]
        for r in f:
            d=int(r['case'][-1])
            x,y=r['first_suspect_ns'][d],r['first_terminal_ns'][d]
            if x is not None and y is not None:
                lead.append((y-x)/1e6)
        hf=[r for r in h if r['checkpoint'] is not None]
        ff=[r for r in f if r['checkpoint'] is not None]
        out[a]=dict(fault_p95=p95([r['wall_ms'] for r in f]),healthy_p95=p95([r['wall_ms'] for r in h]),
                    cpu_s=sum(r['cpu_ms'] for r in z)/1000,beat_write_ms=sum(r['beat_write_ms'] for r in z),
                    false=sum(any(r['checkpoint']) for r in hf),healthy_checked=len(hf),
                    missed=sum(not r['checkpoint'][int(r['case'][-1])] for r in ff),fault_checked=len(ff),
                    both_signal_and_terminal=len(lead),early=sum(x>0 for x in lead),
                    median_lead_ms=statistics.median(lead) if lead else None)
    x=out['bounded']
    gate=all(x['fault_p95']<=.95*out[a]['fault_p95'] and
             x['healthy_p95']<=1.03*out[a]['healthy_p95'] and x['cpu_s']<=1.03*out[a]['cpu_s']
             for a in ('terminal','simple'))
    by_group=[[r for r in rows if r["group"]==g] for g in range(12)]
    rng=random.Random(20261218)
    intervals={a:{m:[] for m in ("fault_p95","healthy_p95","cpu_s")} for a in ("terminal","simple")}
    def points(rr, arm):
        z=[r for r in rr if r["arm"]==arm]
        return dict(fault_p95=p95([r["wall_ms"] for r in z if r["case"].startswith("fault")]),
                    healthy_p95=p95([r["wall_ms"] for r in z if not r["case"].startswith("fault")]),
                    cpu_s=sum(r["cpu_ms"] for r in z)/1000)
    for _ in range(2000):
        sample=[r for g in rng.choices(by_group,k=12) for r in g]
        c=points(sample,"bounded")
        for a in intervals:
            b=points(sample,a)
            for m in b:intervals[a][m].append(100*(c[m]/b[m]-1))
    intervals={a:{m:[sorted(v)[49],sorted(v)[1949]] for m,v in z.items()} for a,z in intervals.items()}
    return {"rows":len(rows),"arms":out,"pilot_gate":gate,"exploratory_paired_intervals_percent":intervals}

if __name__=='__main__': print(json.dumps(analyze(sys.argv[1]),indent=2))
