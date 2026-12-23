"""Local gap height (mm) and front-back gap slope (deg; + = gap grows towards the front) on the 0.5 mm lattice, coordinates relative to the footprint centroid; ring areas."""
import sys, os, numpy as np
EVO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../../..')); sys.path.insert(0, EVO + '/ops'); import geom_compile as G
b = np.load(G.base_path(dict(base_mesh='human_study/al/meshes/cage_A_axial_mix_d0.500.npz')), allow_pickle=True); F = G.fields(b)
m = F['layer'] == 0; X, Y, H = F['x'][m] - F['cx'], abs(F['y'][m] - F['cy']), F['hcol'][m]
def patch(x0, x1, y0, y1):
    q = (X >= x0) & (X < x1) & (Y >= y0) & (Y < y1)
    if q.sum() < 6: return None
    A = np.c_[X[q], Y[q], np.ones(q.sum())]; c = np.linalg.lstsq(A, H[q], rcond=None)[0]; return round(H[q].mean(), 2), round(np.degrees(np.arctan(c[0])), 1), int(q.sum())
if __name__ == '__main__':
    print('centroid', F['cx'], F['cy'], 'x', X.min(), X.max(), 'ymax', Y.max(), 'cols', m.sum(), 'K', F['K'])
    ys = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6)]; print('x range  ' + ''.join(f'|y|{a}-{c}'.ljust(16) for a, c in ys))
    for x0 in np.arange(-5, 5, 1.0): print(f'{x0:5.1f}..{x0+1:4.1f} ' + ''.join((f'{p[0]} {p[1]} n{p[2]}' if (p := patch(x0, x0 + 1, *y)) else '-').ljust(16) for y in ys))
    D = F['dout'][m]
    for r in (.8, 1.2, 1.4, 1.6, 1.8, 2.0, 2.2): print('ring', r, 'area fraction', round((D < r).mean(), 3), 'volume fraction', round(H[D < r].sum() / H.sum(), 3))
