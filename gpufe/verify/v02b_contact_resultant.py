"""V2b: the contact resultant of each interface on the SAME state. The gpufe contact laws are evaluated on the displacement
field of FEBio (plot states of one tied restart window, t >= 3.5) and compared with what FEBio itself writes for that state:
'contact force' (net force of the surface) and 'contact traction' (per facet) of the two cage faces.

usage: v02b_contact_resultant.py <FEBio parent dir> <window: flexion|extension> <tag>     -> v02b_<tag>.json

Three laws, all with auto_penalty_modulus='febio' and the dynamic-step rounding width 1e-5 mm (what a window run uses):
  nodes          contact_points='nodes'                              (gap and force at the slave nodes; the solver default)
  gauss_master   contact_points='gauss', contact_normal='master'     (at the facet integration points, master normal)
  gauss_slave    contact_points='gauss', contact_normal='slave'      (at the facet integration points, slave facet normal)
Per state and cage face (top: interface cage_C3, bottom: cage_C4):
  F_g   force of the gpufe sliding law on the cage face nodes (N, 3 components)
  F_f   FEBio's 'contact force' of the face
  M_g   moment of the gpufe nodal forces about the face centroid c;  M_f = sum (facet centroid - c) x (traction x facet area)
  e_F = |F_g - F_f| / |F_f|;   e_M = |M_g - M_f| / max(|M_f|, |F_f| r_g)   (r_g: radius of gyration of the face area about c)
Also written, not judged: the same for the facet-joint interfaces (augmented Lagrangian in FEBio: its multipliers are not in
the plot file, so the same-state force cannot be rebuilt), the sum of all gpufe forces on the cage with the tie formed as FEBio
does (t 2.0 state of the parent, again at t 3.5), and the reader check sum(traction x area) against 'contact force'.
The program judges nothing; v02b_read.py applies the registered rules.
"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
from prov import provenance, save, OUT
if __name__ != '__main__': raise SystemExit(0)                        # imported (load check): no run
import numpy as np, torch
ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, ROOT)
import feb, model as mdl, newton, contact
from common import xplt
D, w, tag = os.path.abspath(sys.argv[1]), sys.argv[2], sys.argv[3]; W = os.path.join(D, 'w_' + w)
LAWS = dict(nodes=dict(contact_points='nodes'), gauss_master=dict(contact_points='gauss', contact_normal='master'),
            gauss_slave=dict(contact_points='gauss', contact_normal='slave'))
FACE = {'cage_C3': 'cage_top', 'cage_C4': 'cage_bot'}; DELTA = 1e-5
fb = feb.read(os.path.join(W, 'case.feb')); Xn = np.asarray(fb['X'])
par = xplt.read(os.path.join(D, 'case.xplt')); win = xplt.read(os.path.join(W, 'case.xplt')); sid = {v: k for k, v in win['surfaces'].items()}
rep = dict(prov=provenance(), parent=os.path.relpath(D, os.path.dirname(os.path.dirname(ROOT))), window=w, contact_delta=DELTA, laws=LAWS, face_of_interface=FACE, states={}, gates={})
def disp(st): return np.asarray(st['node']['displacement'][0]).reshape(-1, 3)
def febio_side(st):
    x = Xn + disp(st); r = {}
    for name in FACE.values():
        F = np.asarray(fb['surfaces'][name]); P = x[F]; av = 0.5 * np.cross(P[:, 2] - P[:, 0], P[:, 3] - P[:, 1]); A = np.linalg.norm(av, axis=1)
        cen = P.mean(1); c = (A[:, None] * cen).sum(0) / A.sum(); rg = float(np.sqrt((A * ((cen - c) ** 2).sum(1)).sum() / A.sum()))
        tr = np.asarray(st['face']['contact traction'][sid[name]]); cf = np.asarray(st['face']['contact force'][sid[name]]).reshape(-1)
        fA = tr * A[:, None]
        r[name] = dict(F=[float(v) for v in cf], F_from_traction=[float(v) for v in fA.sum(0)], M=[float(v) for v in np.cross(cen - c, fA).sum(0)], c=[float(v) for v in c], r_g=rg,
                       facets_loaded=int((np.abs(tr).sum(1) > 0).sum()), facets=int(len(tr)))
    r['facet_joints'] = {n: [float(v) for v in np.asarray(st['face']['contact force'][k]).reshape(-1)] for k, n in win['surfaces'].items() if '_FC_' in n and k in st['face']['contact force']}
    return r
model = mdl.build(fb); res = {}
for law, opt in LAWS.items():
    s = newton.NewtonSolver(model, dict(verbose=False, log_every=0, auto_penalty_modulus='febio', **opt)); contact.DELTA = DELTA; X0 = s.X0.clone()
    for p in s.passes:
        if p.name in FACE and p.kind != 'tied':
            rep['gates'].setdefault('slave_nodes_are_face_nodes', {})[law + ':' + p.name] = bool(set(p.s.cpu().numpy().tolist()) == set(np.asarray(fb['surfaces'][FACE[p.name]]).reshape(-1).tolist()))
    def state(st, t):
        x = X0 + torch.tensor(disp(st), dtype=X0.dtype, device=X0.device); s.t = t; return x
    for st in par['states']:
        if abs(float(st['time']) - 2.0) < 1e-6:
            x = state(st, 2.0)
            for p in s.passes:
                if p.kind == 'tied': p.tie(x)
    first = True
    for st in win['states']:
        t = round(float(st['time']), 6)
        if t < 3.5 - 1e-6: continue
        if abs(t - 3.5) < 1e-6 and not first: continue                   # the restart file repeats the t 3.5 state
        x = state(st, t); key = '%.4f' % t; fe = res.setdefault(key, febio_side(st)); out = {}; tot = np.zeros(3); fj = {}
        for p in s.passes:
            psf = 1.0 if p.plc is None else float(s.lc(p.plc)); f = torch.zeros_like(x)
            if p.kind != 'tied': p.search(x); p.set_anchor(x)
            p.forces(x, f, psf); fs = f[p.s].cpu().numpy()
            if p.name in FACE or p.name.startswith('tie_cage'): tot += fs.sum(0)
            if p.name in FACE and p.kind != 'tied':
                c = np.asarray(fe[FACE[p.name]]['c']); xs = x[p.s].cpu().numpy()
                out[FACE[p.name]] = dict(F=[float(v) for v in fs.sum(0)], M=[float(v) for v in np.cross(xs - c, fs).sum(0)])
            elif '_FC' in p.name: fj.setdefault(p.name, []).append([float(v) for v in fs.sum(0)])
        out['cage_out_of_balance'] = [float(v) for v in tot]; out['facet_joints'] = fj
        rep['states'].setdefault(key, dict(febio=fe))[law] = out
        if first:                                                         # FEBio forms the tie again at the restart
            for p in s.passes:
                if p.kind == 'tied': p.tie(x)
            first = False
    del s; torch.cuda.empty_cache()
for key, r in rep['states'].items():
    fe = r['febio']; line = []
    for name in FACE.values():
        Ff = np.asarray(fe[name]['F']); Mf = np.asarray(fe[name]['M']); nF = float(np.linalg.norm(Ff))
        fe[name]['reader_check'] = float(np.linalg.norm(np.asarray(fe[name]['F_from_traction']) - Ff) / nF) if nF > 0 else None
        for law in LAWS:
            g = r[law][name]
            g['e_F'] = float(np.linalg.norm(np.asarray(g['F']) - Ff) / nF) if nF > 0 else None
            den = max(float(np.linalg.norm(Mf)), nF * fe[name]['r_g'])
            g['e_M'] = float(np.linalg.norm(np.asarray(g['M']) - Mf) / den) if den > 0 else None
        line.append('%s |F_f| %.1f e_F %s' % (name, nF, ' '.join('%s %.4f' % (l, r[l][name]['e_F']) for l in LAWS) if nF > 0 else 'n/a'))
    print(key, '|', ' | '.join(line), flush=True)
print(save('v02b_' + tag, rep))
