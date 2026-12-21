"""V5 (tangent and residual are consistent), step-free form: K v against the forward-mode derivative of the residual.

The Taylor test (v05c_taylor_normals.py) needs a range of step sizes between the non-linearity of the friction law and the
round-off floor; in a dynamic load-window state of the production model that range is too narrow. This check needs no step:
  d = | K v + J v | / | K v |        J v = d/de r(x + e v) at e = 0, by forward-mode automatic differentiation of the
                                     residual as the solver computes it (torch.func.jvp through solver.residual: elements,
                                     springs, pressure, contact forces of contact.sliding_fn / tied_fn)
The contact blocks of K come from a different function (contact.pair_forces*, newton._entries), the element blocks from the
element tangent code, so d compares two code paths. All nodes are in the check (no pair is left out): the derivative is
taken on the branch (open / stick / slip, master triangle) that the state x is on.
Per state and seed (direction v random on the free nodes, largest node step 1):
  all, exact      d with the residual as shipped                       -> size of the vertex-normal approximation (whole model)
  all, frozen     d with the vertex normals held at their values at x  -> the judged number
  contact, exact / frozen   the same for the contact part alone: K_c v = (K - K without contact) v against the derivative of
                  the contact forces; denominator |K_c v|
  control         (1 + 1e-6) K v against J v, frozen: must read 1e-6 within 10 % (the check resolves a term of that size)
A state passes if, for every seed, 'all, frozen' <= TOL (1e-8) and the control reads 1e-6 within 10 %.
Not in this check: the reduction to rigid-body and joint dofs (newton._assemble; the Taylor test covers it where its reduced
tests are computable), contact at facet integration points (contact_points='gauss', off by default).
usage: v05d_tangent_ad.py run <tag> <case.feb> <t_probe> <iteration> [solver option key=value ...] [seeds=[..]]   -> v2/v05d_<tag>.json
       v05d_tangent_ad.py read <prefix> <tag> [<tag> ...]                                                        -> v2/<prefix>_readout.json
"""
import os, sys, json, torch
from prov import provenance, save, OUT
import feb, model as mdl, newton, contact

TOL = 1e-8                                                           # 'all, frozen' at or below this: K is the derivative of the residual
CTL = 1e-6; CTL_BAND = 0.1                                           # planted relative error and the band its reading must be in
MIN_COVER = 10                                                       # slave nodes of a contact state that a passing model state must hold
FREEZE = dict(x0=None); _vn = contact.vertex_normals


def _vn_patched(x, tri_all):                                         # vertex normals at the base state while FREEZE is set
    return _vn(FREEZE['x0'] if FREEZE['x0'] is not None else x, tri_all)


class Stop(Exception): pass


def run(tag, path, t_probe, IT, opts):
    SEEDS = [int(a) for a in opts.pop('seeds', [0])]
    rep = dict(prov=provenance([path], dict(t_probe=t_probe, iteration=IT)), rule=dict(tol=TOL, control=CTL, control_band=CTL_BAND), seeds=SEEDS, by_seed={})
    contact.vertex_normals = _vn_patched

    def probe(s, x, g, it):
        if s.t < t_probe - 1e-9 or it != IT: return
        s.o['probe'] = None; x = x.clone(); N = s.m['N']; states = {}; cov = dict(stick=0, slip=0, frictionless=0)
        s.residual(x)
        for i, p in enumerate(s.passes):                              # key = pass number and name (a surface pair can have two passes)
            if p.kind != 'sliding': states[f'{i} {p.name}'] = dict(kind=p.kind, points=bool(p.pt)); continue
            act = p.force_n > 0
            if p.fric and p.mu > 0:
                st, sl = int((p.stick & act).sum()), int((~p.stick & act).sum()); cov['stick'] += st; cov['slip'] += sl
                states[f'{i} {p.name}'] = dict(nodes=int(len(p.force_n)), in_contact=int(act.sum()), stick=st, slip=sl, mu=float(p.mu), points=bool(p.pt))
            else:
                cov['frictionless'] += int(act.sum()); states[f'{i} {p.name}'] = dict(nodes=int(len(p.force_n)), in_contact=int(act.sum()), mu=0.0, points=bool(p.pt))
        ns = bool(s._nonsym()); s._nonsym = lambda: ns                # K without contact keeps the tangent form of the full model
        rep.update(t=s.t, dynamic=bool(s.dyn), passes=states, slave_nodes=cov, ndof=int(s.nd), nonsym=ns); print('state', s.t, states, flush=True)
        keep = list(s.passes)

        def Kv_of(v):
            Rr, Cc, V = s._entries(x); return torch.zeros(3 * N, dtype=x.dtype, device=x.device).index_add_(0, Rr, V * v.reshape(-1)[Cc]).reshape(N, 3)

        def fc(y):
            f = torch.zeros_like(y); s.contacts_f(y, f); return f
        for sd in SEEDS:
            torch.manual_seed(sd); v = torch.randn_like(x) * (~(s.fixed | s.is_rigid[:, None])); v = v / v.norm(dim=1).max()
            Ka = Kv_of(v); s.passes = []; s._pattern = None; Ke = Kv_of(v); s.passes = keep; s._pattern = None; Kc = Ka - Ke
            T = dict(Kv_norm=float(Ka.norm()), Kcv_norm=float(Kc.norm()))
            for name, x0 in (('exact', None), ('frozen', x)):
                FREEZE['x0'] = x0
                try:
                    Ja = torch.func.jvp(lambda y: s.residual(y), (x,), (v,))[1]; Jc = torch.func.jvp(fc, (x,), (v,))[1]
                finally: FREEZE['x0'] = None
                T['all, ' + name] = float((Ka + Ja).norm() / Ka.norm())
                T['contact, ' + name] = float((Kc + Jc).norm() / Kc.norm()) if float(Kc.norm()) > 0 else None
                if name == 'frozen': T['control'] = float(((1 + CTL) * Ka + Ja).norm() / Ka.norm())
            s.residual(x); rep['by_seed'][str(sd)] = T
            print('seed', sd, {k: ('%.3e' % v if v is not None else None) for k, v in T.items()}, flush=True)
        raise Stop()

    O = dict(verbose=False, log_every=0, probe=probe, compile_contact=False); O.update(opts)
    rep['prov']['solver_options'] = {k: v for k, v in O.items() if k != 'probe'}
    s = newton.NewtonSolver(mdl.build(feb.read(path)), O)
    try: s.run()
    except Stop: pass
    rep['reached'] = bool(rep['by_seed'])
    print('saved', save('v05d_' + tag, rep))


def judge(rep):
    B = rep.get('by_seed') or {}
    if not B: return dict(verdict='not computable', why='probe state not reached')
    ctl = all(abs(T['control'] / CTL - 1) <= CTL_BAND or T['all, frozen'] > TOL for T in B.values())    # with a real term above TOL the control reading is not 1e-6
    worst = max(T['all, frozen'] for T in B.values())
    v = 'not computable' if not ctl else ('pass' if worst <= TOL else 'fail')
    cov = rep.get('slave_nodes', {})
    mx = lambda k: max((T[k] for T in B.values() if T.get(k) is not None), default=None)
    return dict(verdict=v, all_frozen_max=worst, all_exact_max=mx('all, exact'), contact_frozen_max=mx('contact, frozen'), contact_exact_max=mx('contact, exact'),
                control=[T['control'] for T in B.values()], control_ok=ctl, slave_nodes=cov, states_covered=[k for k in ('stick', 'slip', 'frictionless') if cov.get(k, 0) >= MIN_COVER],
                dynamic=rep.get('dynamic'), friction_active=bool(cov.get('stick', 0) + cov.get('slip', 0)), nonsym=rep.get('nonsym'), t=rep.get('t'),
                matrix=rep['prov'].get('solver_options', {}).get('matrix', 'spd'), seeds=rep.get('seeds'))


def read(prefix, tags):
    out = dict(prov=provenance(), rule=dict(tol=TOL, control=CTL, control_band=CTL_BAND, min_cover=MIN_COVER), states={})
    for t in tags:
        p = os.path.join(OUT, f'v05d_{t}.json')
        out['states'][t] = judge(json.load(open(p))) if os.path.exists(p) else dict(verdict='not computable', why='no report')
    S = out['states']; vs = [s['verdict'] for s in S.values()]; ok = [s for s in S.values() if s['verdict'] == 'pass']
    out['states_covered'] = sorted({k for s in ok for k in s['states_covered']})
    out['states_not_covered'] = [k for k in ('stick', 'slip', 'frictionless') if k not in out['states_covered']]
    out['dynamic_friction_states_passed'] = [t for t, s in S.items() if s['verdict'] == 'pass' and s.get('dynamic') and s.get('friction_active')]
    out['verdict'] = 'fail' if 'fail' in vs else ('not computable' if 'not computable' in vs else
                                                 ('pass' if not out['states_not_covered'] and out['dynamic_friction_states_passed'] else 'not covered'))
    for k in ('all_frozen_max', 'all_exact_max', 'contact_frozen_max', 'contact_exact_max'):
        vals = [s[k] for s in S.values() if s.get(k) is not None]; out[k] = max(vals) if vals else None
    for t, s in S.items(): print(t, s['verdict'], {k: s.get(k) for k in ('all_frozen_max', 'all_exact_max', 'contact_frozen_max', 'contact_exact_max', 'control_ok', 'states_covered', 'dynamic')})
    print('verdict', out['verdict'], 'covered', out['states_covered'], 'dynamic friction states passed', out['dynamic_friction_states_passed'])
    print('saved', save(prefix + '_readout', out))


if __name__ == '__main__':
    if sys.argv[1] == 'run':
        run(sys.argv[2], sys.argv[3], float(sys.argv[4]), int(sys.argv[5]), {a.split('=', 1)[0]: json.loads(a.split('=', 1)[1]) for a in sys.argv[6:]})
    else: read(sys.argv[2], sys.argv[3:])
