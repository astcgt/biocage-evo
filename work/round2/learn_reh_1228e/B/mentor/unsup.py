"""Lists the solid elements the compiler counts as unsupported (same rule as ops/geom_compile.py S5). usage: python unsup.py NAME d"""
import sys, numpy as np, view
from scipy import ndimage
F, a = view.load(sys.argv[1], sys.argv[2]); G = view.G; g = G.grid(F, a['solid']); K = F['K']; st = ndimage.generate_binary_structure(2, 1); nmax = 10; n = 0
for k in range(1, K):
    s = ndimage.binary_dilation(g[:, :, k - 1], structure=st); un = g[:, :, k] & ~s; A = g[:, :, k] & s; br = np.zeros_like(un)
    for T in (False, True):
        u, aa, b = (un.T, A.T, np.zeros_like(un.T)) if T else (un, A, np.zeros_like(un))
        for j in range(u.shape[1]):
            i = 0
            while i < u.shape[0]:
                if u[i, j]:
                    e = i
                    while e < u.shape[0] and u[e, j]: e += 1
                    if e - i <= nmax and i > 0 and e < u.shape[0] and aa[i - 1, j] and aa[e, j]: b[i:e, j] = True
                    i = e
                else: i += 1
        br |= b.T if T else b
    q = un & ~br
    if q.any(): ii, jj = np.where(q); n += len(ii); print('layer', k, 'n', len(ii), 'at (x,y):', ' '.join(f'({-4.28+.2*i:.1f},{-5.7+.2*j:.1f})' for i, j in list(zip(ii, jj))[:40]))
print('total', n, 'of', int(g.sum()))
