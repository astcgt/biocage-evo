"""Facts quoted in mentor.json: what differs between design and twin, realised lean, hard walls between slots, pivot places, net slope under the contact sites, smallest hard cross-section.
usage: python verify.py > verify.out"""
import warnings, numpy as np, view, make_specs as M
warnings.simplefilter('ignore')
from scipy import ndimage
G = view.G; IDS = ('I-01', 'I-02', 'I-03', 'I-04', 'I-06', 'I-09', 'I-10'); A = .04
def slope(F):
    """per element: half the front-back gradient of the gap height = mean in-plane push of the two bone faces per unit squeeze (minus = towards the rear), and the gap slope in degrees"""
    H = np.full((F['gi'].max() + 3, F['gj'].max() + 3), np.nan); H[F['gi'] + 1, F['gj'] + 1] = F['hcol']; g = np.nanmean([(H[2:, 1:-1] - H[1:-1, 1:-1]) / .2, (H[1:-1, 1:-1] - H[:-2, 1:-1]) / .2], axis=0)
    return g[F['gi'], F['gj']] / 2
for d in ('0.800', '0.500'):
    L = {n: view.load(n, d) for i in IDS for n in (i, i + 't')}; F = L['I-01'][0]; X, Y, K = F['x'] - F['cx'], F['y'] - F['cy'], F['K']; lay = F['layer']; sb = np.minimum(F['s_top'], F['s_bot']); net = slope(F)
    print(f'===== height {d}, K {K}; net slope over the whole footprint {net[lay == 0].mean():+.3f} (senior: -0.083 at 0.500)')
    for i in IDS:
        a, b = L[i][1], L[i + 't'][1]; ds = a['solid'] != b['solid']; dh = a['solid'] & b['solid'] & (a['hard'] != b['hard']); fc = [((a['solid'] != b['solid']) & (lay == k)).sum() for k in (0, K - 1)]
        q = ds | dh; print(f"{i} vs twin: solid differs {ds.sum()}, material differs {dh.sum()}, contact columns that differ bottom/top {fc}, where: x {X[q].min():.1f}..{X[q].max():.1f}, |y| {abs(Y[q]).min():.1f}..{abs(Y[q]).max():.1f}, distance to the nearer face {sb[q].min():.2f}..{sb[q].max():.2f} mm")
        for n in (i, i + 't'):
            s, h = L[n][1]['solid'], L[n][1]['solid'] & L[n][1]['hard']; hc = [h[lay == k].sum() * A for k in range(K)]; lab, c = ndimage.label(G.grid(F, h)); sz = np.sort(np.bincount(lab.ravel())[1:])[::-1]; mid = [v for v in hc if v > 0]
            t = s & (lay == K - 1); print(f'   {n}: hard parts {c} (largest {sz[:7].tolist()}), smallest hard section over the height {min(mid):.1f} mm2, soft {round(float((s & ~h).sum() / s.sum()), 2)}, contact x>1: {(t & (X > 1)).sum() * A:.1f} mm2, x<-1: {(t & (X < -1)).sum() * A:.1f} mm2, net slope under the top contact {net[t].mean():+.3f}')
    # I-02 lean of every strut
    for n in ('I-02', 'I-02t'):
        h = L[n][1]['solid'] & L[n][1]['hard']
        for nm, p in (('rear', M.S02[0]), ('front', M.S02[1])):
            z = (abs(X - p['xh']) < 1.5) & (abs(Y - p['yh']) < 1.8) & h & (F['s_bot'] > p['tb'] + .4) & (F['s_top'] > p['ts'] + .4); ks = np.unique(lay[z]); full = [k for k in ks if (z & (lay == k)).sum() > .8 * max((z & (lay == q)).sum() for q in ks)]
            f0, f1 = z & (lay == full[0]), z & (lay == full[-1]); dx, dy = X[f1].mean() - X[f0].mean(), Y[f1].mean() - Y[f0].mean(); ln = np.mean(F['hcol'][z]) / K * len(ks)
            print(f'{n} {nm} strut (right side): head minus foot x {dx:+.2f} y {dy:+.2f} mm (y + = outside), hard height {ln:.2f} mm, lean front-back {np.degrees(np.arctan(dx / ln)):+.1f} deg, sideways {np.degrees(np.arctan(dy / ln)):+.1f} deg, together {np.degrees(np.arctan(np.hypot(dx, dy) / ln)):.1f} deg, section {(z & (lay == full[len(full) // 2])).sum() * A:.1f} mm2')
    # lean of the fins of I-03 and I-09 along a side bar
    for n, yc in (('I-03', 4.5), ('I-03t', 4.5), ('I-03', 1.1), ('I-03t', 1.1), ('I-09', 4.5), ('I-09t', 4.5)):
        soft = L[n][1]['solid'] & ~L[n][1]['hard'] & (abs(Y - yc) < .09) & (F['s_bot'] < 1.2); out = []
        lb, c = ndimage.label(G.grid(F, soft)[:, :, :], np.ones((3, 3, 3))); v = lb[F['gi'], F['gj'], lay]
        for k in range(1, c + 1):
            m = v == k; ks = np.unique(lay[m]); xs = [X[m & (lay == q)].mean() for q in ks]; zs = [F['s_bot'][m & (lay == q)].mean() for q in ks]; fr = [j for j, z in enumerate(zs) if z < (.4 if '3' in n else .5)]
            wid = [round((m & (lay == q)).sum() / len(np.unique(F['gj'][m & (lay == q)])) * .2, 1).item() for q in ks]; e = min(len(xs) - 1, next((j for j, w in enumerate(wid) if w > .85), len(xs)) - 1)
            out.append(f'tip x {xs[0]:+.2f} root x {xs[e]:+.2f} lean {np.degrees(np.arctan((xs[e] - xs[0]) / (zs[e] - zs[0] + 1e-9))):+.0f} deg (free part {np.degrees(np.arctan((xs[fr[-1]] - xs[0]) / (zs[fr[-1]] - zs[0] + 1e-9))) if len(fr) > 1 else 0:+.0f}), widths {wid}')
        print(n, 'fins at y', yc, 'lower face:'); [print('     ', o) for o in out]
    # I-10 lever
    for n in ('I-10', 'I-10t'):
        s, h = L[n][1]['solid'], L[n][1]['solid'] & L[n][1]['hard']; r = {}
        for k, nm in ((0, 'bottom'), (K - 1, 'top')):
            t = h & (lay == k); r[nm] = (X[t & (X < -1.5)].mean(), X[t & (X > 2)].mean())
        xr, xf = np.mean([v[0] for v in r.values()]), np.mean([v[1] for v in r.values()]); half = h & (abs(F['s_bot'] - F['hcol'] / 2) < .3) & (X < 2.2) & (X > -2.6); xp = X[half].mean(); ps = [(half & (lay == k)).sum() * A for k in np.unique(lay[half])]
        g = h & ~((X > xp - 1.5) & (X < xp + 1.5) & (sb > 1.2)); lab, c = ndimage.label(G.grid(F, g), np.ones((3, 3, 3))); sz = np.sort(np.bincount(lab.ravel())[1:])[::-1]
        print(f'{n}: contact lines rear {xr:.2f} front {xf:.2f}; pivot centre {xp:.2f}; front arm / rear arm {(xf - xp) / (xp - xr):.2f}; ideal place for 2:1 {xr + (xf - xr) / 3:.2f}, for 1:1 {(xr + xf) / 2:.2f}; pivot section both sides {min(ps):.1f} mm2; hard parts without the pivots {sz[:4].tolist()}')
    # sites
    t = lay == 0; s6 = L['I-06'][1]['solid']; fp = s6 & t & (X > 1.5); rf = s6 & t & (X < -1); print(f'I-06 front pads x {X[fp].min():.1f}..{X[fp].max():.1f} |y| {abs(Y[fp]).min():.1f}..{abs(Y[fp]).max():.1f}, {fp.sum() * A:.1f} mm2, net slope {net[fp].mean():+.3f} (gap slope {np.degrees(np.arctan(2 * net[fp].mean())):+.1f} deg); rear feet x {X[rf].min():.1f}..{X[rf].max():.1f} |y| {abs(Y[rf]).min():.1f}..{abs(Y[rf]).max():.1f}, {rf.sum() * A:.1f} mm2, net slope {net[rf].mean():+.3f} ({np.degrees(np.arctan(2 * net[rf].mean())):+.1f} deg)')
    s4 = L['I-04'][1]; pa = s4['solid'] & s4['hard'] & t; fr = L['I-04t'][1]['hard'] & s4['solid'] & t & ~pa; print(f'I-04 pads {pa.sum() * A:.1f} mm2 both, x {X[pa].min():.1f}..{X[pa].max():.1f} |y| {abs(Y[pa]).min():.1f}.., net slope {net[pa].mean():+.3f}; hard front area of the twin {fr.sum() * A:.1f} mm2, net slope {net[fr].mean():+.3f}; twin, by area {net[pa | fr].mean():+.3f}')
