"""V5 (tangent and residual are consistent), registered form: Taylor remainder of the assembled tangent against the residual
at a model state, with the one deliberate approximation of the contact tangent separated from everything else.

The contact tangent treats the unit vertex normals of the master surface as constants (contact.pair_forces* take them as
arguments). The test therefore measures every remainder twice:
  exact   R(e) = | r(x + e v) - r(x) + e K v |              the residual as the solver computes it
  frozen  the same, but r(x + e v) is evaluated with the vertex normals held at their values at x
If the normals are the ONLY term left out of the tangent, 'frozen' has order 2 wherever 'exact' has order 1, and the size of
the first-order term of 'exact', R / (e |K v|), is the size of the approximation.
Tests (direction v random, largest node step 1 mm, e = 3.2e-4 ... 1e-9 mm in quarter decades; seeds of v: option seeds=[...], every seed is a full set of tests and the worst seed decides):
  E   no contact (elements, springs, inertia): nodal and reduced dofs
  FR  friction passes only, v on slave nodes / on slave + master nodes        (exact and frozen)
  FL  frictionless passes only, the same                                       (exact and frozen)
  A   all terms: nodal and reduced                                             (exact and frozen)
  CTL control: all terms with the tangent scaled by 1.001 (frozen): the test must show order 1 with a first-order size near 1e-3
  CTL2 the same with 1.0001 (reported, not required: tells whether a missing term of relative size 1e-4 would be seen)
Step sizes and switching pairs. The contact law has kinks (open / stick / slip, change of master triangle, of the part of the
triangle the projection lies on (face / edge / corner), of the zone of the rounded penalty); the plan says to stay away from them.
  nodal tests    between two consecutive step sizes the remainder is taken over the rows of the nodes that are NOT the slave
                 node or a master node of a pair that changed its state at either step size (a pair's force acts on these
                 nodes only). With no switch this is the full remainder. The slave nodes in stick, in slip and in frictionless
                 contact that stay in the test are reported for every pair of step sizes.
  reduced tests  a step size counts only if no pair changed its state (the rows cannot be separated in reduced dofs).
A pair of step sizes counts if both remainders are at least 100 times the round-off floor R(1e-12). A test needs at least 3
counted pairs, else it is 'not computable'. The ORDER OF A TEST is read on the 3 smallest counted pairs (the asymptotic range:
with a stick range of nanometres the friction force is strongly non-linear at larger steps, so larger steps show an order
below 2 that is not a tangent error). A test passes if these 3 orders are in [1.9, 2.1]; it fails if they are not and the
order of the smallest pair is below 1.5 (a first-order term is seen, as in the control); otherwise it is 'not resolved' (the
asymptotic range lies below the round-off floor) and R / (e |K v|) at the smallest counted step is an upper bound of a
first-order term.
Not in this test: contact evaluated at facet integration points (option contact_points='gauss', off by default); the state
records of such passes are skipped and no pass-only test is made for them.
usage: v05c_taylor_normals.py deck <tag> <mu> [press drag]                                                       -> v2/runs/v05c_<tag>/case.feb
       v05c_taylor_normals.py run <tag> <case.feb> <t_probe> <iteration> [solver option key=value ...]   -> v2/v05c_<tag>.json
       v05c_taylor_normals.py read <prefix> <tag> [<tag> ...]                                            -> v2/<prefix>_readout.json
"""
import os, sys, json, numpy as np, torch
from prov import provenance, save, OUT
import feb, model as mdl, newton, contact

EPS = [10.0 ** (-k / 4) for k in range(14, 37)]                      # 3.2e-4 ... 1e-9 mm in quarter decades
E_FLOOR = 1e-12; FLOOR_FACTOR = 100.0; MIN_PAIRS = 3; N_JUDGED = 3   # the order is judged on the N_JUDGED smallest counted pairs of step sizes
FAIL_BELOW = 1.5                                                     # judged orders outside the band: order of the smallest pair below this = a first-order term is seen (fail); else 'not resolved'
MIN_COVER = 10                                                       # a contact state is 'covered' by a model state if at least this many slave nodes in it stay in the all-terms test
LO, HI = 1.9, 2.1                                                    # plan threshold for the order
CTL_SCALE = 1.001; CTL_LO, CTL_HI = 0.5e-3, 2e-3                      # control: the planted 0.1 % error must be seen at this size
CTL2_SCALE = 1.0001; CTL2_LO, CTL2_HI = 0.5e-4, 2e-4                  # second control: a planted 0.01 % error (reported: what the state can resolve)
FREEZE = dict(x0=None); _vn = contact.vertex_normals; SEED = [0]


def _vn_patched(x, tri_all):                                         # vertex normals at the base state while FREEZE is set
    return _vn(FREEZE['x0'] if FREEZE['x0'] is not None else x, tri_all)


class Stop(Exception): pass


def parts(s, x):
    """per sliding pass, after a residual evaluation at x: (pass, state of every slave node (n, 6) = [0 open / 1 stick / 2 slip,
    master triangle (3 node numbers), part of the triangle (bit pattern of zero area coordinates), zone of the rounded penalty], triangle)."""
    out = []
    for p in s.passes:
        if p.kind != 'sliding' or p.pt: continue
        act = p.force_n > 0; tri, Lk = p.project(x)[:2]
        z = p.gap + p.lam / p.k; d = contact.DELTA                    # argument of the rounded penalty (contact.smooth_pos)
        reg = ((Lk <= 0).to(torch.int64) * torch.tensor([1, 2, 4], device=x.device)).sum(1)
        st = torch.where(act, torch.where(p.stick, 1, 2), 0)
        out.append((p, torch.cat([st[:, None].to(torch.int64), tri.to(torch.int64), reg[:, None], torch.where(z <= -d / 2, 0, torch.where(z < d / 2, 1, 2))[:, None].to(torch.int64)], 1), tri))
    return out


def signature(s, x):
    P = parts(s, x)
    return torch.cat([a.reshape(-1) for _, a, _ in P]) if P else torch.zeros(0, dtype=torch.int64)


def switched(s, P0, x, N):
    """node mask: slave node and master nodes (at the base state and now) of every pair whose state differs from P0."""
    m = torch.zeros(N, dtype=torch.bool, device=x.device)
    for (p, a0, t0), (_, a1, t1) in zip(P0, parts(s, x)):
        ch = (a0 != a1).any(1)
        m[p.s[ch]] = True; m[t0[ch].reshape(-1)] = True; m[t1[ch].reshape(-1)] = True
    return m


def nodal(s, x, only=None, frozen=False, scale=1.0):
    """nodal Taylor test; between two consecutive step sizes the remainder is taken over the rows of the nodes that are not the
    slave node or a master node of a pair that changed its state at either step size (with no switch: all rows)."""
    N = s.m['N']; N3 = 3 * N; torch.manual_seed(SEED[0])
    v = torch.randn_like(x) * (~(s.fixed | s.is_rigid[:, None]))
    if only is not None: v = v * only[:, None]
    v = v / v.norm(dim=1).max()
    Rr, Cc, V = s._entries(x); Kv = scale * torch.zeros(N3, dtype=x.dtype, device=x.device).index_add_(0, Rr, V * v.reshape(-1)[Cc])
    r0 = s.residual(x).reshape(-1); P0 = parts(s, x); D, M = [], []
    FREEZE['x0'] = x if frozen else None
    try:
        for e in EPS + [E_FLOOR]:
            xp = x + e * v; D.append(s.residual(xp).reshape(-1) - r0 + e * Kv); M.append(switched(s, P0, xp, N))
    finally: FREEZE['x0'] = None
    s.residual(x)
    od, rows, size = [], [], None
    for i in range(len(EPS) - 1):
        keep = ~(M[i] | M[i + 1] | M[-1]); k3 = keep[:, None].expand(N, 3).reshape(-1)
        Ra, Rb, fl, kv = float(D[i][k3].norm()), float(D[i + 1][k3].norm()), float(D[-1][k3].norm()), float(Kv[k3].norm())
        cov = dict(stick=0, slip=0, frictionless=0)
        for p, a0, _ in P0:
            kk = keep[p.s] if only is None else keep[p.s] & only[p.s]
            if p.fric and p.mu > 0: cov['stick'] += int(((a0[:, 0] == 1) & kk).sum()); cov['slip'] += int(((a0[:, 0] == 2) & kk).sum())
            else: cov['frictionless'] += int(((a0[:, 0] != 0) & kk).sum())
        ok = min(Ra, Rb) >= FLOOR_FACTOR * fl and Rb > 0
        row = dict(e=[EPS[i], EPS[i + 1]], counted=bool(ok), nodes_left_out=int((~keep).sum()), slave_nodes_in_test=cov, remainder=[Ra, Rb], floor=fl)
        if ok:
            row['order'] = float(np.log(Ra / Rb) / np.log(EPS[i] / EPS[i + 1])); od.append(row['order']); size = Rb / (EPS[i + 1] * kv); row['first_order_rel'] = size
        rows.append(row)
    jd = [r for r in rows if r['counted']][-N_JUDGED:]
    return dict(pairs=rows, orders=od, n_pairs=len(od), computable=len(od) >= MIN_PAIRS, order_min=min(od[-N_JUDGED:]) if od else None, order_max=max(od[-N_JUDGED:]) if od else None,
                order_last=od[-1] if od else None, first_order_rel_at_smallest_counted=size, nodes=N, nodes_left_out_max=max([r['nodes_left_out'] for r in jd], default=None),
                in_test_min={k: min([r['slave_nodes_in_test'][k] for r in jd], default=0) for k in ('stick', 'slip', 'frictionless')})


def summarize(R, floor, same, kv):
    ok = [bool(same[i]) and R[i] >= FLOOR_FACTOR * floor for i in range(len(EPS))]
    pairs = [(i, float(np.log(R[i] / R[i + 1]) / np.log(EPS[i] / EPS[i + 1]))) for i in range(len(EPS) - 1) if ok[i] and ok[i + 1]]
    od = [o for _, o in pairs]; last = max([i + 1 for i, _ in pairs], default=None)
    return dict(remainder=R, floor=floor, counted=ok, state_unchanged=[bool(a) for a in same], orders=od, n_pairs=len(od),
                computable=len(od) >= MIN_PAIRS, order_min=min(od[-N_JUDGED:]) if od else None, order_max=max(od[-N_JUDGED:]) if od else None, order_last=od[-1] if od else None,
                first_order_rel=[r / (e * kv) for r, e in zip(R, EPS)], first_order_rel_at_smallest_counted=(R[last] / (EPS[last] * kv)) if last is not None else None,
                Kv_norm=kv)


def reduced(s, x, frozen=False, scale=1.0):
    torch.manual_seed(SEED[0] + 1); Kr = s._assemble(x)
    v = torch.randn(s.nd, dtype=x.dtype, device=x.device); v = v / s._node_dmax(x, v)
    Kv = scale * newton._to_t(Kr @ newton._to_cp(v)); g0 = s._gres(x)[0]; sig0 = signature(s, x); out, same = [], []
    FREEZE['x0'] = x.clone() if frozen else None
    try:
        for e in EPS + [E_FLOOR]:
            xn, saved = s._update(x, v, e); ge = s._gres(xn)[0]; same.append(bool((signature(s, xn) == sig0).all()))
            s._restore_rb(saved); s._apply_rigid(x); out.append(float((ge - g0 + e * Kv).norm()))
    finally: FREEZE['x0'] = None
    s._gres(x)
    return summarize(out[:-1], out[-1], same[:-1], float(Kv.norm()))


def run(tag, path, t_probe, IT, opts):
    rep = dict(prov=provenance([path], dict(t_probe=t_probe, iteration=IT)), eps=EPS, rule=dict(order=[LO, HI], floor_factor=FLOOR_FACTOR, min_pairs=MIN_PAIRS, pairs_judged=N_JUDGED,
               control_scale=CTL_SCALE, control_size=[CTL_LO, CTL_HI]))
    contact.vertex_normals = _vn_patched

    def probe(s, x, g, it):
        if s.t < t_probe - 1e-9 or it != IT: return
        s.o['probe'] = None; x = x.clone(); states = {}; other = {}
        for i, p in enumerate(s.passes):                              # key = pass number and name (a surface pair can have two passes)
            if p.kind == 'sliding' and p.fric and p.mu > 0:
                p.forces(x, torch.zeros_like(x), 1.0 if p.plc is None else s.lc(p.plc)); act = p.force_n > 0
                states[f'{i} {p.name}'] = dict(nodes=int(len(p.s)), in_contact=int(act.sum()), stick=int((p.stick & act).sum()), slip=int((~p.stick & act).sum()), mu=float(p.mu))
            elif p.kind == 'sliding':                                 # frictionless: nodes with a contact force, counted from the force itself
                p.forces(x, torch.zeros_like(x), 1.0 if p.plc is None else s.lc(p.plc))
                other[f'{i} {p.name}'] = dict(nodes=int(len(p.force_n)), in_contact=int((p.force_n > 0).sum()), gap_below_zero=int((p.gap < 0).sum()), points=bool(p.pt),
                                     in_this_test=not p.pt)
            else: other[f'{i} {p.name}'] = dict(kind=p.kind, points=bool(p.pt))
        rep.update(t=s.t, dynamic=bool(s.dyn), friction_states=states, other_passes=other, ndof=int(s.nd), nonsym=bool(s._nonsym())); print('state', s.t, states, other, flush=True)
        keep = list(s.passes); ns = bool(s._nonsym()); s._nonsym = lambda: ns   # the pass-only tests use the tangent form of the full model
        for sd in SEEDS:
            SEED[0] = sd; T = rep['by_seed'].setdefault(str(sd), {}); print('seed', sd, flush=True)
            tests(s, x, T, keep)
        raise Stop()

    def tests(s, x, T, keep):

        def put(name, r):
            T[name] = r; print(f"{name:46s} pairs {r['n_pairs']} order {None if not r['orders'] else [round(o, 2) for o in r['orders']]} "
                               f"size {r['first_order_rel_at_smallest_counted'] if r['first_order_rel_at_smallest_counted'] is None else '%.1e' % r['first_order_rel_at_smallest_counted']}", flush=True)

        def mask(ps, slave_only):
            m = torch.zeros(s.m['N'], dtype=torch.bool, device=x.device)
            for p in ps:
                m[p.s] = True
                if not slave_only: m[p.tri.reshape(-1)] = True
            return m
        for fz in (False, True):
            k = 'frozen' if fz else 'exact'
            put(f'A nodal, {k}', nodal(s, x, frozen=fz)); put(f'A reduced, {k}', reduced(s, x, frozen=fz))
        put('CTL nodal, tangent x 1.001, frozen', nodal(s, x, frozen=True, scale=CTL_SCALE))
        put('CTL2 nodal, tangent x 1.0001, frozen', nodal(s, x, frozen=True, scale=CTL2_SCALE))
        fr = [p for p in keep if p.kind == 'sliding' and p.fric and not p.pt]; fl = [p for p in keep if p.kind == 'sliding' and not p.fric and not p.pt]
        for nm, ps in (('FR', fr), ('FL', fl)):
            if not ps: continue
            s.passes = ps; s._pattern = None
            for so in (True, False):
                for fz in (False, True):
                    put(f"{nm} {'slave' if so else 'slave + master'} nodes move, {'frozen' if fz else 'exact'}", nodal(s, x, mask(ps, so), frozen=fz))
        s.passes = []; s._pattern = None
        put('E nodal, no contact', nodal(s, x)); put('E reduced, no contact', reduced(s, x))
        s.passes = keep; s._pattern = None

    SEEDS = [int(a) for a in opts.pop('seeds', [0])]; rep['seeds'] = SEEDS; rep['by_seed'] = {}
    O = dict(verbose=False, log_every=0, probe=probe, compile_contact=False); O.update(opts)
    rep['prov']['solver_options'] = {k: v for k, v in O.items() if k != 'probe'}
    s = newton.NewtonSolver(mdl.build(feb.read(path)), O)
    try: s.run()
    except Stop: pass
    rep['reached'] = bool(rep['by_seed'])
    print('saved', save('v05c_' + tag, rep))


WORST = ['fail', 'not computable', 'not resolved', 'pass']


def judge(rep):
    """a model state: every seed is judged (judge_seed); the worst seed decides; coverage = smallest over the seeds."""
    B = rep.get('by_seed') or {}
    if not B or any(not T for T in B.values()): return dict(verdict='not computable', why='probe state not reached')
    J = {sd: judge_seed(T) for sd, T in B.items()}
    out = dict(verdict=min((j['verdict'] for j in J.values()), key=WORST.index), by_seed=J, friction_states=rep.get('friction_states'), other_passes=rep.get('other_passes'),
               nonsym=rep.get('nonsym'), matrix=rep['prov'].get('solver_options', {}).get('matrix', 'spd'))
    for k in ('P1_no_contact', 'P2_frozen_normals'): out[k] = min((j[k] for j in J.values()), key=WORST.index)
    out['control_fired'] = all(j['control_fired'] for j in J.values()); out['control_1e4_fired'] = all(j['control_1e4_fired'] for j in J.values())
    out['slave_nodes_in_all_terms_test'] = {k: min(j['slave_nodes_in_all_terms_test'].get(k, 0) for j in J.values()) for k in ('stick', 'slip', 'frictionless')}
    out['states_covered'] = [k for k in ('stick', 'slip', 'frictionless') if out['slave_nodes_in_all_terms_test'][k] >= MIN_COVER]
    bd = [b for j in J.values() for b in j['frozen_bound'].values()]; out['frozen_bound_max'] = max(bd) if bd else None
    sz = [v['size'] for j in J.values() for v in j['P3_exact_reported'].values() if v['computable'] and v['order_last'] < FAIL_BELOW]
    out['exact_first_order_size_max'] = max(sz) if sz else None
    fs = [r for j in J.values() for n, r in j['frozen_first_order'].items()]; out['frozen_first_order_size_max'] = max(fs) if fs else None
    return out


def judge_seed(T):
    """one seed: P1 (no contact), P2 (frozen normals: nothing else is left out), control; P3 is reported, not judged.
    P2 is judged on every frozen test that is computable; 'A nodal, frozen' (all terms) must be among them."""
    def cls(r):                                                       # one test
        if not r['computable']: return 'not computable'
        if LO <= r['order_min'] and r['order_max'] <= HI: return 'pass'
        return 'fail' if r['order_last'] < FAIL_BELOW else 'not resolved'

    def grp(cs, need):                                                # a group of tests; 'need' must be computable
        if need == 'not computable': return need
        cs = [c for c in cs if c != 'not computable']
        return 'fail' if 'fail' in cs else ('not resolved' if 'not resolved' in cs else 'pass')
    e = [cls(T[n]) for n in ('E nodal, no contact', 'E reduced, no contact') if n in T]
    p1 = 'not computable' if len(e) < 2 or 'not computable' in e else grp(e, 'pass')
    fz = {n: T[n] for n in T if n.endswith('frozen') and not n.startswith('CTL')}
    a = fz.get('A nodal, frozen')
    p2 = grp([cls(r) for r in fz.values()], cls(a) if a else 'not computable')
    c = T.get('CTL nodal, tangent x 1.001, frozen')
    ctl = bool(c and c['computable'] and c['order_last'] < 1.5 and CTL_LO <= c['first_order_rel_at_smallest_counted'] <= CTL_HI)
    c2 = T.get('CTL2 nodal, tangent x 1.0001, frozen')
    ctl2 = bool(c2 and c2['computable'] and c2['order_last'] < 1.5 and CTL2_LO <= c2['first_order_rel_at_smallest_counted'] <= CTL2_HI)
    p3 = {n: dict(computable=T[n]['computable'], order_min=T[n]['order_min'], order_max=T[n]['order_max'], order_last=T[n]['order_last'], size=T[n]['first_order_rel_at_smallest_counted'])
          for n in T if n.endswith('exact')}
    v = 'not computable' if (not ctl or 'not computable' in (p1, p2)) else ('fail' if 'fail' in (p1, p2) else ('pass' if p1 == p2 == 'pass' else 'not resolved'))
    cov = (a or {}).get('in_test_min', {})
    return dict(verdict=v, P1_no_contact=p1, P2_frozen_normals=p2, control_fired=ctl, control_1e4_fired=ctl2,
                frozen_first_order={n: r['first_order_rel_at_smallest_counted'] for n, r in fz.items() if cls(r) == 'fail'}, P3_exact_reported=p3,
                frozen_orders={n: [r['order_min'], r['order_max']] if r['computable'] else None for n, r in fz.items()}, frozen_class={n: cls(r) for n, r in fz.items()},
                frozen_bound={n: r['first_order_rel_at_smallest_counted'] for n, r in fz.items() if r['computable']},
                frozen_not_computable=[n for n, r in fz.items() if not r['computable']],
                slave_nodes_in_all_terms_test=cov, states_covered=[k for k in ('stick', 'slip', 'frictionless') if cov.get(k, 0) >= MIN_COVER])


def read(prefix, tags):
    out = dict(prov=provenance(), rule=dict(order=[LO, HI], min_pairs=MIN_PAIRS, floor_factor=FLOOR_FACTOR, pairs_judged=N_JUDGED, min_cover=MIN_COVER), states={})
    for t in tags:
        p = os.path.join(OUT, f'v05c_{t}.json')
        out['states'][t] = judge(json.load(open(p))) if os.path.exists(p) else dict(verdict='not computable', why='no report')
    vs = [s['verdict'] for s in out['states'].values()]
    out['states_covered'] = sorted({k for s in out['states'].values() if s['verdict'] == 'pass' for k in s.get('states_covered', [])})
    out['states_not_covered'] = [k for k in ('stick', 'slip', 'frictionless') if k not in out['states_covered']]
    out['verdict'] = 'fail' if 'fail' in vs else ('not computable' if 'not computable' in vs else ('not resolved' if 'not resolved' in vs else ('pass' if not out['states_not_covered'] else 'not covered')))
    bd = [s['frozen_bound_max'] for s in out['states'].values() if s['verdict'] == 'pass' and s.get('frozen_bound_max') is not None]
    out['frozen_bound_max'] = max(bd) if bd else None
    sz = [s['exact_first_order_size_max'] for s in out['states'].values() if s.get('exact_first_order_size_max') is not None]
    out['approximation_size_max'] = max(sz) if sz else None
    for t, s in out['states'].items(): print(t, s['verdict'], {k: s.get(k) for k in ('P1_no_contact', 'P2_frozen_normals', 'control_fired', 'control_1e4_fired', 'states_covered', 'frozen_not_computable')})
    print('states covered', out['states_covered'], 'not covered', out['states_not_covered'], 'largest frozen bound in passing states', out['frozen_bound_max'])
    print('verdict', out['verdict'], 'largest first-order size of the exact tests with order 1:', out['approximation_size_max'])
    print('saved', save(prefix + '_readout', out))


def deck(tag, mu, press=0.02, drag=0.3):
    """the two-block deck of gate 1c (pressed by `press` mm, then dragged by `drag` mm) with friction coefficient mu; mu = 0 gives frictionless contact."""
    import gate1c_friction
    d = os.path.join(OUT, 'runs', 'v05c_' + tag); os.makedirs(d, exist_ok=True); gate1c_friction.write(os.path.join(d, 'case.feb'), mu, drag=drag, press=press)
    print('deck', os.path.join(d, 'case.feb'))


if __name__ == '__main__':
    if sys.argv[1] == 'deck': deck(sys.argv[2], *[float(a) for a in sys.argv[3:]])
    elif sys.argv[1] == 'run':
        run(sys.argv[2], sys.argv[3], float(sys.argv[4]), int(sys.argv[5]), {a.split('=', 1)[0]: json.loads(a.split('=', 1)[1]) for a in sys.argv[6:]})
    else: read(sys.argv[2], sys.argv[3:])
