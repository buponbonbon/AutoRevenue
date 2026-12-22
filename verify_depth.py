"""Verify an exact rational certificate for the depth-eight preorder case."""
import json
from fractions import Fraction
from pathlib import Path
from cover_pricing import tree, price
d=json.loads(Path('depth8.json').read_text())
order=tree(8,'preorder')
assert price(order,10,[1]*128)[0]==7
cover=[Fraction(0)]*128
import sympy as sp
plans=[p for p in d['plans'] if p['probability']>1e-10]
A=sp.Matrix(128,len(plans),lambda i,j:((plans[j]['early']|plans[j]['late'])>>i)&1)
weights=A.gauss_jordan_solve(sp.ones(128,1)*sp.Rational(7,128))[0]
assert sum(weights)==1
for p,v in zip(plans,weights):
    w=Fraction(v)
    from cover_pricing import schedule
    assert any(schedule(order,10,p['early'],p['late'],cut)==(p['first'],p['second']) for cut in [max(p['first'],default=-1)+1])
    if not w:continue
    assert w>0
    mask=p['early']|p['late']
    assert mask.bit_count()==7
    for i in range(128):
        if mask>>i&1:cover[i]+=w
assert set(cover)=={Fraction(7,128)},len(set(cover))
print('exact')
