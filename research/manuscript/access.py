"""AS-ACCESS-02. Run from this directory, with 'capture' once or without it to replay."""
import gzip, json, math, random, socket, struct, sys, time
from multiprocessing import Process
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from research.multisource_replay import sample, dag, slack, CASES, decide, evidence

def capture():
    rng=random.Random(7123)
    with gzip.open('access.jsonl.gz','xt') as f:
        for g in range(36,100):
            jobs=[(c,r) for c in CASES for r in range(2)]
            rng.shuffle(jobs)
            for c,r in jobs:
                x=sample(c,g,r)
                print(json.dumps(dict(group=g,case=c,rep=r,**x)),file=f)

if __name__=='__main__' and sys.argv[1:]==['capture']:
    capture()
    sys.exit()

TABLE=['0001','0000','0011','1011']
def logcode(x,t=20):
    e=evidence(x,[],t)
    return 0 if not e['seen_log'] else max(1,min(3,e['log']))

def progcode(x,t=20):
    e=evidence([],x,t)
    if e['series_n']<2:return 0
    if not e['stalled']:return 1
    return 2 if e['series_n']<4 else 3

def bit(l,s):
    return int(TABLE[l][s])

def send(sock,data):
    sock.sendall(struct.pack('!I',len(data))+data)
    return 4+len(data)

def recv(sock):
    def read(n):
        b=bytearray()
        while len(b)<n:
            x=sock.recv(n-len(b))
            if not x:raise EOFError
            b.extend(x)
        return bytes(b)
    return read(struct.unpack('!I',read(4))[0])

def server(listener,rows):
    conn,_=listener.accept()
    with conn:
        while True:
            try:data=recv(conn)
            except EOFError:return
            mode=data[:1]
            batch=[rows[i] for i, in struct.iter_unpack('!H',data[1:])]
            if mode==b'C':reply=struct.pack('!Q',time.process_time_ns())
            elif mode in (b'B',b'L',b'P'):
                vals=batch if mode==b'B' else [x[int(mode==b'P')] for x in batch]
                reply=json.dumps(vals,ensure_ascii=False,separators=(',',':')).encode()
            elif mode==b'A':
                reply=bytes(v for l,p in batch for v in (logcode(l),progcode(p)))
            elif mode==b'K':
                # Transfer only wait counts, sample counts and a stall flag.
                buf=bytearray()
                for l,p in batch:
                    x=evidence(l,p,20)
                    buf.extend([int(x['seen_log']),x['log'],x['series_n'],int(x['stalled'])])
                reply=bytes(buf)
            else:
                width=4 if mode==b'S' else 1
                buf=bytearray((len(batch)*width+7)//8)
                for i,(l,p) in enumerate(batch):
                    a,b=logcode(l),progcode(p)
                    v=a*4+b if width==4 else bit(a,b)
                    buf[i*width//8]|=v<<(i*width%8)
                reply=bytes(buf)
            send(conn,reply)

def run(conn,mode,ids):
    size=0
    def call(m,j):
        nonlocal size
        req=m+struct.pack('!%dH'%len(j),*j)
        size+=send(conn,req)
        ans=recv(conn)
        size+=4+len(ans)
        return ans
    if mode in (b'S',b'F'):
        buf=call(mode,ids)
        if mode==b'F':out=[(buf[i//8]>>(i%8))&1 for i in range(len(ids))]
        else:
            z=[(buf[i//2]>>(4*(i%2)))&15 for i in range(len(ids))]
            out=[bit(x//4,x%4) for x in z]
    elif mode==b'A':
        out=[bit(a,b) for a,b in struct.iter_unpack('BB',call(mode,ids))]
    elif mode==b'K':
        out=[]
        for seen,w,n,stall in struct.iter_unpack('BBBB',call(mode,ids)):
            out.append(int((w>=2 and stall) if seen and n>=2 else
                           w>=3 if seen else n>=4 and stall))
    elif mode==b'B':
        out=[bit(logcode(l),progcode(p)) for l,p in json.loads(call(mode,ids))]
    else:
        logs=mode==b'L'
        f,g=(logcode,progcode) if logs else (progcode,logcode)
        first=[f(x) for x in json.loads(call(mode,ids))]
        need=[i for i,x in enumerate(first) if x!=1]
        out=[0]*len(ids)
        if need:
            second=json.loads(call(b'P' if logs else b'L',[ids[i] for i in need]))
            for i,x in zip(need,second):
                out[i]=bit(first[i],g(x)) if logs else bit(g(x),first[i])
    return out,size

def cpu(conn):
    send(conn,b'C')
    return struct.unpack('!Q',recv(conn))[0]+time.process_time_ns()

def main():
    rows=list(map(json.loads,gzip.open('access.jsonl.gz')))
    assert len(set((r['group'],r['case'],r['rep']) for r in rows))==len(rows)==512
    for r in rows:
        for t in range(31):
            for l in ([],r['log']):
                for s in ([],r['series']):
                    g=dag(r['group'])
                    assert (slack(g)<=4 and bit(logcode(l,t),progcode(s,t)))==(decide(l,s,g,t,'fusion')['action']=='reroute')
    data=[[[v for v in r[src] if v['ms']<=20] for src in ('log','series')] for r in rows]
    sock=socket.socket()
    sock.bind(('127.0.0.1',0))
    sock.listen()
    proc=Process(target=server,args=(sock,data))
    proc.start()
    extra=sys.argv[1:]==['extra']
    arms='KASF' if extra else 'BLPSF'
    filename='extra.csv' if extra else 'measurements.csv'
    rng=random.Random(7123)
    with socket.create_connection(sock.getsockname(),timeout=10) as conn, open(filename,'w') as fp:
        print('set,cycle,arm,ns,cpu_ns,bytes',file=fp)
        for j in range(2):
            ids=[i for i,r in enumerate(rows) if i//256==j and slack(dag(r['group']))<=4]
            expected=[int(decide(*data[i],dag(rows[i]['group']),20,'fusion')['action']=='reroute') for i in ids]
            print('eligible',len(ids))
            for cycle in range(-1,100):
                for m in rng.sample(arms,len(arms)):
                    start=cpu(conn)
                    now=time.perf_counter_ns()
                    out,size=run(conn,m.encode(),ids)
                    elapsed=time.perf_counter_ns()-now
                    used=cpu(conn)-start
                    assert out==expected
                    if cycle>=0:print(j,cycle,m,elapsed,used,size,sep=',',file=fp)
    proc.join()
    assert proc.exitcode==0
    import csv
    with open(filename) as f:results=list(csv.DictReader(f))
    for j in '01':
        for m in arms:
            a=[r for r in results if r['set']==j and r['arm']==m]
            print(j,m,sorted(int(r['ns']) for r in a)[94]/1e6,sum(int(r['cpu_ns']) for r in a)/1e8,a[0]['bytes'])

if __name__=='__main__':main()
