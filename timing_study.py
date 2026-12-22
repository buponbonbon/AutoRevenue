"""Run from the manuscript directory with Python 3.10+, numpy and matplotlib."""
from functools import lru_cache
from time import perf_counter
import numpy as np


def pricing(q, weights, delay_slots, rounds, shared=False):
    """Full preorder, conditional on arriving at v on time."""
    n = 2**q - 1
    leaves = iter(weights)
    child, price, end = {}, {}, {}

    def build(v, depth):
        end[v] = v + 2**depth - 2
        if depth == 1:
            price[v] = next(leaves)
        else:
            child[v] = v+1, v+2**(depth-1)
            for u in child[v]:
                build(u, depth-1)
    build(1, q)

    @lru_cache(None)
    def value(root, budget, r, upper):
        if budget < (end[root]-root+2).bit_length()-1:
            return 0
        if root in price:
            return price[root]
        best = 0
        for t in ([end[root]] if r == 1 else range(root, end[root]+1)):
            for c in ([budget] if r == 1 else range(1, budget+1)):
                @lru_cache(None)
                def pack(v, k):
                    if v > t:
                        timely = min(upper, v-t)
                        next_upper = timely if shared else delay_slots
                        return (timely/upper)*value(v, budget-c, r-1, next_upper)
                    if not k:
                        return 0
                    if v in price:
                        return price[v]
                    a, b = child[v]
                    return max(pack(a, i)+pack(b, k-1-i) for i in range(k))
                best = max(best, pack(root, c))
                pack.cache_clear()
        return best
    assert end[1] == n
    return value(1, q+2, rounds, delay_slots)


def greedy(q, weights, delay_slots):
    """Try every affordable complete prefix; pack remaining paths by frequency."""
    def path(v, d):
        if d == 1:
            return [[v]]
        return [[v]+p for u in (v+1, v+2**(d-1)) for p in path(u, d-1)]
    paths = path(1, q)
    scores = []
    for h in range(q):
        cap = q+2-(2**h-1)
        if cap < q-h:
            break
        cut = max(paths[-1][:h], default=0)
        used = {}
        total = 0
        for i in sorted(range(len(weights)), key=lambda i: -weights[i]):
            nodes = paths[i][h:]
            group = used.setdefault(nodes[0], set())
            if nodes[0] > cut and len(group.union(nodes)) <= cap:
                group.update(nodes)
                total += weights[i]*(min(1, (nodes[0]-cut)/delay_slots) if h else 1)
        scores.append(total)
    return max(scores)


def stopping():
    import matplotlib.pyplot as plt
    plt.rcParams["pdf.fonttype"] = 42
    rng = np.random.default_rng(94017)
    H, size = 1500, 50000
    fig, axes = plt.subplots(1, 2, figsize=(7, 2.55), layout='constrained')
    for ax, p in zip(axes, [1/3, 2/3]):
        for label, pi, style in zip(['Full', 'Two batches', 'One batch'],
                                    [1, 7/128, 2/128], ['-', '--', ':']):
            live = np.zeros(H+6)
            live[H+1] = 1
            hit = []
            for _ in range(H):
                hit.append(live[-1]*pi*p)
                new = live*(1-pi)
                new[1:] += live[:-1]*pi*p
                new[:-1] += live[1:]*pi*(1-p)
                live = new
            curve = np.cumsum(hit)
            t = np.zeros(size, dtype=int)
            level = np.zeros(size, dtype=int)
            active = np.arange(size)
            while active.size:
                t[active] += rng.geometric(pi, active.size)
                level[active] += 2*(rng.random(active.size) < p)-1
                active = active[(level[active] < 5) & ((p > .5) | (t[active] < H))]
            times = np.where(level == 5, t, np.inf)
            print(p, label, curve[[299,-1]], [(times <= k).mean() for k in (300,H)],
                  times.mean() if p > .5 else 'censored')
            ax.plot(range(1,H+1), curve, style, label=label)
        ax.set(xlabel='Incidents', xlim=(0,H), ylim=(0,.035 if p < .5 else 1.03),
               title='Null crossing probability' if p < .5 else 'Power')
        if p < .5:
            ax.axhline(1/32, lw=.7, color='black', label='Error limit')
        ax.legend(fontsize=8, loc='lower right')
    fig.savefig('figures/figureS2.pdf')


if __name__ == '__main__':
    stopping()
    for q in [4, 6, 8]:
        m = 2**(q-1)
        for w in [np.ones(m), 1/np.arange(1,m+1)]:
            w = list(w/w.sum())
            start = perf_counter()
            print(q, w[0], pricing(q,w,1,2), greedy(q,w,4), pricing(q,w,4,2), pricing(q,w,4,3),
                  perf_counter()-start, pricing(q,w,4,3,shared=True))
    assert pricing(8, [1]*128, 1, 2) == 7
