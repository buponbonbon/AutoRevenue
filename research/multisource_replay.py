"""Capture only synthetic local worker traces; no network or payload execution."""
from __future__ import annotations
from collections import defaultdict
import hashlib
import itertools
import json
import math
import multiprocessing as mp
from pathlib import Path
import random
import sys
import threading
import time

CASES=("normal","slow","stall","refusal")
POLICIES=("log","series","simple","fusion")
DEADLINE=20
NOW=time.monotonic_ns

def dag(g):
    rng=random.Random(20261224+g*617)
    ds=(rng.randint(2,4),rng.randint(3,6),rng.choice((3,5,9,13)),rng.randint(2,4))
    return dict(nodes=[dict(id=id,name=name,ticks=t) for id,name,t in zip(
        ('ingest','target','parallel','join'),('Nhận việc','Worker A','Nhánh song song','Xác minh'),ds)],
        edges=[('ingest','target'),('ingest','parallel'),('target','join'),('parallel','join')],
        target='target')

def slack(g):
    # Generic CPM on a declared topological order.
    nodes=g['nodes']; ids=[v['id'] for v in nodes]
    dur={v['id']:v['ticks'] for v in nodes}
    ef={}
    for i in ids:
        ef[i]=dur[i]+max((ef[x] for x,y in g['edges'] if y==i),default=0)
    finish=max(ef.values());ls={}
    for i in reversed(ids):
        ls[i]=min((ls[y] for x,y in g['edges'] if x==i),default=finish)-dur[i]
    t=g['target']
    return ls[t]-(ef[t]-dur[t])

def _burn(n):
    b=b'AS-REPLAY-01'
    for _ in range(n):b=hashlib.sha256(b).digest()
    return b

def sample(case,group,rep):
    prior=time.process_time_ns()
    base=NOW(); end=base+30_000_000
    log=[]; series=[]; count=0; stop=threading.Event()
    dt=lambda:round((NOW()-base)/1e6,3)
    def meter():
        while not stop.is_set():
            series.append(dict(ms=dt(),done=count,id='s'+str(len(series))))
            stop.wait(.002+(group%5)*.0002)
    t=threading.Thread(target=meter)
    t.start()
    latest=-math.inf; digest_tail=''
    def record(code,words):
        log.append(dict(ms=dt(),kind=code,message=words,id='l'+str(len(log))))
    try:
        while NOW()<end:
            elapsed=dt()
            # Shared admission boundary: temporary wait and persistent refusal
            # emit the same text. Neither the event feed nor the sensor gets truth.
            no_slot=case=='refusal' or (case=='stall' and elapsed<10+group%5)
            if no_slot:
                if elapsed-latest>=3.0:
                    record('wait','Cổng nhận việc chưa cấp chỗ')
                    latest=elapsed
                time.sleep(.001)
                continue
            started=NOW()
            digest_tail=_burn(900+(group%7)*160).hex()[:12]
            if case=='slow':time.sleep(.003+(group%4)*.001)
            runtime=(NOW()-started)/1e6
            count+=1
            if runtime>=3 and dt()-latest>=3:
                record('wait','Công việc đang giữ chỗ lâu hơn dự kiến')
                latest=dt()
            elif count==1 or count%4==0:record('progress','Đã hoàn thành một mốc công việc')
    finally:
        stop.set();t.join()
    return dict(log=log,series=series,cpu_ms=(time.process_time_ns()-prior)/1e6,
                capture_ms=dt(),digest=digest_tail)

def process(pipe):
    while (job:=pipe.recv()) is not None:
        pipe.send(sample(*job))
    pipe.close()

def capture(path):
    ctx=mp.get_context('spawn');a,b=ctx.Pipe()
    p=ctx.Process(target=process,args=(b,));p.start();b.close()
    rng=random.Random(20261224)
    try:
        with Path(path).open("x") as f:
            for g in range(36):
                combos=list(itertools.product(CASES,range(2)));rng.shuffle(combos)
                for case,rep in combos:
                    a.send((case,g,rep))
                    trace=a.recv()
                    f.write(json.dumps(dict(group=g,rep=rep,split='dev' if g<12 else 'eval',
                                           label=case,graph=dag(g),**trace),ensure_ascii=False)+'\n')
                f.flush()
        a.send(None)
    finally:
        p.join(2)
        if p.is_alive():p.terminate();p.join()
        a.close()

def evidence(log,series,cursor):
    # Each input is strictly observations available by cursor.
    l=[r for r in log if cursor-12<=r['ms']<=cursor and r['kind']=='wait']
    s=[r for r in series if cursor-10<=r['ms']<=cursor]
    seen_l=any(0<=r['ms']<=cursor for r in log)
    seen_s=len(s)>=2
    return dict(log=len(l), stalled=seen_s and s[-1]['done']==s[0]['done'],
                seen_log=seen_l,series_n=len(s),refs=[r['id'] for r in l]+([s[0]['id'],s[-1]['id']] if seen_s else []))

def decide(log,series,graph,cursor,mode,mask=(True,True,True)):
    l,s,g=mask
    if mode=="log":s=False
    if mode=="series":l=False
    x=evidence(log if l else (),series if s else (),cursor)
    a=x['seen_log']; b=x['series_n']>=2
    wait=x['log']>=2
    stalled=x['stalled']
    available=a or b
    tick=slack(graph) if g else None
    urgent=tick is None or tick<=4
    if mode=="fusion":
        if a and b:alarm=wait and stalled
        elif a:alarm=x['log']>=3
        elif b:alarm=x['series_n']>=4 and stalled
        else:alarm=False
    elif mode in POLICIES:alarm=wait or stalled
    else:raise ValueError('unknown policy')
    action='reroute' if alarm and urgent else ('unknown' if not available else 'stay')
    return dict(action=action,alarm=alarm,slack=tick,**x)

def cards(rows):
    for case in CASES:
        t=next(r for r in rows if r['split']=='eval' and r['group']==12 and r['rep']==0 and r['label']==case)
        decisions={}
        for mask in itertools.product((False,True),repeat=3):
            k=''.join('1' if a else '0' for a in mask)
            decisions[k]={p:[decide(t['log'],t['series'],t['graph'],i,p,mask) for i in range(31)]
                          for p in POLICIES}
        yield dict(**t,decisions=decisions)

def row_error(row,policy,mask=(True,True,True)):
    y=row['label']=='refusal' and slack(row['graph'])<=4
    z=decide(row['log'],row['series'],row['graph'],DEADLINE,policy,mask)['action']=='reroute'
    return int(y!=z),int(z and not y),int(y and not z)

def summarize(rows):
    assert len(rows)==288
    assert len({(r['group'],r['label'],r['rep']) for r in rows})==288
    evals=[r for r in rows if r['split']=='eval']
    opts={p:(p,(True,True,True)) for p in POLICIES}
    opts.update(no_log=('fusion',(False,True,True)),no_series=('fusion',(True,False,True)),
                no_dag=('fusion',(True,True,False)))
    result={}
    for k,(pol,mask) in opts.items():
        errs=[row_error(r,pol,mask) for r in evals]
        result[k]=dict(wrong=sum(e[0] for e in errs),false_positive=sum(e[1] for e in errs),
                       false_negative=sum(e[2] for e in errs),error_pct=100*sum(e[0] for e in errs)/len(evals))
    gs=defaultdict(list)
    for r in evals:gs[r['group']].append(r)
    assert len(gs)==24 and len(evals)==192
    rng=random.Random(20261224)
    def q(z,p):return sorted(z)[math.ceil(p*len(z))-1]
    intervals={}
    for k in ('log','series','simple'):
        ts=[sum(row_error(r,'fusion')[0]-row_error(r,k)[0] for r in s) for s in gs.values()]
        v=[100*sum(rng.choices(ts,k=len(ts)))/192 for _ in range(2000)]
        intervals[k]=dict(delta_pct=result['fusion']['error_pct']-result[k]['error_pct'],
                          paired95=[q(v,.025),q(v,.975)])
    gate=all(x['delta_pct']<=-5 and x['paired95'][1]<0 for x in intervals.values())
    return dict(n_eval=len(evals),n_groups=24,deadline_ms=DEADLINE,metrics=result,contrasts=intervals,
                gate=gate,median_capture_cpu_ms=q([r['cpu_ms'] for r in evals],.5),
                capture_wall_p95_ms=q([r['capture_ms'] for r in evals],.95))

def main(argv):
    mode,path=argv[:2]
    if mode=='capture':capture(path);return
    rows=list(map(json.loads,Path(path).read_text().splitlines()))
    s=summarize(rows)
    if mode=='report':print(json.dumps(s,ensure_ascii=False,indent=2))
    elif mode=='web':
        d=json.dumps(dict(limit_ms=DEADLINE,summary=s,cases=list(cards(rows))),
                     ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
        Path(argv[2]).write_text('window.REPLAY_DATA='+d+';\n')
    else:raise ValueError('unknown mode')

if __name__=='__main__':main(sys.argv[1:])
