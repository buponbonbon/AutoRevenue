"""Offline CPU-only development pilot; no external services."""
import hashlib, itertools, json, math, multiprocessing as mp, random, sys, threading, time
from multiprocessing.connection import wait
from pathlib import Path

def digest(n):
    b=b'workflow'
    for _ in range(n): b=hashlib.sha256(b).digest()
    return b

def worker(c, beat, onset, fault, stall, enabled, jitter):
    def admission_allowed(t):
        return not (fault and t>=onset.value)
    stop=threading.Event()
    meter=[0,0]
    def control():
        while not stop.is_set():
            t=time.monotonic_ns()
            if not (stall and onset.value<=t<onset.value+10_000_000):
                a=time.thread_time_ns()
                beat.value=2*t+int(not admission_allowed(t))
                meter[0]+=time.thread_time_ns()-a
                meter[1]+=1
            stop.wait(.001+jitter)
    thr=threading.Thread(target=control)
    bcpu=time.process_time_ns()
    if enabled: thr.start()
    c.send('ready')
    try:
        while (job:=c.recv()) is not None:
            i,n=job
            rejected=not admission_allowed(time.monotonic_ns())
            out=digest(n)
            if rejected: time.sleep(.010)
            c.send((i,None if rejected else out))
    finally:
        stop.set()
        if enabled: thr.join()
        c.send((time.process_time_ns()-bcpu,*meter))

def signals(sample, now):
    stale=bool(sample and now-sample//2>5_000_000)
    refused=bool(sample and sample%2 and not stale)
    return stale,refused

def eligible(mode, evidence, n):
    stale,refused=evidence
    if mode=="union": return not (stale or refused)
    if mode=="explicit": return not refused
    return True

def run(tasks, mode, case, jitter):
    ctx=mp.get_context('spawn')
    clock=ctx.Value("q",2**62,lock=False)
    conns=[]; beats=[]; ps=[]
    fault=int(case[-1]) if case.startswith('fault') else -1
    for w in range(2):
        a,b=ctx.Pipe()
        beat=ctx.Value('q',0,lock=False)
        p=ctx.Process(target=worker,args=(b,beat,clock,w==fault,case=='stall' and w==0,mode!='off',jitter))
        p.start();b.close();conns.append(a);beats.append(beat);ps.append(p)
    try:
        assert [c.recv() for c in conns]==['ready','ready']
        start=time.monotonic_ns()
        onset=start+10_000_000
        clock.value=onset
        cpu=time.process_time_ns(); closed=set(); busy={}; done=set()
        pending=set(range(len(tasks))); first=[None,None]; terminal=[None,None]; book=[0,0]; loss=[0,0]
        at=None
        while pending or busy:
            now=time.monotonic_ns()
            if now-start>2_000_000_000: raise RuntimeError("incomplete workflow")
            signal=[signals(b.value,now) for b in beats]
            for w,s in enumerate(signal):
                if any(s) and first[w] is None: first[w]=now
            if at is None and now>=onset+8_000_000: at=signal
            for w,c in enumerate(conns):
                if w in busy and c.poll():
                    i,h=c.recv()
                    assert busy.pop(w)==i
                    n=book[w];book[w]=0
                    if h is None:
                        loss[w]+=n
                        assert loss[w]<=2200
                        terminal[w]=now
                        closed.add(w);pending.add(i)
                    else:
                        assert h==tasks[i][2] and i not in done
                        done.add(i)
            for w,c in enumerate(conns):
                if w in busy or w in closed: continue
                choices=[j for j in pending if tasks[j][1]<=done and eligible(mode,signal[w],tasks[j][0])]
                if choices:
                    i=min(choices)
                    pending.remove(i)
                    n=tasks[i][0]; assert n<=2200
                    book[w]=n;busy[w]=i
                    c.send((i,n))
            if busy: wait([conns[w] for w in busy],timeout=.0005)
            elif pending: time.sleep(.0005)
        end=time.monotonic_ns(); controller=time.process_time_ns()-cpu
        assert len(done)==len(tasks)
        for c in conns:c.send(None)
        meter=[c.recv() for c in conns]
        return dict(wall_ms=(end-start)/1e6,cpu_ms=(controller+sum(x[0] for x in meter))/1e6,
                    beat_write_ms=sum(x[1] for x in meter)/1e6,beats=sum(x[2] for x in meter),
                    onset_ns=onset,start_ns=start,end_ns=end,first_suspect_ns=first,first_terminal_ns=terminal,
                    checkpoint=at,failed_rounds=loss,done=len(done))
    finally:
        for p in ps:
            p.join(.3)
            if p.is_alive():p.terminate();p.join()
        for c in conns:c.close()

def main(out):
    rng=random.Random(20261219)
    out=Path(out)
    with out.open("x") as f:
        for family in range(12):
            tasks=[]
            for i in range(40):
                n=rng.randint(650,2200)
                deps={i-4} if i>=4 else set()
                if i>=5 and (family+i)%4==0:deps.add(i-5)
                tasks.append((n,deps,digest(n)))
            for case,rep in itertools.product(("healthy","stall","fault0","fault1"),range(2)):
                modes=["off","on","union","explicit"];rng.shuffle(modes)
                for arm in modes:
                    row=run(tasks,arm,case,(family%5)*.0002)
                    f.write(json.dumps(dict(group=family,rep=rep,case=case,arm=arm,**row))+'\n');f.flush()
            print(family,flush=True)

if __name__=="__main__":main(sys.argv[1])

