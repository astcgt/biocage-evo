"""V6 development (no verdict): what happens inside an increment that does not converge, and how much a better
first iterate of an increment can save.

What: starts a production deck from a stored solver state and
  mode=log       records every Newton iteration of every attempt after t_log: residual norm and its largest component,
                 the largest node move of the last correction, the size of the increment so far, contact / stick counts
                 per friction pass and the number of nodes that changed state against the iteration before, the largest
                 move against the iterates 2 to 8 iterations back (a pattern of period k shows as a small value at lag
                 k), the nodes that changed state most often. For an attempt that converged: the distance of every
                 iterate to the accepted state (so any stop rule can be scored afterwards: when would it have stopped, and
                 how far from the accepted state).
  mode=headroom  for every converged increment in (t_log, t_to]: solves it again from the SAME start state (start of
                 the increment: anchors, velocities, rigid references) with another first iterate and records the
                 distance of every iterate to the accepted state of the baseline:
                   exact  = the accepted state itself (oracle),
                   a099 / a09 / a05 = start + 99 % / 90 % / 50 % of the accepted increment,
                   extrap = linear extrapolation of the last two accepted states (no knowledge of the answer).
Why:  item V6 (the stall in the release step) and the question whether a predicted first iterate is worth building.
How:  hooks only (the solver's option 'probe', wrappers around relax, _dofmap and _kin_commit); no solver file changes.
      ff="<file>": a stored state INSIDE the step of <state.pt> (which must be the state at the step start, because
      the solver cannot resume inside a step with a ramped force). The first increment then goes to that state's time
      and takes the stored state instead of solving. check="<file>": a later stored state of the same run; the largest
      node difference at its time is reported (test of the ff shortcut). time_points must hold both times.
usage: v06e_stall_probe.py <case.feb> <state at a step start .pt> <tag> mode=log|headroom t_log=<t> t_to=<t> [ff=..] [check=..]
       [out=<dir>] [variants=["exact",...]] [solver option key=value ...]
      headroom mode: variants=[names] solves only these first iterates (default all); a baseline attempt that did not
      converge inside the logged range is listed under 'attempts' (the solver then cuts the increment).
"""
# preflight-env: /opt/tljh/user/bin/python3
import os, sys, json, time, collections
if __name__ != "__main__": raise SystemExit(0)                        # imported (load check): no run
HERE = os.path.dirname(os.path.abspath(__file__))
G = os.environ.get('GPUFE_DIR') or os.path.dirname(HERE)
sys.path[:0] = [G, os.path.join(G, 'verify')]
import torch, numpy as np
import feb, model as mdl, newton
from prov import OUT

path, snap, tag = sys.argv[1:4]
O = dict(verbose=False, log_every=0)
for a in sys.argv[4:]:
    k, v = a.split('=', 1)
    try: O[k] = json.loads(v)
    except ValueError: O[k] = v
MODE = O.pop('mode'); T_LOG = float(O.pop('t_log')); T_TO = float(O.pop('t_to')); OUTDIR = O.pop('out', None) or OUT
FF = O.pop('ff', None); CHECK = O.pop('check', None); VARS = O.pop('variants', None)     # variants=[names]: headroom mode solves only these
if O.pop('anchor', None) == 'law':                                     # development hook: anchor rule with the normal of the force law
    sys.path.insert(0, HERE); import v06g_anchor_law_hook as anchor_law; anchor_law.install(); O['friction_anchor'] = 'return_map'
s = newton.NewtonSolver(mdl.build(feb.read(path)), O)
rep = dict(case=path, state=snap, mode=MODE, t_log=T_LOG, t_to=T_TO, ff=FF, check=CHECK, options={k: v for k, v in O.items()}, attempts=[], increments=[])
OUT = os.path.join(OUTDIR, f'stall_probe_{tag}.json')
fr = [(i, p) for i, p in enumerate(s.passes) if p.kind == 'sliding' and p.fric]
orig, orig_dofmap, orig_commit = s.relax, s._dofmap, s._kin_commit
cur = {}
Sff = torch.load(FF, map_location=s.dev) if FF else None
Sck = torch.load(CHECK, map_location=s.dev) if CHECK else None
MAXN = s.o['max_newton']


def states():
    return [((p.force_n > 0).clone(), (p.stick & (p.force_n > 0)).clone()) for _, p in fr]


def probe(sl, x, g, it):
    """called at the start of iteration `it` with the current iterate (it = 1: the first iterate)."""
    if it == 1: cur.update(prev=None, xs=collections.deque(maxlen=8), flips=[torch.zeros(len(p.force_n), dtype=torch.long, device=x.device) for _, p in fr], rows=[], all=[], x_start=cur.get('x_start_next'))
    st = states(); row = dict(it=it, res=float(g.norm()), res_max=float(g.abs().max()))
    if cur['x_start'] is not None: row['inc_max'] = float((x - cur['x_start']).norm(dim=1).max())
    if cur.get('x1') is not None: row['dist'] = float((x - cur['x1']).norm(dim=1).max())
    row['contact'] = [int(c.sum()) for c, _ in st]; row['stick'] = [int(k.sum()) for _, k in st]
    if cur['prev'] is not None:
        ch = [((c != c0) | (k != k0)) for (c, k), (c0, k0) in zip(st, cur['prev'])]
        row['changed'] = [int(q.sum()) for q in ch]
        for f, q in zip(cur['flips'], ch): f += q.long()
    row['lag'] = [float((x - y).norm(dim=1).max()) for y in reversed(cur['xs'])]      # lag 1 (= last correction), 2, ... 8
    cur['xs'].append(x.clone()); cur['prev'] = st; cur['rows'].append(row)
    if cur.get('keep'): cur['all'].append(x.detach().cpu())


def finish_rows(xf, conv):
    """distance of every stored iterate to the accepted state; one more row for the accepted state itself."""
    rows = cur.get('rows', [])
    if conv and cur.get('all'):
        xc = xf.detach().cpu()
        for r, y in zip(rows, cur['all']): r['dist'] = float((y - xc).norm(dim=1).max())
    cur['all'] = []
    return rows


def flips_top():
    top = []
    for (i, p), f in zip(fr, cur.get('flips', [])):
        k = min(8, len(f)); v, j = torch.topk(f, k)
        top.append(dict(pass_=f'{i} {p.name}', nodes_changed_ever=int((f > 0).sum()), top=[dict(node=int(p.s[q]), changes=int(c), stick=bool(p.stick[q]), force_n=float(p.force_n[q]),
                   ft_over_mu_fn=(float(p.force_t[q].norm() / (p.mu * p.force_n[q])) if float(p.force_n[q]) > 0 and p.mu > 0 else None), gap=float(p.gap[q])) for c, q in zip(v.tolist(), j.tolist()) if c > 0]))
    return top


def fast_forward():
    """the increment that ends at the stored state's time: take the stored state instead of solving."""
    if Sff is None or cur.get('ff_done') or abs(s.t - Sff[1]) > 1e-9: return None
    s._restore(Sff); cur['ff_done'] = True; cur['skip_commit'] = True
    print(f'FF to t={s.t:.6f}', flush=True)
    return dict(iters=1, augmentations=0, factorizations=0, converged=True, conv_by='stored', seconds=0.0, res=0.0, cycle_amp=None, why=None)


def kin_commit():
    if cur.pop('skip_commit', False): return                              # the stored state was taken after its commit
    orig_commit()


def check_state():
    if Sck is not None and not cur.get('ck_done') and abs(s.t - Sck[1]) < 1e-9:
        cur['ck_done'] = True
        rep['check_result'] = dict(t=float(s.t), node_diff_max=float((s.x - Sck[0]).norm(dim=1).max()),
                                   rigid_c_diff_max=max(float((s.rb[k]['c'] - v['c']).abs().max()) for k, v in Sck[2].items()))
        print('CHECK', json.dumps(rep['check_result']), flush=True)


def relax_log(label=''):
    f = fast_forward()
    if f: return f
    if s.t <= T_LOG + 1e-12:
        info = orig(label)
        if info['converged']: check_state()
        return info
    s.o['probe'] = probe; s.o['log_every'] = 1; cur['keep'] = True; cur['x1'] = None; cur['x_start_next'] = s.x.clone()
    info = orig(label); s.o['probe'] = None; s.o['log_every'] = 0; cur['keep'] = False
    rows = finish_rows(s.x, info['converged'])
    rep['attempts'].append(dict(t=float(s.t), dt=float(s.dt_inc), converged=info['converged'], conv_by=info['conv_by'], iters=info['iters'], res=info['res'], why=info['why'],
                                force_scale=float(s.internal_scale), mu=[float(p.mu) for _, p in fr], rows=rows, flips=flips_top()))
    print(f"ATTEMPT t={s.t:.6f} dt={s.dt_inc:.3e} conv={info['converged']} by={info['conv_by']} it={info['iters']} res={info['res']:.3e}", flush=True)
    json.dump(rep, open(OUT, 'w'))
    if info['converged']: check_state()
    return info


# ---------------------------------------------------------------- headroom
hist = []                                                              # accepted (t, x, rigid c, R) of the baseline path


def rb_get(): return {k: (v['c'].clone(), v['R'].clone()) for k, v in s.rb.items()}


def rb_set(d):
    for k, (c, R) in d.items(): s.rb[k]['c'], s.rb[k]['R'] = c.clone(), R.clone()


def rot_pow(dR, q):
    """the rotation dR taken q times (axis kept, angle times q)."""
    w = torch.stack([dR[2, 1] - dR[1, 2], dR[0, 2] - dR[2, 0], dR[1, 0] - dR[0, 1]]) / 2
    sn = float(w.norm()); th = float(np.arctan2(sn, float((torch.trace(dR) - 1) / 2)))
    I = torch.eye(3, dtype=dR.dtype, device=dR.device)
    if sn < 1e-15: return I
    k = w / sn; K = torch.zeros_like(dR); K[0, 1], K[0, 2], K[1, 0], K[1, 2], K[2, 0], K[2, 1] = -k[2], k[1], k[2], -k[0], -k[1], k[0]
    return I + float(np.sin(q * th)) * K + float(1 - np.cos(q * th)) * (K @ K)


def blend(x0, rb0, x1, rb1, al):
    """start + al * (accepted increment); al > 1 from two earlier states = extrapolation."""
    return x0 + al * (x1 - x0), {k: (rb0[k][0] + al * (rb1[k][0] - rb0[k][0]), rot_pow(rb1[k][1] @ rb0[k][1].T, al) @ rb0[k][1]) for k in rb0}


def dofmap(x):
    """variant runs: the solver has taken the start of the increment from the true start state (rigid references,
    velocities, friction anchors); here the first iterate is replaced by the guess."""
    gz = cur.pop('guess', None)
    if gz is not None:
        xg, rg = gz
        rb_set(rg); s._prescribe_rigid()
        x.copy_(torch.where(s.fixed, s.fixed_val, xg)); s._apply_rigid(x)
        for p in s.passes:
            if p.kind != 'tied': p.search(x)
    return orig_dofmap(x)


def first_below(rows, key, lim):
    """number of linear solves before an iterate is within lim of the accepted state (row it = it - 1 solves)."""
    for r in rows:
        if r.get(key) is not None and r[key] <= lim: return r['it'] - 1
    return None


def relax_headroom(label=''):
    f = fast_forward()
    if f: return f
    tn, dti = s.t, s.dt_inc
    inwin = tn > T_LOG + 1e-12 and tn <= T_TO + 1e-12
    S0 = s._snap(); x0 = s.x.clone(); rb0 = rb_get()
    if inwin: s.o['probe'] = probe; cur['keep'] = True; cur['x1'] = None; cur['x_start_next'] = x0
    info = orig(label); s.o['probe'] = None; cur['keep'] = False
    if not info['converged']:
        if inwin: rep['attempts'].append(dict(t=float(tn), dt=float(dti), converged=False, iters=info['iters'], res=info['res'], why=info['why']))
        cur['all'] = []; return info
    x1 = s.x.clone(); rb1 = rb_get(); S1 = s._snap(); st1 = states()
    if inwin:
        rows = finish_rows(x1, True); rows.append(dict(it=info['iters'] + 1, res=info['res'], dist=0.0))
        row = dict(t=float(tn), dt=float(dti), step_dynamic=s.dyn is not None, force_scale=float(s.internal_scale),
                   incr_max=float((x1 - x0).norm(dim=1).max()), base=dict(iters=info['iters'], res=info['res'], conv_by=info['conv_by'], rows=rows), variants={})
        V = collections.OrderedDict()
        V['exact'] = (x1, rb1)
        for nm, al in (('a099', 0.99), ('a09', 0.9), ('a05', 0.5)): V[nm] = blend(x0, rb0, x1, rb1, al)
        if len(hist) >= 2 and abs(hist[-1][0] - (tn - dti)) < 1e-9:
            (ta, xa, ra), (tb, xb, rbb) = hist[-2], hist[-1]
            V['extrap'] = blend(xa, ra, xb, rbb, 1.0 + dti / (tb - ta))
        for nm, (xg, rg) in V.items():
            if VARS is not None and nm not in VARS: continue
            s._restore(S0); s.t = tn; s.dt_inc = dti; s._need_fac = True
            cur.update(guess=(xg, rg), x1=x1, keep=False, x_start_next=x0); s.o['probe'] = probe; s.o['max_newton'] = max(info['iters'], 4)
            d = dict(guess_err_max=float((xg - x1).norm(dim=1).max()))
            try:
                iv = orig(label)
                stv = states(); vr = cur['rows']; vr.append(dict(it=iv['iters'] + 1, res=iv['res'], dist=float((s.x - x1).norm(dim=1).max())))
                d.update(iters=iv['iters'], converged=iv['converged'], res=iv['res'], conv_by=iv['conv_by'], end_diff_max=vr[-1]['dist'],
                         state_diff=[int(((c != c1) | (k != k1)).sum()) for (c, k), (c1, k1) in zip(stv, st1)],
                         rows=[dict(it=r['it'], res=r['res'], dist=r['dist']) for r in vr])
            except Exception as e: d.update(error=repr(e)[:200])
            s.o['probe'] = None; s.o['max_newton'] = MAXN; cur['x1'] = None
            row['variants'][nm] = d
        s._restore(S1); s.t = tn; s.dt_inc = dti; s._need_fac = True
        for lim in (3.1e-5, 1e-6):
            row[f'solves_to_{lim:g}'] = dict(base=first_below(rows, 'dist', lim), **{nm: first_below(d.get('rows', []), 'dist', lim) for nm, d in row['variants'].items()})
        rep['increments'].append(row)
        print('INC', json.dumps(dict(t=row['t'], dt=row['dt'], incr_max=float('%.3g' % row['incr_max']), base_iters=info['iters'], base_res=float('%.3g' % info['res']),
                                     guess_err={nm: float('%.3g' % d['guess_err_max']) for nm, d in row['variants'].items()},
                                     end_diff={nm: (float('%.3g' % d['end_diff_max']) if 'end_diff_max' in d else d.get('error')) for nm, d in row['variants'].items()},
                                     state_diff={nm: d.get('state_diff') for nm, d in row['variants'].items()},
                                     solves_3e5=row['solves_to_3.1e-05'], solves_1e6=row['solves_to_1e-06'])), flush=True)
        json.dump(rep, open(OUT, 'w'))
    hist.append((float(tn), x1, rb1))
    check_state()
    return info


s.relax = relax_log if MODE == 'log' else relax_headroom
s._dofmap = dofmap; s._kin_commit = kin_commit
t0 = time.time()
try: s.run(t_stop=T_TO, resume=torch.load(snap, map_location=s.dev)); rep['stop'] = 'finished'
except Exception as e: rep['stop'] = repr(e)[:300]
rep['wall_s'] = time.time() - t0
json.dump(rep, open(OUT, 'w'))
print('saved', OUT, rep['stop'])
