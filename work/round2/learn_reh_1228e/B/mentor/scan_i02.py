"""Scan for I-02: fence height and first collar offset -> nodes shared between fence and strip, clearance, compiler checks. usage: python scan_i02.py H1 [FT ...]"""
import sys, json, warnings, numpy as np, make_specs as M, view
warnings.simplefilter('ignore'); G = view.G; M.save = lambda iid, tw, solid, phi, *a: S.update(name='scan', base_mesh=M.BASE, fabrication='interleave', solid=solid, phi=phi); S = {}; M.H1 = float(sys.argv[1])
for M.FT in [float(v) for v in sys.argv[2:]] or (1.46, 1.52, 1.58, 1.64):
    M.i02(False); out = []
    for d in ('0.800', '0.500'):
        s = dict(S, base_mesh=M.BASE.replace('0.800', d)); rep, a = G.compile_spec(s); b = np.load(G.base_path(s), allow_pickle=True); F = G.fields(b); h = a['solid'] & a['hard']; soft = a['solid'] & ~a['hard']; t = F['hcol'] / F['K']
        fe = h & (F['s_bot'] > .85) & (F['s_top'] > .85) & (F['dout'] < .62); up = h & (F['s_top'] < .8); cl = [(F['s_top'] - t / 2)[fe & (F['col'] == c)].min() - (F['s_top'] + t / 2)[up & (F['col'] == c)].max() for c in np.unique(F['col'][fe]) if (up & (F['col'] == c)).any()]
        out.append((d, 'built' if rep['built'] else [k for k, v in rep['checks'].items() if not v['ok']], 'void', rep['checks']['S4_void']['void_fraction_through_both_endplates'], 'unsup', rep['checks']['S5_overhang']['fraction'], 'shared', len(np.intersect1d(np.unique(b['hexes'][fe]), np.unique(b['hexes'][soft]))), 'clearance', round(min(cl), 2), round(float(np.mean(cl)), 2), round(max(cl), 2)))
    print('H1', M.H1, 'FT', M.FT, *out)
