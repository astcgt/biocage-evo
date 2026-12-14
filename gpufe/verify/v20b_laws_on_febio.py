"""Descriptive (no verdict): the gpufe contact and tie laws evaluated on FEBio's own states of one tied restart window, next to
FEBio's own sliding contact force. It separates "the laws differ on the same state" from "the path differs".

gpufe side: solver built from the window deck with auto_penalty_modulus='febio'; the tie is formed on FEBio's t 2.0 state of the
parent run and formed again on FEBio's t 3.5 state (as the FEBio restart does); per state the force of every pass on the cage
faces and their sum (a cage in balance gives zero: it carries no other load).
FEBio side: per-facet 'contact pressure' of the plot file (first interface on the facet set = the sliding one), summed as
pressure x current facet area vector over the top and the bottom face.

usage: v20b_laws_on_febio.py <FEBio parent dir> <window: flexion|extension> <tag> [nodes|gauss]     -> v20b_laws_on_febio_<tag>.json
(fourth argument: the gpufe option contact_points, default nodes; fifth: the rounding width of the penalty law in mm, default 1e-5 = the
value gpufe uses in dynamic steps. With the static-step value 0.005 the law is not the one of the window. Sixth: the option
contact_normal, master (default) or slave. Each state also gets 'sliding_minus_febio': the gpufe sliding force on the cage minus
FEBio's pressure resultant on the cage, x y z in N.)
"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
from prov import provenance, save, OUT
if __name__ != '__main__': raise SystemExit(0)                        # imported (load check): no run
import numpy as np, torch
ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, ROOT)
import feb, model as mdl, newton
from common import xplt
D, w, tag = os.path.abspath(sys.argv[1]), sys.argv[2], sys.argv[3]; W = os.path.join(D, 'w_' + w); CP = sys.argv[4] if len(sys.argv) > 4 else 'nodes'; DELTA = float(sys.argv[5]) if len(sys.argv) > 5 else 1e-5; CN = sys.argv[6] if len(sys.argv) > 6 else 'master'
fb = feb.read(os.path.join(W, 'case.feb')); s = newton.NewtonSolver(mdl.build(fb), dict(verbose=False, log_every=0, auto_penalty_modulus='febio', contact_points=CP, contact_normal=CN))
import contact; contact.DELTA = DELTA                                 # rounding width of the penalty law (gpufe uses 1e-5 mm in dynamic steps, 0.005 mm in static steps)
X0 = s.x.clone(); Xn = np.asarray(fb['X']); rep = dict(prov=provenance(), window=w, contact_points=CP, contact_normal=CN, contact_delta=DELTA, states={})
def gp(st, t):
    x = X0 + torch.tensor(np.asarray(st['node']['displacement'][0]).reshape(-1, 3), dtype=X0.dtype, device=X0.device); s.t = t; tot = np.zeros(3); r = {}
    for p in s.passes:
        psf = 1.0 if p.plc is None else float(s.lc(p.plc)); f = torch.zeros_like(x)
        if p.kind != 'tied': p.search(x); p.set_anchor(x)
        p.forces(x, f, psf); F = f[p.s].sum(0).cpu().numpy(); tot += F
        if np.abs(F).max() > 0: r[p.name + ':' + p.kind] = [float(v) for v in F]
    return x, dict(gpufe_law_force_on_cage=r, gpufe_law_cage_out_of_balance=[float(v) for v in tot])
def fe(st, sid):
    x = Xn + np.asarray(st['node']['displacement'][0]).reshape(-1, 3); r = {}
    for name in ('cage_top', 'cage_bot'):
        F = np.asarray(fb['surfaces'][name]); P = x[F]; nrm = 0.5 * np.cross(P[:, 2] - P[:, 0], P[:, 3] - P[:, 1])
        p = np.asarray(st['face']['contact pressure'][sid[name]])[:, 0]
        r[name] = dict(pressure_resultant=[float(v) for v in (p[:, None] * nrm).sum(0)], facets_with_pressure=int((p > 0).sum()), facets=int(len(p)))
    return dict(febio_sliding=r)
for st in xplt.read(os.path.join(D, 'case.xplt'))['states']:
    if abs(float(st['time']) - 2.0) < 1e-6:
        x, _ = gp(st, 2.0)
        for p in s.passes:
            if p.kind == 'tied': p.tie(x)
win = xplt.read(os.path.join(W, 'case.xplt')); sid = {v: k for k, v in win['surfaces'].items()}; first = True
for st in win['states']:
    t = round(float(st['time']), 6)
    if t < 3.5 - 1e-6: continue
    x, r = gp(st, t)
    if first:
        for p in s.passes:
            if p.kind == 'tied': p.tie(x)
        first = False; key = '3.5 before the tie is formed again'
    elif abs(t - 3.5) < 1e-6: continue
    else: key = '%.4f' % t
    r.update(fe(st, sid)); rep['states'][key] = r
    g = r['gpufe_law_force_on_cage']; f = r['febio_sliding']
    gs = np.sum([v for k, v in g.items() if k.endswith(':sliding')], axis=0)       # force on the cage; FEBio's is minus pressure x outward area
    r['sliding_minus_febio'] = [float(v) for v in gs + np.asarray(f['cage_top']['pressure_resultant']) + np.asarray(f['cage_bot']['pressure_resultant'])]
    print(key, '| gpufe law, z:', {k: round(v[2], 1) for k, v in g.items()}, 'out of balance', [round(v, 1) for v in r['gpufe_law_cage_out_of_balance']],
          '| FEBio sliding, z: top %.1f bot %.1f' % (f['cage_top']['pressure_resultant'][2], f['cage_bot']['pressure_resultant'][2]),
          '| sliding minus FEBio, xyz', [round(v, 3) for v in r['sliding_minus_febio']], flush=True)
print(save('v20b_laws_on_febio_' + tag, rep))
