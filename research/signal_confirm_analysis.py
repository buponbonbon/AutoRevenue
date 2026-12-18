"""Frozen paired cluster estimators for AS-CONFIRM-01."""
import json
import math
import random
import sys
from pathlib import Path
from research.signal_confirm import ARMS,CASES

def q(x,p=.95):
    return sorted(x)[math.ceil(p*len(x))-1]

def group_stats(rows):
    r={}
    for a in ARMS:
        z=[v for v in rows if v['arm']==a]
        r[a]=dict(fault=q([v['wall_ms'] for v in z if v['case'] in ('early','late')]),
                  healthy=[v['wall_ms'] for v in z if v['case'] in ('healthy','slow')],
                  cpu=sum(v['cpu_ms'] for v in z))
    return r

def contrast(gs,a,b):
    logs=sum(math.log(g[a]['fault']/g[b]['fault']) for g in gs)/len(gs)
    def healthy(arm):return q([x for g in gs for x in g[arm]['healthy']])
    return dict(fault_benefit=100*(1-math.exp(logs)),healthy_increase=100*(healthy(a)/healthy(b)-1),
                cpu_increase=100*(sum(g[a]['cpu'] for g in gs)/sum(g[b]['cpu'] for g in gs)-1))

def classify(lo,hi):
    if hi<5:return 'excludes_ge_5'
    if lo>5:return 'benefit_gt_5'
    return 'inconclusive_at_5'

def analyze(rows):
    keys={(r['group'],r['case'],r['arm'],r['rep']) for r in rows}
    assert len(rows)==len(keys)==8192
    assert keys=={(g,c,a,r) for g in range(128) for c in CASES for a in ARMS for r in range(4)}
    assert all(r['done']==r['tasks'] and max(r['failed_rounds'])<=2200 for r in rows)
    groups=[[r for r in rows if r['group']==g] for g in range(128)]
    gs=[group_stats(s) for s in groups]
    strata=[gs[i::4] for i in range(4)]
    rng=random.Random(2026122302)
    contrasts=(('critical-on','critical-off'),('critical-on','simple-on'),('simple-on','simple-off'))
    dist={f'{a}/{b}':{k:[] for k in contrast(gs,a,b)} for a,b in contrasts}
    for _ in range(10_000):
        pool=[g for s in strata for g in rng.choices(s,k=len(s))]
        for a,b in contrasts:
            for k,v in contrast(pool,a,b).items():dist[f'{a}/{b}'][k].append(v)
    estimates={}
    for a,b in contrasts:
        k=f'{a}/{b}'
        estimates[k]={m:dict(point=x,lower95=q(dist[k][m],.05),upper95=q(dist[k][m],.95),
                             two_sided95=[q(dist[k][m],.025),q(dist[k][m],.975)])
                      for m,x in contrast(gs,a,b).items()}
    primary=estimates['critical-on/critical-off']
    metrics={a:dict(fault_pooled_p95=q([r['wall_ms'] for r in rows if r['arm']==a and r['case'] in ('early','late')]),
                    nofault_p95=q([r['wall_ms'] for r in rows if r['arm']==a and r['case'] in ('healthy','slow')]),
                    cpu_seconds=sum(r['cpu_ms'] for r in rows if r['arm']==a)/1000,
                    probes=sum(r['probes'] for r in rows if r['arm']==a)) for a in ARMS}
    confusion={}
    for a in ARMS:
        for m in (8,20):
            d={}
            for r in rows:
                if r['arm']!=a:continue
                h=d.setdefault(r['case'],dict(affected_no=0,affected_yes=0,other_yes=0,ended=0))
                v=r[f'snapshot{m}']
                if v is None:h['ended']+=1;continue
                h['affected_yes' if v[r['affected_lane']] else 'affected_no']+=1
                h['other_yes']+=v[1-r['affected_lane']]
            confusion[f'{a}/{m}']=d
    return dict(rows=len(rows),classification=classify(primary['fault_benefit']['lower95'],primary['fault_benefit']['upper95']),
         guardrails={k:primary[k]['upper95']<=3 for k in ('healthy_increase','cpu_increase')},estimates=estimates,
         family_effect=[contrast(s,'critical-on','critical-off') for s in strata],
         group_effect=[contrast([s],'critical-on','critical-off') for s in gs],
         metrics=metrics,confusion=confusion)
if __name__=='__main__': print(json.dumps(analyze(list(map(json.loads,Path(sys.argv[1]).read_text().splitlines()))),indent=2))
