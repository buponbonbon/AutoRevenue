import json, math, random, sys
from pathlib import Path

def q(x,p=.95):
    return sorted(x)[math.ceil(len(x)*p)-1]

def metrics(rows,arm):
    s=[r for r in rows if r['arm']==arm]
    f=[r for r in s if r['case'].startswith('fault')]
    h=[r for r in s if not r['case'].startswith('fault')]
    return dict(fault=q([r['wall_ms'] for r in f]),healthy=q([r['wall_ms'] for r in h]),
                cpu=sum(r['cpu_ms'] for r in s)/1000,beat_ms=sum(r['beat_write_ms'] for r in s))

def compare(rows,new,base):
    a,b=metrics(rows,new),metrics(rows,base)
    return {k:100*(a[k]/b[k]-1) for k in ('fault','healthy','cpu')}

def main(src):
    rows=list(map(json.loads,Path(src).read_text().splitlines()))
    arms=('off','on','union','explicit')
    assert len(rows)==384 and len({(r['group'],r['rep'],r['case'],r['arm']) for r in rows})==384
    assert all(max(r['failed_rounds'])<=2200 and r['done']==40 for r in rows)
    strata=[[r for r in rows if r['group']==i] for i in range(12)]
    rng=random.Random(20261219)
    contrasts=(('on','off'),('explicit','off'),('explicit','on'),('explicit','union'))
    dist={f'{a}/{b}':{k:[] for k in ('fault','healthy','cpu')} for a,b in contrasts}
    for _ in range(2000):
        s=[r for block in rng.choices(strata,k=12) for r in block]
        for a,b in contrasts:
            for k,v in compare(s,a,b).items():dist[f'{a}/{b}'][k].append(v)
    output={}
    for a,b in contrasts:
        key=f'{a}/{b}';output[key]={'point_pct':compare(rows,a,b),
            'paired95_pct':{k:[q(v,.025),q(v,.975)] for k,v in dist[key].items()}}
    confusion={}
    for arm in arms[1:]:
        z=[r for r in rows if r['arm']==arm and r['checkpoint'] is not None]
        for policy in ('union','explicit'):
            counts={k:[0,0] for k in ('healthy','stall','fault')}
            for r in z:
                gc='fault' if r['case'].startswith('fault') else r['case']
                target=int(r['case'][-1]) if gc=='fault' else 0
                marks=r['checkpoint'][target]
                counts[gc][int(any(marks) if policy=='union' else marks[1])]+=1
            confusion[f'{arm}:{policy}']=counts
    gate=all(v['point_pct']['fault']<=-5 and max(v['point_pct']['healthy'],v['point_pct']['cpu'])<=3
             for k,v in output.items() if k.startswith('explicit'))
    print(json.dumps(dict(rows=len(rows),metrics={a:metrics(rows,a) for a in arms},
          contrasts=output,confusion_negative_positive=confusion,gate=gate),indent=2))
if __name__=='__main__':main(sys.argv[1])
