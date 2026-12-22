import sys, json, os, numpy as np
from scipy import ndimage
HERE = os.path.dirname(os.path.abspath(__file__)); EVO = os.path.abspath(HERE + '/../../../../..'); sys.path.insert(0, EVO + '/ops'); import geom_compile as G
def build(name, d):
    s = json.load(open(f'{HERE}/{name}.spec.json')); s['base_mesh'] = s['base_mesh'].replace('0.800', d); _, a = G.compile_spec(s); return G.fields(np.load(G.base_path(s), allow_pickle=True)), a, G
def unsupported(g, F):
    """same rule as ops/geom_compile.py S5 (45 degrees or a bridge up to 2 mm)"""
    K = g.shape[2]; st = ndimage.generate_binary_structure(2, 1); out = np.zeros_like(g); nmax = int(round(G.MAX_BRIDGE / F['h']))
    for k in range(1, K):
        sup = ndimage.binary_dilation(g[:, :, k - 1], st); un = g[:, :, k] & ~sup; A = g[:, :, k] & sup; br = np.zeros_like(un)
        for T in (False, True):
            U_, A_, B_ = (un.T, A.T, br.T) if T else (un, A, br)
            for j in np.where(U_.any(0))[0]:
                i = 0; n = len(U_)
                while i < n:
                    if not U_[i, j]: i += 1; continue
                    e = i
                    while e < n and U_[e, j]: e += 1
                    if e - i <= nmax and i > 0 and e < n and A_[i - 1, j] and A_[e, j]: B_[i:e, j] = True
                    i = e
        out[:, :, k] = un & ~br
    return out
