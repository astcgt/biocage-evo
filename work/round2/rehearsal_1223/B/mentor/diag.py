"""Where are the unsupported / contact-over-void elements? usage: python diag.py NAME D"""
import sys, json, os, numpy as np
from collections import Counter
from scipy import ndimage
import check_lib as L
name, d = sys.argv[1:3]; F, a, G = L.build(name, d); g = G.grid(F, a['solid']); un = L.unsupported(g, F)
X = np.round(F['x'] - F['cx'], 1); Y = np.round(F['y'] - F['cy'], 1); u = un[F['gi'], F['gj'], F['layer']]
print('unsupported by layer', Counter(F['layer'][u].tolist()))
for k in sorted(set(F['layer'][u])):
    m = u & (F['layer'] == k); lab = np.zeros(g.shape[:2], int); lab[F['gi'][m], F['gj'][m]] = 1; l, n = ndimage.label(lab, np.ones((3, 3)))
    for i in range(1, n + 1):
        q = m & (l[F['gi'], F['gj']] == i); q.sum() > 3 and print(' layer', k, 'n', q.sum(), 'x', X[q].min(), X[q].max(), 'y', Y[q].min(), Y[q].max(), 's_bot %.2f s_top %.2f' % (F['s_bot'][q].mean(), F['s_top'][q].mean()))
K = g.shape[2]
for lay in (0, K - 1):
    p = np.pad(g[:, :, lay], 1); nodes = np.zeros((p.shape[0] + 1, p.shape[1] + 1), bool)
    gg = np.pad(g[:, :, lay], 1)
    for i in (0, 1):
        for j in (0, 1): nodes[i:i + gg.shape[0], j:j + gg.shape[1]] |= gg
    q = ~gg & nodes[:-1, :-1] & nodes[1:, :-1] & nodes[:-1, 1:] & nodes[1:, 1:]
    print('C2 layer', lay, [(round(-4.28 + .2 * (i - 1), 2), round(Y.min() + .2 * (j - 1), 2)) for i, j in np.argwhere(q)])
