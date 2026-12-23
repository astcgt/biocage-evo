"""Facts quoted in mentor.json: separation of hard parts, realised lean of I-01, design-twin differences, gap slope under the I-16 peaks."""
import numpy as np, view, slope_map as sm
from scipy import ndimage
G = view.G; full = np.ones((3, 3, 3))
for d in ('0.800', '0.500'):
    F, a = view.load('I-11', d); X, Y = F['x'] - F['cx'], abs(F['y'] - F['cy']); h = a['solid'] & a['hard']; piv = (X > -.2) & (X < .4)
    for st, nm in ((None, 'faces'), (full, 'faces+edges+corners')):
        l, n = ndimage.label(G.grid(F, h & ~piv), st); print('I-11', d, 'hard parts without the pivot section,', nm, sorted(np.bincount(l.ravel())[1:], reverse=True)[:6])
    for n in ('I-01', 'I-01t'):
        F, a = view.load(n, d); X, Y = F['x'] - F['cx'], abs(F['y'] - F['cy']); h = a['solid'] & a['hard']; sb = np.minimum(F['s_top'], F['s_bot'])
        for x1 in (2.2, -1.0):
            q = h & (Y > 3.4) & (Y < 4.4) & (X > x1 - 1.8) & (X < x1); neck = q & (X > x1 - (.6 if n[-1] == 't' else .4)) & (sb > 1.1); s = q & ~neck; Hh = F['hcol'][s].mean()
            foot = X[s & (sb < .4)].mean(); root = X[s & (sb > 1.1)].mean(); lab, c = ndimage.label(G.grid(F, h & ~neck), full); frame = np.argmax(np.bincount(lab.ravel())[1:]) + 1
            touching = (lab[F['gi'], F['gj'], F['layer']][s] == frame).sum()
            print(n, d, 'slot', x1, 'foot x', round(foot, 3), 'root x', round(root, 3), 'lean mm', round(root - foot, 3), 'height', round(Hh / 2, 2), 'deg', round(np.degrees(np.arctan((root - foot) / (Hh / 2))), 2), 'strut voxels joined to the frame without the neck', int(touching), 'neck layers', len(np.unique(F['layer'][neck])))
    for i in ('I-01', 'I-03', 'I-08', 'I-10', 'I-11', 'I-16'):
        (F, a), (_, b) = view.load(i, d), view.load(i + 't', d); X = F['x'] - F['cx']; ds = a['solid'] != b['solid']; dh = a['solid'] & b['solid'] & (a['hard'] != b['hard'])
        A = [int((v['solid'] & (F['layer'] == k)).sum()) for v in (a, b) for k in (0, F['K'] - 1)]
        print(i, d, 'solid differs', int(ds.sum()), 'hard differs', int(dh.sum()), 'x range', round(X[ds | dh].min(), 1), round(X[ds | dh].max(), 1), 'face columns design bottom/top, twin bottom/top', A)
for nm, p in dict(rear=(-4.0, -2.6, 1.0, 3.6), front_design=(-.4, 1.0, 2.0, 3.4), front_twin=(1.6, 3.0, 2.0, 3.4)).items(): print('I-16 gap mm, slope deg, columns under', nm, sm.patch(*p))
