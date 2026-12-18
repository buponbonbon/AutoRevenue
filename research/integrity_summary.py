"""Summarize a completed AS-INTEGRITY-01 run with paired DAG resampling."""
import gzip
import sys
import json
from pathlib import Path
import numpy as np
from research.integrity import ARMS, CASES

extension='--extension' in sys.argv
offset,n=(300,128) if extension else (200,32)
data=Path(__file__).with_name('manuscript')/('extension.jsonl.gz' if extension else 'integrity.jsonl.gz')
with gzip.open(data) as f:
    rows=list(map(json.loads,f))
assert len(rows)==48*n
assert all(r['tasks']==r['done'] and max(r['failed_rounds'])<=2200 for r in rows)
a=np.full((4,n,6,2,2),np.nan)
for r in rows:
    idx=ARMS.index(r['arm']),r['group']-offset,CASES.index(r['case']),r['rep']
    a[idx]=r['wall_ms'],r['cpu_ms']
assert np.isfinite(a).all()
def p95(x):
    k=int(np.ceil(.95*x.shape[-1]))-1
    return np.partition(x,k,axis=-1)[...,k]
wall=a[...,0]
cpu=a[...,1].sum(axis=(1,2,3))
fault=wall[:,:,1:3,:].reshape(4,n,4)
primary=p95(fault.reshape(4,-1))
healthy=p95(wall[:,:,0,:].reshape(4,-1))
draws=np.random.default_rng(175).integers(n//4,size=(10000,n//4,4))*4+np.arange(4)
boot=p95(fault[:,draws.reshape(-1,n)].reshape(4,10000,-1))
print('Arm',*CASES,'fault_pool','CPU_ms','false_change_pct')
for i,arm in enumerate(ARMS):
    per=p95(wall[i].transpose(1,0,2).reshape(6,-1))
    print(arm,*np.round(per,3),round(primary[i],3),round(cpu[i],2),round(100*(per[3]/per[0]-1),2))
for i in [2,3]:
    ci=np.quantile(100*(1-boot[0]/boot[i]),[.025,.975])
    gain=100*(1-primary[0]/primary[i])
    h,c=100*(healthy[0]/healthy[i]-1),100*(cpu[0]/cpu[i]-1)
    print('vs',ARMS[i],'gain',round(gain,2),'CI',ci.round(2),'healthy',round(h,2),'cpu',round(c,2),'pass',gain>=5 and ci[0]>0 and max(h,c)<=3)

for arm in ARMS:
    for case in ['early','late','false','hidden','stale']:
        selected=[r for r in rows if r['case']==case and r['arm']==arm]
        print(arm,case,'at onset',sum(r['end_ns']>=r['onset_ns'] for r in selected),
              'hint',sum(any(r['first_signal']) for r in selected),
              'rejected',sum(any(r['terminals']) for r in selected))
