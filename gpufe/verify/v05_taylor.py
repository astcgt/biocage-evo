"""V5 (tangent and residual are consistent): Taylor remainder of the assembled tangent against the residual, on a real
model state. At a chosen time and Newton iteration (default 2: after the first correction, so the state is not a
converged one and friction nodes are in stick, slip and open states) the run stops and tests:
  A. nodal dofs: R(e) = | r(x + e v) - r(x) + e K v | for a random direction v on the free nodes (largest node step
     e mm), K = the full tangent of newton._entries. An exact tangent gives R ~ e^2 (order 2); a tangent that leaves a
     term out gives R ~ e (order 1) once e is small enough, and the size of that term is the ratio R / (e |K v|) there.
  B. reduced dofs: the same with the reduced residual and the reduced tangent (rigid-body dofs, their geometric term and,
     in a dynamic step, the mass terms).
Each test is done three times: all contact passes active; contact switched off (elements, springs, inertia only);
frictionless contact only. The deliberate approximation of the contact tangent (the vertex normals of the master
surface are treated as constants) shows as order 1 in the tests with contact; its size is reported.
usage: CUDA_VISIBLE_DEVICES=n python v05_taylor.py <case.feb> <t_probe> [tag] [iteration] [solver option key=value ...]"""
import os, sys, numpy as np, torch
from prov import provenance, save
import feb, model as mdl, newton, contact
path, t_probe = sys.argv[1], float(sys.argv[2]); tag = sys.argv[3] if len(sys.argv) > 3 else 'probe'; IT = int(sys.argv[4]) if len(sys.argv) > 4 else 2
EPS = [10.0 ** -k for k in range(2, 9)]
class Stop(Exception): pass
rep = dict(prov=provenance([path], dict(t_probe=t_probe, iteration=IT)), eps=EPS, tests={})


def orders(R): return [float(np.log(R[i] / R[i + 1]) / np.log(EPS[i] / EPS[i + 1])) if R[i + 1] > 0 and R[i] > 0 else None for i in range(len(R) - 1)]


def nodal(s, x, label, only=None):
    N3 = 3 * s.m['N']; torch.manual_seed(0)
    v = torch.randn_like(x) * (~(s.fixed | s.is_rigid[:, None]))
    if only is not None: v = v * only[:, None]
    v = v / v.norm(dim=1).max()
    Rr, Cc, V = s._entries(x); Kv = torch.zeros(N3, dtype=x.dtype, device=x.device); Kv.index_add_(0, Rr, V * v.reshape(-1)[Cc])
    r0 = s.residual(x).reshape(-1); out = []
    for e in EPS: out.append(float((s.residual(x + e * v).reshape(-1) - r0 + e * Kv).norm()))
    kv = float(Kv.norm()); o = orders(out)
    rep['tests'][label] = dict(kind='nodal', remainder=out, order=o, Kv_norm=kv, first_order_rel=[R / (e * kv) for R, e in zip(out, EPS)])
    print(f'{label:44s} orders {[None if a is None else round(a, 2) for a in o]} rel first-order {[f"{R / (e * kv):.1e}" for R, e in zip(out, EPS)]}', flush=True)


def reduced(s, x, g, label):
    torch.manual_seed(1); Kr = s._assemble(x)
    v = torch.randn(s.nd, dtype=x.dtype, device=x.device); v = v / s._node_dmax(x, v)
    Kv = newton._to_t(Kr @ newton._to_cp(v)); g0 = s._gres(x)[0]; out = []
    for e in EPS:
        xn, saved = s._update(x, v, e); ge = s._gres(xn)[0]; s._restore_rb(saved); s._apply_rigid(x)
        out.append(float((ge - g0 + e * Kv).norm()))
    kv = float(Kv.norm()); o = orders(out)
    rep['tests'][label] = dict(kind='reduced', remainder=out, order=o, Kv_norm=kv, first_order_rel=[R / (e * kv) for R, e in zip(out, EPS)])
    print(f'{label:34s} orders {[None if a is None else round(a, 2) for a in o]} rel first-order {[f"{R / (e * kv):.1e}" for R, e in zip(out, EPS)]}', flush=True)


def probe(s, x, g, it):
    if s.t < t_probe - 1e-9 or it != IT: return
    s.o['probe'] = None; x = x.clone()
    states = {}
    for p in s.passes:
        if p.kind == 'sliding' and p.fric and p.mu > 0:
            p.forces(x, torch.zeros_like(x), 1.0 if p.plc is None else s.lc(p.plc))
            act = p.force_n > 0; states[p.name] = dict(nodes=int(len(p.s)), in_contact=int(act.sum()), stick=int((p.stick & act).sum()), slip=int((~p.stick & act).sum()), mu=float(p.mu))
    rep.update(t=s.t, step=s.ctl.get('analysis'), dynamic=bool(s.dyn), dt=s.dt_inc, friction_states=states, ndof=int(s.nd)); print('state', rep['t'], states, flush=True)
    nodal(s, x, 'A nodal, all terms'); reduced(s, x, g, 'B reduced, all terms')
    keep = list(s.passes)
    def mask(ps, slave_only=False):
        m = torch.zeros(s.m['N'], dtype=torch.bool, device=x.device)
        for p in ps:
            m[p.s] = True
            if not slave_only: m[p.tri.reshape(-1)] = True
        return m
    fr = [p for p in keep if p.kind == 'sliding' and p.fric]; fl = [p for p in keep if p.kind == 'sliding' and not p.fric]
    for nm, ps in (('friction', fr), ('frictionless', fl)):          # directions on the contact nodes only: the contact terms dominate
        if not ps: continue
        s.passes = ps; s._pattern = None
        nodal(s, x, f'C {nm} passes, slave nodes move', mask(ps, True)); nodal(s, x, f'C {nm} passes, slave + master nodes move', mask(ps))
    s.passes = [p for p in keep if p.kind == 'sliding' and not p.fric]; s._pattern = None
    nodal(s, x, 'A nodal, frictionless contact only')
    s.passes = []; s._pattern = None
    nodal(s, x, 'A nodal, no contact'); reduced(s, x, g, 'B reduced, no contact')
    s.passes = keep
    raise Stop()


import json as _json
OPTS = dict(verbose=False, log_every=0, probe=probe, compile_contact=False)
for _a in sys.argv[5:]:                                              # further solver options as key=value (JSON values), e.g. contact_points="gauss"
    _k, _v = _a.split('=', 1); OPTS[_k] = _json.loads(_v)
rep['prov']['solver_options'] = {k: v for k, v in OPTS.items() if k != 'probe'}
s = newton.NewtonSolver(mdl.build(feb.read(path)), OPTS)
try: s.run()
except Stop: pass
print('saved', save('v05_taylor_' + tag, rep))
