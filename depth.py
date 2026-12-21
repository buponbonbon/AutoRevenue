from cover_pricing import solve,tree
from time import perf_counter
import json,platform,scipy,numpy
from pathlib import Path
if __name__=='__main__':
    start=perf_counter()
    r=solve(tree(8,"preorder"),10,1.,limit=1200)
    r.update(depth=8,budget=10,time_s=perf_counter()-start,python=platform.python_version(),numpy=numpy.__version__,scipy=scipy.__version__)
    Path('depth8.json').write_text(json.dumps(r))
    print(r['iterations'],r['lower'],r['upper'],r['time_s'])
