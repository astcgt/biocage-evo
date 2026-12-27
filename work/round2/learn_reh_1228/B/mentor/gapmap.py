"""Lattice facts of both base meshes (coordinates relative to the footprint centroid): outline, layers, column height per x row, gap slope map. usage: python gapmap.py"""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); EVO = os.path.abspath(HERE + '/../../../../..'); sys.path.insert(0, EVO + '/ops'); import geom_compile as G
for d in ('0.800', '0.500'):
    F = G.fields(np.load(G.base_path(dict(base_mesh=f'human_study/al/meshes/cage_A_axial_mix_d{d}.npz')), allow_pickle=True)); m = F['layer'] == 0
    X, Y, H, D = F['x'][m] - F['cx'], F['y'][m] - F['cy'], F['hcol'][m], F['dout'][m]
    print(d, 'K', F['K'], 'cols', m.sum(), 'x', X.min().round(3), X.max().round(3), 'y', Y.min().round(3), Y.max().round(3), 'H', H.min().round(2), H.max().round(2), 'layer mm', (H.min() / F['K']).round(3), (H.max() / F['K']).round(3))
    print('   x values', np.unique(X.round(2))[:6], 'y values near 0', [v for v in np.unique(Y.round(2)) if abs(v) < .7])
    if d == '0.500':
        for i in np.unique(X.round(2)):
            q = np.isclose(X, i, atol=.02); print(f'{i:6.2f} halfwidth {abs(Y[q]).max():.2f} ', ' '.join(f'{H[q & (abs(abs(Y) - y) < .11)].mean():.2f}' if (q & (abs(abs(Y) - y) < .11)).any() else '  - ' for y in np.arange(.1, 6.3, .6)))
