"""V5 (tangent and residual are consistent), step-free form, with the instrument checks as a gate in the program.

Same measure as v05d_tangent_ad.py (d = |K v + J v| / |K v|, J v by forward-mode automatic differentiation of the residual).
What is new: the three checks of the instrument itself run FIRST and write a gate report; the modes that produce the judged
numbers ('run', 'read') refuse to start unless that report exists and passes. So no main result exists before the gate is read.
  gate check 1  sliding block deck: 'all, frozen' < 1e-12 for every seed
  gate check 2  the same state: a planted relative error of 1e-6 reads 1e-6 within 10 %
  gate check 3  frictionless deck, symmetrised tangent K_s (shipped) and full tangent K_g at the same state and direction:
                the reading d_s = |K_s v + J v| / |K_s v| must equal the difference computed from the two tangents,
                p = |K_s v - K_g v| / |K_s v|, within 1e-8; the check is void (gate fails) if p < 1e-6 (no real term to read)
Why check 3 has this form: the size of the symmetrisation term depends on the direction v, so a fixed band for d_s has to be
guessed; the identity above holds for every direction.
usage: v05e_tangent_gate.py gate <gate> <slide.feb> <t> <it> <frictionless.feb> <t> <it> seeds=[..]      -> v2/v05e_<gate>_gate.json
       v05e_tangent_gate.py run  <gate> <tag> <case.feb> <t_probe> <iteration> [key=value ...] [seeds=[..]] -> v2/v05e_<tag>.json
       v05e_tangent_gate.py read <gate> <prefix> <tag> [<tag> ...]                                          -> v2/<prefix>_readout.json
"""
import os, sys, json, torch
import v05d_tangent_ad as B
from prov import provenance, save, OUT
import feb, model as mdl, newton, contact

G1 = 1e-12; G3 = 1e-8; G3_MIN = B.CTL
B.save = lambda name, rep: save(name.replace('v05d_', 'v05e_', 1), rep)


def gate_ok(gate):
    p = os.path.join(OUT, f'v05e_{gate}_gate.json')
    return os.path.exists(p) and json.load(open(p)).get('pass') is True


def sym_pair(path, t_probe, IT, seeds):
    """d_s and p for the shipped (symmetrised) tangent of a frictionless deck, per seed"""
    out = {}

    def probe(s, x, g, it):
        if s.t < t_probe - 1e-9 or it != IT: return
        s.o['probe'] = None; x = x.clone(); N = s.m['N']; s.residual(x)
        assert not s._nonsym(), 'the deck has an active non-symmetric term: no symmetrisation to read'

        def Kv_of(v):
            s._pattern = None; Rr, Cc, V = s._entries(x); return torch.zeros(3 * N, dtype=x.dtype, device=x.device).index_add_(0, Rr, V * v.reshape(-1)[Cc]).reshape(N, 3)
        for sd in seeds:
            torch.manual_seed(sd); v = torch.randn_like(x) * (~(s.fixed | s.is_rigid[:, None])); v = v / v.norm(dim=1).max()
            Ks = Kv_of(v); keep = s.o['matrix']; s.o['matrix'] = 'general'
            try: Kg = Kv_of(v)
            finally: s.o['matrix'] = keep; s._pattern = None
            B.FREEZE['x0'] = x
            try: J = torch.func.jvp(lambda y: s.residual(y), (x,), (v,))[1]
            finally: B.FREEZE['x0'] = None
            s.residual(x)
            out[str(sd)] = dict(d_s=float((Ks + J).norm() / Ks.norm()), p=float((Ks - Kg).norm() / Ks.norm()), d_g=float((Kg + J).norm() / Kg.norm()))
            print('sym pair seed', sd, out[str(sd)], flush=True)
        raise B.Stop()
    contact.vertex_normals = B._vn_patched
    s = newton.NewtonSolver(mdl.build(feb.read(path)), dict(verbose=False, log_every=0, probe=probe, compile_contact=False))
    try: s.run()
    except B.Stop: pass
    return out


def gate(name, slide, t1, i1, fl, t2, i2, seeds):
    B.run(f'{name}_gateslide', slide, t1, i1, dict(seeds=list(seeds)))
    A = json.load(open(os.path.join(OUT, f'v05e_{name}_gateslide.json'))).get('by_seed') or {}
    S = sym_pair(fl, t2, i2, seeds)
    c1 = bool(A) and all(T['all, frozen'] < G1 for T in A.values())
    c2 = bool(A) and all(abs(T['control'] / B.CTL - 1) <= B.CTL_BAND for T in A.values())
    c3 = bool(S) and all(q['p'] >= G3_MIN and abs(q['d_s'] - q['p']) <= G3 for q in S.values())
    rep = dict(prov=provenance([slide, fl], dict(seeds=list(seeds))), rule=dict(check1_below=G1, check2_control=B.CTL, check2_band=B.CTL_BAND, check3_within=G3, check3_min_term=G3_MIN),
               check1=dict(ok=c1, all_frozen=[T['all, frozen'] for T in A.values()]), check2=dict(ok=c2, control=[T['control'] for T in A.values()]),
               check3=dict(ok=c3, by_seed=S)); rep['pass'] = bool(c1 and c2 and c3)
    print('gate', rep['pass'], dict(check1=c1, check2=c2, check3=c3)); print('saved', save(f'v05e_{name}_gate', rep))
    raise SystemExit(0 if rep['pass'] else 5)


def read(gate_name, prefix, tags):
    out = dict(prov=provenance(), gate=gate_name, rule=dict(tol=B.TOL, control=B.CTL, control_band=B.CTL_BAND, min_cover=B.MIN_COVER), states={})
    for t in tags:
        p = os.path.join(OUT, f'v05e_{t}.json')
        out['states'][t] = B.judge(json.load(open(p))) if os.path.exists(p) else dict(verdict='not computable', why='no report')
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
    mode, a = sys.argv[1], sys.argv[2:]
    kv = lambda xs: {q.split('=', 1)[0]: json.loads(q.split('=', 1)[1]) for q in xs}
    if mode == 'gate': gate(a[0], a[1], float(a[2]), int(a[3]), a[4], float(a[5]), int(a[6]), kv(a[7:])['seeds'])
    if not gate_ok(a[0]): print(f'REFUSED: the instrument gate v05e_{a[0]}_gate.json is missing or did not pass; no main result is produced'); raise SystemExit(4)
    if mode == 'run': B.run(a[1], a[2], float(a[3]), int(a[4]), kv(a[5:]))
    elif mode == 'read': read(a[0], a[1], a[2:])
