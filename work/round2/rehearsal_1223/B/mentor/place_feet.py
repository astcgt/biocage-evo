"""Greedy positions of the soft printing feet (fewest feet that satisfy the 45 degree / 2 mm bridge rule at both heights).
Pairs I-02 and I-03 share one set of positions; I-01 and I-04 get the same number. usage: python place_feet.py ID [n]"""
import sys, json, os, subprocess, numpy as np
import check_lib as L
HERE = L.HERE; FJ = HERE + '/feet.json'; pid = sys.argv[1]; nfix = int(sys.argv[2]) if len(sys.argv) > 2 else None
rec = {'I-01': .8}.get(pid, .6); share = pid in ('I-02', 'I-03'); FE = json.load(open(FJ)) if os.path.exists(FJ) else {}
def state(names):
    for n in names: FE[n] = []
    json.dump(FE, open(FJ, 'w')); subprocess.check_call([sys.executable, HERE + '/make_specs.py']); S = []
    for n in names:
        for d in ('0.800', '0.500'):
            F, a, G = L.build(n, d); s = a['solid']; X, Y = F['x'] - F['cx'], F['y'] - F['cy']; g = G.grid(F, s); K = F['K']
            under = g[:, :, :].copy(); first = np.where(g.any(2), g.argmax(2), 99); ok = (first[F['gi'], F['gj']] < 99) & (F['layer'] < first[F['gi'], F['gj']]) & (F['s_bot'] < rec)
            S.append((F, s, X, Y, ok, G))
    return S
def add(st, x, y):
    F, s, X, Y, ok, G = st; m = np.zeros_like(s)
    for k in range(4):
        if k * .24 >= rec: break
        R = (.3, .4, .55, .7)[k]; q = (X - x) ** 2 + (Y - y) ** 2 < R * R
        if y: q |= (X - x) ** 2 + (Y + y) ** 2 < R * R
        m |= q & (F['s_bot'] >= k * .24) & (F['s_bot'] < min((k + 1) * .24, rec))
    return s | (m & ok)
def clash(st, s, n):
    """the foot must stand at least two columns clear of everything else that touches the lower face"""
    from scipy import ndimage
    F, G = st[0], st[5]; o, w = G.grid(F, s)[:, :, 0], G.grid(F, n)[:, :, 0]; return bool((ndimage.binary_dilation(w & ~o, np.ones((3, 3)), 2) & o).any()) or not (w & ~o).any()
def cost(S, sols):
    c = 0; worst = 0
    for st, s in zip(S, sols):
        F, G = st[0], st[5]; g = G.grid(F, s); f = L.unsupported(g, F).sum() / g.sum(); b = np.pad(g[:, :, 0], 1); nn = sum(np.roll(b, k, a) for k in (1, -1) for a in (0, 1)); c += f + .002 * ((~b) & (nn >= 3)).sum(); worst = max(worst, f)
    return c, worst
def run(names):
    S = state(names); sols = [st[1] for st in S]; pos = []; c, w = cost(S, sols); print(names, 'start', round(w, 4))
    cand = [(round(x, 2), round(y, 2)) for x in np.arange(-3.98, 4.7, .4) for y in np.arange(0, 5.4, .4)]
    while (w > .0045 and nfix is None or nfix is not None and len(pos) < nfix) and len(pos) < 20:
        best = None
        for x, y in cand:
            new = [add(st, x, y) if False else (s | add(st, x, y)) for st, s in zip(S, sols)]
            if any((n & ~s).sum() < 8 or clash(st, s, n) for st, n, s in zip(S, new, sols)): continue
            q = cost(S, new)
            if best is None or q[0] < best[0][0]: best = (q, (x, y), new)
        if best is None: break
        (c, w), p, sols = best; pos.append(p); print(p, round(w, 4), flush=True)
    for n in names: FE[n] = pos
    json.dump(FE, open(FJ, 'w'))
run([pid, pid + 't']) if share else (run([pid]), run([pid + 't']))
subprocess.check_call([sys.executable, HERE + '/make_specs.py'])
