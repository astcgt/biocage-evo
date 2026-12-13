"""V5 (part): closed-form element tangents (kern.K_*) against forward-mode autodiff of the gate 1 stress functions
(kern.elem_tangent_ad), on every element group of a deck, at a deformed state (reference + smooth field + noise) and with the
prestrain ramp fully on. Reports the largest entry difference relative to the largest entry of the group.
usage: CUDA_VISIBLE_DEVICES=n python v05_tangent.py <case.feb> [amplitude_mm=0.05]"""
import os, sys, json, time
from prov import provenance, save
import torch, feb, model as mdl, newton, kern
path = sys.argv[1]; amp = float(sys.argv[2]) if len(sys.argv) > 2 else 0.05
m = feb.read(path); M = mdl.build(m); s = newton.NewtonSolver(M, dict(verbose=False, log_every=0, compile=False))
s.t = 1.5                                                             # prestrain ramp on in the cage decks
torch.manual_seed(0); X = s.X0; x = X + amp * torch.sin(0.3 * X[:, [1, 2, 0]]) + 0.2 * amp * (torch.rand_like(X) - 0.5)
rep = dict(prov=provenance([path], dict(amp=amp)), groups=[]); worst = 0.0
for g in s.groups:
    prm, extra = s._tangent_params(g)
    n = min(len(g.conn), 4000); sl = slice(0, n)
    cut = lambda p: p[sl] if torch.is_tensor(p) and p.dim() >= 1 and p.shape[0] == len(g.conn) else p
    pp = tuple(cut(p) for p in prm); xe = x[g.conn[sl]]
    t0 = time.time(); Ka = kern.elem_tangent(g.kind, xe, g.G[sl], g.w[sl], pp, cut(extra) if extra is not None else None); torch.cuda.synchronize(); ta = time.time() - t0
    t0 = time.time(); Kd = kern.elem_tangent_ad(g.kind, xe, g.G[sl], g.w[sl], pp); torch.cuda.synchronize(); td = time.time() - t0
    err = float((Ka - Kd).abs().max() / Kd.abs().max()); asym = float((Ka - Ka.permute(0, 3, 4, 1, 2)).abs().max() / Ka.abs().max())
    rep['groups'].append(dict(kind=g.kind, elements=len(g.conn), tested=n, nodes=g.conn.shape[1], rel_err=err, asym=asym, closed_form=g.kind in ('neo', 'ortho', 'gentps'), t_closed=ta, t_ad=td))
    worst = max(worst, err); print(rep['groups'][-1], flush=True)
rep['max_rel_err'] = worst; rep['PASS'] = bool(worst <= 1e-9)
print('saved', save('v05_tangent_' + os.path.basename(os.path.dirname(path)), rep), 'max', worst, 'PASS', rep['PASS'])
