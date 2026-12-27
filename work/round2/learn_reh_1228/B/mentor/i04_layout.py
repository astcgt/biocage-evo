"""I-04: void and slope contrast (rear pads alone against pads + hard front, area-weighted net slope) for head and rib sizes. Geometry only. usage: python i04_layout.py"""
import numpy as np, warnings, make_specs as M, view; warnings.simplefilter('ignore'); G = view.G
F = G.fields(np.load(G.base_path(dict(base_mesh=M.BASE.replace('0.800', '0.500'))), allow_pickle=True)); lay = F['layer']; t = lay == 0
H = np.full((F['gi'].max() + 3, F['gj'].max() + 3), np.nan); H[F['gi'] + 1, F['gj'] + 1] = F['hcol']; g = np.nanmean([(H[2:, 1:-1] - H[1:-1, 1:-1]) / .2, (H[1:-1, 1:-1] - H[:-2, 1:-1]) / .2], axis=0); net = g[F['gi'], F['gj']] / 2; vol = F['hcol'] / F['K']
r = lambda e: G.region(e, F, [])
pads = r(M.box(-9, -.98, 2.6, 9)); front = (r(M.box(3.02, 9, 0, 2.4)) | r(M.I(M.ring(1.0), M.bx(-.98, 9)))) & ~pads; print(f'first layout (head x > 3.0, |y| < 2.4, ribs 1.0 mm): pads {net[pads & t].mean():+.3f}, hard front of the twin {net[front & t].mean():+.3f}, twin by area {net[(pads | front) & t].mean():+.3f}')
print('head from x / |y| to / rib width / hem from x : void, net slope pads, head, ribs, twin (all hard), contrast; areas pads head ribs')
for hx in (2.22, 2.42, 2.62):
    for hy in (2.4, 3.0, 3.6):
        for w in (.8, 1.0):
            for hem0 in (1.02, 2.02):
                pads = r(M.box(-9, -.98, 2.6, 9)); head = r(M.box(hx, 9, 0, hy)); ribs = r(M.I(M.ring(w), M.bx(-.98, 9))) & ~head; hem = r(M.I(M.ring(w + .4), M.bx(hem0, 9))) & ~head & ~ribs; band = r(M.I(M.ring(.8), M.box(-9, 0, 0, 2.6)))
                s = pads | head | ribs | hem | band; n = lambda m: net[m & t].mean(); print(hx, hy, w, hem0, ':', round(1 - vol[s].sum() / vol.sum(), 3), *(f'{n(m):+.3f}' for m in (pads, head, ribs, pads | head | ribs)), f'contrast {n(pads) - n(pads | head | ribs):+.3f}', *(round((m & t).sum() * .04, 1) for m in (pads, head, ribs)))
