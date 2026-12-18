"""Synthetic local admission and untrusted hint experiment."""
from __future__ import annotations
import argparse
import hashlib
import itertools
import json
import multiprocessing as mp
from multiprocessing.connection import wait
from pathlib import Path
import random
import threading
import time

ARMS=('critical-fast','critical-fast-on','critical-off','critical-on')
CASES=('healthy','early','late','false','hidden','stale')
NOW=time.monotonic_ns

def digest(n):
    b=b'AS-CONFIRM-01'
    for _ in range(n): b=hashlib.sha256(b).digest()
    return b

def worker(pipe, beat, clock):
    while True:
        setup=pipe.recv()
        if setup is None: return
        is_fault,noise,offset,delay,jitter,enabled,fast=setup
        started=time.process_time_ns()
        stop=threading.Event()
        probes=[0];beat.value=0
        def admit(t):
            return not (is_fault and t>=clock.value+offset)
        def monitor():
            while not stop.is_set():
                t=NOW()
                if clock.value<=t:
                    reject=not admit(t)
                    stamp=t
                    if noise=='false' and t>=clock.value+offset:
                        reject=True
                    if noise=='hidden':
                        reject=False
                    if noise=='stale':
                        stamp-=10_000_000
                    beat.value=2*stamp+int(reject)
                    probes[0]+=1
                stop.wait(.0015+jitter)
        if enabled:
            thread=threading.Thread(target=monitor)
            thread.start()
        pipe.send('ready')
        while (job:=pipe.recv()) is not None:
            i,n=job
            t=NOW()
            bad=not admit(t)
            if bad and fast:
                pipe.send((i,None))
                continue
            h=digest(n)
            if bad: time.sleep(delay)
            pipe.send((i,None if bad else h))
        stop.set()
        if enabled:thread.join()
        pipe.send((time.process_time_ns()-started,probes[0]))

def fresh_refusal(status, now):
    return bool(status & 1 and 0<=now-status//2<=6_000_000)

def graph(group):
    rng=random.Random(20261223+1009*group)
    family=group%4
    n=rng.randrange(32,49)
    tasks=[]
    for i in range(n):
        rounds=rng.randint(700,2200)
        if family==0:
            k=i-(i%5)-1
            parents={k} if k>=0 else set()
            if i%5==4: parents.update(range(max(0,i-4),i))
        elif family==1:
            parents={i-3} if i>=3 else set()
            if i>=6 and i%7==0:parents.add(i-6)
        elif family==2:
            parents={i-5} if i>=5 else set()
            if i>=10 and i%6==0:parents.add(i-10)
        else:
            parents=set(rng.sample(range(i),min(i,rng.randrange(3))))
        tasks.append((rounds,frozenset(parents),digest(rounds)))
    tails=[t[0] for t in tasks]
    for i in range(n-1,-1,-1):
        for p in tasks[i][1]:
            tails[p]=max(tails[p],tasks[p][0]+tails[i])
    return tasks,tails

def execution(conns,beats,clock,tasks,tails,arm,case,group,rep):
    d=(group+rep)%2
    fault=case in ('early','late','hidden','stale')
    offset=17_000_000 if case=='late' else 5_000_000
    delay=(5+((group+rep)%4))*0.001
    enabled=arm.endswith('-on')
    clock.value=2**62
    controller_start=time.process_time_ns()
    for w,c in enumerate(conns):
        c.send((fault and w==d,case if w==d else None,offset,delay,(group%5)*.0002,enabled,'fast' in arm))
    assert [c.recv() for c in conns]==['ready','ready']
    start=NOW(); clock.value=start
    onset=start+offset
    todo=set(range(len(tasks)));done=set();busy={};closed=set();retry=set()
    cost=[0,0]; first=[None,None]; terminals=[None,None]; observed={8:None,20:None}
    while todo or busy:
        t=NOW()
        if t-start>2_000_000_000:raise RuntimeError("trial exceeded safety timeout")
        evidence=[enabled and fresh_refusal(b.value,t) for b in beats]
        for k in observed:
            if observed[k] is None and t>=onset+k*1_000_000:observed[k]=evidence
        for i,denied in enumerate(evidence):
            if denied and first[i] is None:first[i]=t
        for w,c in enumerate(conns):
            if w in busy and c.poll():
                i,h=c.recv()
                assert i==busy.pop(w)
                if h is None:
                    closed.add(w);todo.add(i);retry.add(i)
                    cost[w]+=tasks[i][0];terminals[w]=NOW()
                    assert cost[w]<=2200
                else:
                    assert i not in done and h==tasks[i][2] and tasks[i][1]<=done
                    done.add(i);retry.discard(i)
        for w,c in enumerate(conns):
            if w in closed or w in busy or evidence[w]:continue
            ready=[i for i in todo if tasks[i][1]<=done]
            if ready:
                i=min(ready,key=lambda j:(j not in retry,-tails[j],j)) if arm.startswith('critical') else min(ready)
                todo.remove(i);busy[w]=i;c.send((i,tasks[i][0]))
        if busy:wait([conns[w] for w in busy],timeout=.0005)
        elif todo:time.sleep(.0005)
    end=NOW()
    assert len(done)==len(tasks)
    for c in conns:c.send(None)
    meters=[c.recv() for c in conns]
    cpu=time.process_time_ns()-controller_start+sum(v[0] for v in meters)
    return dict(group=group,family=group%4,rep=rep,case=case,arm=arm,wall_ms=(end-start)/1e6,
                cpu_ms=cpu/1e6,probes=sum(v[1] for v in meters),tasks=len(tasks),done=len(done),
                affected_lane=d,onset_ns=onset,first_signal=first,terminals=terminals,end_ns=end,
                snapshot8=observed[8],snapshot20=observed[20],failed_rounds=cost)

def main(output, extension=False):
    rng=random.Random(8175 if extension else 72398)
    ctx=mp.get_context('spawn'); clock=ctx.Value('q',2**62,lock=False)
    conns=[]; ps=[]; beats=[]
    try:
        for _ in range(2):
            a,b=ctx.Pipe();v=ctx.Value('q',0,lock=False)
            p=ctx.Process(target=worker,args=(b,v,clock));p.start();b.close()
            conns.append(a);ps.append(p);beats.append(v)
        with Path(output).open('x') as f:
            for g in (range(300,428) if extension else range(200,232)):
                tasks,tails=graph(g)
                for case,rep in itertools.product(CASES,range(2)):
                    modes=list(ARMS);rng.shuffle(modes)
                    for arm in modes:
                        z=execution(conns,beats,clock,tasks,tails,arm,case,g,rep)
                        f.write(json.dumps(z,separators=(',',':'))+'\n')
                f.flush()
                print(g+1,flush=True)
        for c in conns:c.send(None)
    finally:
        for p in ps:
            p.join(1)
            if p.is_alive():p.terminate();p.join()
        for c in conns:c.close()

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('output')
    cli.add_argument("--extension",action="store_true")
    args=cli.parse_args()
    main(args.output,args.extension)
