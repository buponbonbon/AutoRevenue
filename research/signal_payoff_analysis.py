import json, math, random, sys
from pathlib import Path

ARMS=('off','forced','gated','sham')
def q(xs,p=.95):
    return sorted(xs)[math.ceil(p*len(xs))-1]
def point(rows,a):
    s=[r for r in rows if r['arm']==a]
    fault=[r['wall_ms'] for r in s if r['case'].startswith('fault')]
    healthy=[r['wall_ms'] for r in s if not r['case'].startswith('fault')]
    return dict(fault=q(fault),healthy=q(healthy),cpu=sum(r['cpu_ms'] for r in s)/1000,probes=sum(r['probes'] for r in s))
def delta(rows,a,b):
    x,y=point(rows,a),point(rows,b)
    return {k:100*(x[k]/y[k]-1) for k in ('fault','healthy','cpu')}
def forecast_outcomes(groups):
    b={k:[] for k in ('yes','no','uncertain')}
    for g in groups:
        d=delta(g,'forced','off')
        b[g[0]['label']].append(d['fault']<=-5 and d['cpu']<=3)
    return b
def rate(s):return sum(s)/len(s)
def analyze(rows):
    keys={(r['group'],r['rep'],r['case'],r['arm']) for r in rows}
    assert len(rows)==len(keys)==960
    assert all(r['done']==40 and max(r['failed_rounds'])<=2200 for r in rows)
    gs=[[r for r in rows if r['group']==g] for g in range(12)]
    assert all(len({r['label'] for r in group})==1 for group in gs)
    yes=[g for g in gs if g[0]['label']=='yes']
    no=[g for g in gs if g[0]['label']=='no']
    assert yes and no
    y=[r for g in yes for r in g]
    groups=forecast_outcomes(gs)
    gap=rate(groups['yes'])-rate(groups['no'])
    coverage=(len(yes)+len(no))/len(gs)
    comp={k:{a:delta(z,'gated',a) for a in ('off','forced','sham')} for k,z in [('all',rows),('yes',y)]}
    rng=random.Random(20261220);boot=[];boot_latency={a:[] for a in ('off','forced')}
    for _ in range(2000):
        ys=rng.choices(yes,k=len(yes));ns=rng.choices(no,k=len(no))
        b=forecast_outcomes(ys+ns)
        boot.append(rate(b['yes'])-rate(b['no']))
        z=[r for g in ys for r in g]
        for a in boot_latency:boot_latency[a].append(delta(z,'gated',a)['fault'])
    gate=(gap>=.2 and coverage>=.7 and
          all(comp['yes'][a]['fault']<=-5 and max(comp['yes'][a]['healthy'],comp['yes'][a]['cpu'],
              comp['all'][a]['healthy'],comp['all'][a]['cpu'])<=3 for a in ('off','forced')))
    confusion={}
    for a in ARMS:
        for t in ('8','20'):
            buckets={}
            for r in rows:
                if r['arm']!=a:continue
                v=r['checkpoint'+t]; label=r['case']
                k=buckets.setdefault(label,[0,0,0])
                if v is None:k[2]+=1
                else:k[int(bool(v[r['damaged_lane']][1]))]+=1
            confusion[a+'_'+t]=buckets
    return dict(rows=len(rows),gate=gate,coverage=coverage,label_gap=gap,
         label_gap_ci=[q(boot,.025),q(boot,.975)],
         label_counts={k:dict(beneficial=sum(v),total=len(v)) for k,v in groups.items()},
         per_group=[dict(id=g[0]['group'],label=g[0]['label'],fraction=g[0]['critical_fraction'],
                         forced_vs_off=delta(g,'forced','off')) for g in gs],
         comparisons=comp,
         p95_yes_ci={a:[q(s,.025),q(s,.975)] for a,s in boot_latency.items()},
         metrics={a:point(rows,a) for a in ARMS}, metrics_yes={a:point(y,a) for a in ARMS},confusion_no_yes_finished=confusion)
if __name__=='__main__':print(json.dumps(analyze(list(map(json.loads,Path(sys.argv[1]).read_text().splitlines()))),indent=2))
