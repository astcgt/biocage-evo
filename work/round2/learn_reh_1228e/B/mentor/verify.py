"""Facts quoted in mentor.json: what differs between design and twin, unwanted bonds (shared nodes), slope under the landings (I-01), hard links (I-02, I-03), realised lean and roots (I-04), hand estimates of stiffness.
usage: python verify.py [0.800 | 0.500]   (one height per process, so both can run side by side)"""
import sys, warnings, functools, json, numpy as np, view, make_specs as M
from scipy import ndimage
from slope_map import rate
warnings.simplefilter('ignore'); G = view.G; _f = G.fields; _c = {}
def cached(base):
    k = len(base['hexes']); _c.setdefault(k, None); _c[k] = _c[k] or _f(base); return _c[k]
G.fields = cached; A = .04; IDS = ('I-01', 'I-02', 'I-03', 'I-04'); EH, ES = 625.0, 5.25; GS = ES / 2.9      # material genes of grammar designs, work/round2/learn_reh_1228e/config.json; nu soft 0.45
def sel(e, F): return G.region(e, F, [])
def squeeze(P, h):
    """height loss (mm) of a soft block of height h under the nominal pressure P: neo-Hookean, incompressible, free sides"""
    l = np.linspace(.2, 1, 8001); return h * (1 - l[np.argmin(abs(GS * (l ** -2 - l) - P))])
def hard_parts(F, m): l, c = ndimage.label(G.grid(F, m)); return c, np.sort(np.bincount(l.ravel())[1:])[::-1][:6].tolist()
for d in sys.argv[1:] or ('0.800', '0.500'):
    base = np.load(G.base_path(dict(base_mesh=f'human_study/al/meshes/cage_A_axial_mix_d{d}.npz')), allow_pickle=True); HX = base['hexes']
    L = {n: view.load(n, d) for i in IDS for n in (i, i + 't')}; F = L['I-01'][0]; X, Y, K, lay = F['x'] - F['cx'], abs(F['y'] - F['cy']), F['K'], F['layer']; sb, st, H = F['s_bot'], F['s_top'], F['hcol']; rt = rate(F); T, B0 = lay == K - 1, lay == 0
    share = lambda a, b: len(np.intersect1d(np.unique(HX[a]), np.unique(HX[b])))
    print(f'===== height {d}, K {K}')
    for i in IDS:
        a, b = L[i][1], L[i + 't'][1]; ds = a['solid'] != b['solid']; dm = a['solid'] & b['solid'] & (a['hard'] != b['hard']); q = ds | dm
        print(f"{i} vs twin: solid elements {a['solid'].sum()} / {b['solid'].sum()}, solid differs {ds.sum()}, material differs {dm.sum()}, contact columns that differ top/bottom {(ds & T).sum()} {(ds & B0).sum()}, contact material that differs top/bottom {(dm & T).sum()} {(dm & B0).sum()}")
        for n in (i, i + 't'):
            s, h = L[n][1]['solid'], L[n][1]['solid'] & L[n][1]['hard']; c, z = hard_parts(F, h); print(f'   {n}: hard parts {c} {z}, contact mm2 top {(s & T).sum() * A:.1f} (hard {(h & T).sum() * A:.1f}), bottom {(s & B0).sum() * A:.1f} (hard {(h & B0).sum() * A:.1f}), soft share of solid {(s & ~h).sum() / s.sum():.2f}')
    # I-01: gap opening towards the rear (mm per mm) under hard contact
    for n in ('I-01', 'I-01t'):
        h = L[n][1]['solid'] & L[n][1]['hard'] & T; r_, s_ = h & (X < -2.5), h & (X > 1) & (Y > 3.9)
        print(f'I-01 landings of {n}: all hard contact {h.sum() * A:.2f} mm2 opens {rt[h].mean():+.3f} per mm; rear x<-2.5: {r_.sum() * A:.2f} mm2 {rt[r_].mean():+.3f}; front corners: {s_.sum() * A:.2f} mm2 {rt[s_].mean():+.3f}, narrowing share {(rt[s_] < -.035).mean():.0%}')
    pa = L['I-01'][1]['solid'] & ~L['I-01'][1]['hard'] & T; ha = L['I-01'][1]['solid'] & L['I-01'][1]['hard'] & T; kh, kp = EH * ha.sum() * A / H[ha].mean(), ES * pa.sum() * A / 1.6; print(f'I-01 hand estimate: landings {kh:.0f} N/mm, pads {kp:.0f} N/mm (0.8 mm on both faces, free sides) -> landings carry {kh / (kh + kp):.0%}, mean pressure on them {100 * kh / (kh + kp) / (ha.sum() * A):.0f} MPa at 100 N')
    # I-02: fence, bands, strip
    a = L['I-02'][1]; s, h = a['solid'], a['solid'] & a['hard']; mid = (sb > M.P2 + .05) & (st > M.P2 + .05)
    fence = s & h & mid & (F['dout'] < .62); band = s & h & mid & (F['dout'] > 1.9); soft = s & ~h; up = s & h & (st < M.P2)
    gap_ = [st[fence & (F['col'] == c)].min() - .5 * H[F['col'] == c][0] / K - st[up & (F['col'] == c)].max() - .5 * H[F['col'] == c][0] / K for c in np.unique(F['col'][fence]) if (up & (F['col'] == c)).any()]
    c0, _ = hard_parts(F, h); c1, z1 = hard_parts(F, h & ~band); hs = H[soft].mean() - 2 * M.P2; ar = [(soft & (lay == k)).sum() * A for k in range(K // 2 - 2, K // 2 + 3)]
    print(f'I-02: fence {fence.sum()} elements, nodes shared with strip {share(fence, soft)}, with the upper plate {share(fence, up)}; bands {band.sum()} elements, nodes shared with strip {share(band, soft)}; clearance above the fence {min(gap_):.2f}..{max(gap_):.2f} mm; hard parts {c0}, without the bands {c1} {z1}')
    sh = np.intersect1d(np.unique(HX[fence]), np.unique(HX[soft])); print('      shared fence-strip nodes at (x, y, z)', [tuple(np.round(base['Q'][q] - [F['cx'], F['cy'], 0], 1).tolist()) for q in sh[:8]])
    print(f'I-02 strip: mid section {np.mean(ar):.1f} mm2, mean height {hs:.2f} mm, front (x>2) {H[soft & (X > 2)].mean() - 1.6:.2f}, rear (x<-2) {H[soft & (X < -2)].mean() - 1.6:.2f}; hand estimate: sideways GA/h {GS * np.mean(ar) / hs:.0f} N/mm (idea asks < 34), height EA/h without shape factor {ES * np.mean(ar) / hs:.0f} N/mm -> {squeeze(100 / np.mean(ar), hs):.2f} mm at 100 N, {squeeze(150 / np.mean(ar), hs):.2f} mm at 150 N (neo-Hookean, free sides); twin sideways {EH / 2.6 * np.mean(ar) / hs:.0f} N/mm')
    # I-03: pivots, columns, stops
    a = L['I-03'][1]; s, h = a['solid'], a['solid'] & a['hard']; mid = (sb > M.T3) & (st > M.T3); piv = h & mid & (abs(X - M.XP) < 1.0) & (Y > 2.8); stop = h & mid & ~piv; soft = s & ~h & mid; pil = soft & (Y < 1.3); col = soft & ~pil
    full = np.bincount(F['col'][mid & h], minlength=F['col'].max() + 1) == np.bincount(F['col'][mid], minlength=F['col'].max() + 1); pc = np.unique(F['col'][piv]); nk = [full[pc].sum() * A]; c0, _ = hard_parts(F, h); c1, z1 = hard_parts(F, h & ~piv); upl = s & h & (st < M.T3)
    cr = [(col & (lay == k) & (X < 0)).sum() * A for k in (K // 2 - 1, K // 2)]; cf = [(col & (lay == k) & (X > 0)).sum() * A for k in (K // 2 - 1, K // 2)]; pl = [(pil & (lay == k)).sum() * A for k in (K // 2 - 1, K // 2)]; hc = [H[col & (X < 0)].mean() - 2 * M.T3, H[col & (X > 0)].mean() - 2 * M.T3]
    kc = ES * (np.mean(cr) / hc[0] + np.mean(cf) / hc[1])
    print(f'I-03: hard parts {c0}, without the pivots {c1} {z1}; pivot neck both sides {min(nk):.2f} mm2 -> {100 / min(nk):.0f} MPa at 100 N, {1164 / min(nk):.0f} MPa at 1164 N if it carries all; stops share nodes with the upper plate {share(stop, upl)}, with the columns {share(stop, col)}; ridge with the columns {share(piv, col)}')
    print(f'I-03 columns: rear pair {np.mean(cr):.1f} mm2 x {hc[0]:.2f} mm free, front pair {np.mean(cf):.1f} mm2 x {hc[1]:.2f} mm free, printing pillar {np.mean(pl):.2f} mm2; hand estimate height stiffness of the four columns {kc:.0f} N/mm (pillar {ES * np.mean(pl) / hc[0]:.1f})')
    # I-04: lean, roots, counts per layer
    for n in ('I-04', 'I-04t'):
        a = L[n][1]; s, h = a['solid'], a['solid'] & a['hard']; soft = s & ~h; out = []; allf = np.zeros_like(s)
        for x0, y0, y1 in M.ROWS:
            z = soft & (Y > y0) & (Y < y1) & (X > x0 - .05) & (X < x0 + 1.9) & (st < M.HB + .4); lb, c = ndimage.label(G.grid(F, z)); v = lb[F['gi'], F['gj'], lay]; tip = np.unique(v[z & T & (X < x0 + 1.02)]); z = np.isin(v, tip) & z; allf |= z
            ks = np.unique(lay[z])[::-1]; xs = [X[z & (lay == k)].mean() for k in ks]; f = [k for k in ks if st[z & (lay == k)].mean() < M.HB]; w = [(z & (lay == k)).sum() for k in f]; lo = ks[-1]; under = z & (lay == lo); hb = np.array([h[(F['col'] == c_) & (lay == lo - 1)].any() for c_ in F['col'][under]])
            dz = st[z & (lay == f[-1])].mean() - st[z & (lay == f[0])].mean(); sh = np.mean([X[z & (lay == f[-1])].mean() - X[z & (lay == f[0])].mean()]); out.append(f'tip x {xs[0]:+.2f} root x {xs[-1]:+.2f}, lean of the free part {np.degrees(np.arctan(sh / dz)):.0f} deg, columns per free layer {min(w)}-{max(w)}, root columns on hard base {hb.mean():.0%}')
        print(f'{n}: fin elements per layer from the top {[int((allf & (lay == k)).sum()) for k in range(K - 1, K - 10, -1)]}, contact {(allf & T).sum() * A:.1f} mm2; hard parts {hard_parts(F, h)[0]}'); [print('     ', o) for o in out]
        post = h & (st > M.HP) & (st < M.HB) & np.any([(X > p[0]) & (X < p[1]) & (Y > p[2]) & (Y < p[3]) for p in M.POSTS], axis=0); print(f'      nodes shared by posts or ramp above the base and fins: {share(h & (st < M.HB), allf)}; highest hard point {st[h].min() - .5 * .2:.2f} mm below the upper bone')
    th = np.radians(M.LEAN); w = 1.0 * np.cos(th); L0 = (M.HB) / np.cos(th); by = sum(2 * (r[2] - r[1]) for r in M.ROWS); I_ = by * w ** 3 / 12
    kb, ks_, ka = 12 * ES * I_ / L0 ** 3, GS * by * w / L0 / 1.2, ES * by * w / L0; k = 1 / (np.sin(th) ** 2 * (1 / kb + 1 / ks_) + np.cos(th) ** 2 / ka); print(f'I-04 hand estimate (small bending, tip and root held): all fins {k:.0f} N/mm leaning, {ES * by * 1.0 / M.HB:.0f} N/mm upright -> leaning: {100 / k:.1f} mm at 100 N, more than the free height, so the fins fold; upright {squeeze(100 / by, M.HB):.2f} mm (neo-Hookean); free fin height {M.HB} mm, posts end {M.HP} mm below the bone')
