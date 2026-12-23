"""Run a production deck on gpufe and compare its window with the recorded FEBio run of the same input (read-outs for
V20 / V21 and the output side of V19).
Writes FEBio-format log files (the node_data / rigid_body_data requests of the deck: displacement of the logged node
sets, position and rotation vector of the logged rigid body with the reaction force and moment) to
results/gpufe_verify/v2/runs/<tag>/ and a report results/gpufe_verify/v2/v20_window_<tag>.json at every increment, so a
stopped run still reports. Comparison, at FEBio's own output times inside the last step (gpufe histories interpolated
linearly in time), and at the last time:
  C3 rigid body: x, y, z (mm) and thx, thy, thz (rad, rotation vector); reaction force and moment;
  cage: mean displacement of the logged cage nodes minus the mean displacement of the logged C4 endplate nodes (mm):
  the rigid-body translation of the cage against the lower vertebra (the quantity behind the slip-out read-out of
  methods/e04_dislocation.py), per component and as a vector.
Runner options (not solver options): snap=[t1,t2,...] saves the solver state at these times to the run directory;
resume="file" starts from such a state (the earlier increments are skipped; the wall time is then not a full-run time);
balance=1 adds to every row the force and moment sums of the converged state (V6, 'independent whole-model balance'): the
residual forces of the solver (with the inertia terms in a dynamic step) summed over the free nodes (F_free, M_free about the
origin: what is left out of balance; a signed sum, so a residual that cancels locally does not show: res_nodes is its norm) and
over all nodes (F_all, M_all: in a static step zero when the assembled forces conserve momentum and no nodal load is applied; in
a dynamic step the summed inertia force of the deformable nodes, not a measure of convergence), with the largest rigid-body
reaction force and moment as the scales (F_scale, M_scale); rigid_F, rigid_M: the largest residual of a free rigid-body
degree of freedom (reaction + applied load + inertia). The sums are taken right after the Newton loop of the increment;
stop_at=t ends the run after the increment that reaches time t (report key stop = 'stop_at t'; the states asked for with snap at that time are saved first);
plot=1 writes the plot file case.xplt of the run (gpufe/xplt_write.py: nodal displacement, element stress and Lagrange
strain at every increment) to the run directory, the input of the verdict programs (V19).
plot=2 makes the same plot states but writes them to the null device, and checks at every increment that the call leaves
the solver unchanged: the fingerprint of the whole solver state (verify/statefp.py) before the call against the one
after it. At the first increment one plot state is made and dropped before the first check: this first call adds the stress kernels to the kernel
table of the solver ('s._cfun', keys (kernel name, with stress)); the report lists the leaves that this changes
('first_call_diff'). Controls at the first increment and at the end of the run: the change that the plot call makes for a moment
(one-point weights of a multi-point element group) left in place, one value moved by the smallest float step in the
positions / a contact pass / a rigid body / an element group, and one random number drawn; each must change the
fingerprint, and the fingerprint must be the old one again after the change is undone (report key 'plot_state').
Registered use: results/gpufe_verify/v2/GPUFE_V21A_PREREGISTRATION.md (hold-out windows, tags v21a_*).
usage: CUDA_VISIBLE_DEVICES=n python v20_window.py <case.feb> <budget_s> <tag> [key=value solver options ...]"""
# preflight-env: /opt/tljh/user/bin/python3
import os, sys, time, json, numpy as np
from prov import AL, provenance, save, OUT
import torch, feb, model as mdl, newton
if __name__ != '__main__': raise SystemExit(0)                        # imported (load check): no run
path, budget, tag = sys.argv[1], float(sys.argv[2]), sys.argv[3]
OPT = dict(verbose=False, log_every=0)
for a in sys.argv[4:]:
    k, v = a.split('=', 1); OPT[k] = json.loads(v)
SNAP = OPT.pop('snap', []); RESUME = OPT.pop('resume', None); PLOT = OPT.pop('plot', 0); BAL = OPT.pop('balance', 0); STOP_AT = OPT.pop('stop_at', None)
RETIE = OPT.pop('retie_at', [])                                       # probe: form every tie again at these times (what a FEBio restart does to a tied-elastic contact with init_time)
if RETIE == 'restart':                                                # the time of the FEBio restart, from the files of the split run: restart.feb beside the deck
    import xml.etree.ElementTree as _ET                               # names the window step, and that step is the last one of the deck; the restart time is
    _rs = _ET.parse(os.path.join(os.path.dirname(path), 'restart.feb')).getroot().find('Step').get('name')   # the sum of the lengths of the steps before it
    _st = feb.read(path)['steps']
    if _st[-1]['name'] != _rs: raise SystemExit(f'restart.feb names step {_rs!r}, the last step of the deck is {_st[-1]["name"]!r}')
    RETIE = [float(sum(q['control']['time_steps'] * q['control']['step_size'] for q in _st[:-1]))]
t_all = time.time(); m = feb.read(path); s = newton.NewtonSolver(mdl.build(m), OPT); setup = time.time() - t_all
RUN = os.path.join(OUT, 'runs', tag); os.makedirs(RUN, exist_ok=True)
if PLOT: import xplt_write; plot = xplt_write.Plot(os.devnull if PLOT == 2 else os.path.join(RUN, 'case.xplt'), s)
if PLOT == 2: import statefp
logs = [l for l in m['logs'] if l['file'] and ((l['kind'] == 'node_data' and l['data'] == 'ux;uy;uz') or l['kind'] == 'rigid_body_data'
                                               or (l['kind'] == 'rigid_connector_data' and l['data'] == 'RCFx;RCFy;RCFz;RCMx;RCMy;RCMz'))]
fh = {l['file']: open(os.path.join(RUN, l['file']), 'w') for l in logs}
ids = {l['file']: torch.tensor(l['ids'], device=s.dev) - 1 for l in logs if l['kind'] == 'node_data'}
cage_f = next((f for f in ids if 'cage' in f), None); c4_f = next((f for f in ids if 'C4' in f), None)
rep = dict(prov=provenance([path], OPT), case=os.path.relpath(os.path.abspath(path), os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(OUT))))), setup_s=setup, rows=[], stop=None, run_dir=os.path.relpath(RUN, os.path.dirname(OUT)),
           resumed_from=os.path.relpath(os.path.abspath(RESUME), os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(OUT))))) if RESUME else None)
rep['retie_at'] = RETIE
rep['plot'] = bool(PLOT); rep['balance'] = bool(BAL); t_run = time.time(); n_inc = [0]


def body(sl, k):
    rb = sl.rb[k]; return (rb['c'] - rb['com0']).tolist() + newton.S.R_to_rotvec(rb['R']).tolist() + rb['F'].tolist() + rb['M'].tolist()


class Stop(Exception): pass


def state_controls(sl, base):
    """each change must be seen by the fingerprint, and the fingerprint must be the old one after the change is undone"""
    out = {}; fp = lambda: statefp.fingerprint(sl)

    def one(name, change, undo, where=None):
        change(); d = statefp.diff(base, fp()); undo(); back = not statefp.diff(base, fp())
        out[name] = dict(caught=bool(d) and (where is None or any(where in k for k in d)), restored=back, leaves=d[:4])

    def bit(t):                                                          # one value of a tensor moved by the smallest step
        v = t.reshape(-1); k = v.numel() // 2; old = v[k].clone()
        new = ~old if v.dtype == torch.bool else torch.nextafter(old, old + 1) if v.is_floating_point() else old + 1
        return (lambda: v.__setitem__(k, new)), (lambda: v.__setitem__(k, old))

    for gi, g in enumerate(sl.groups):                                   # what xplt_write.fields() sets for a moment
        if g.G.shape[1] > 1 and ('no_restore_' + g.kind) not in out:
            G, w, V0 = g.G, g.w, getattr(g, 'V0', None)
            if g.kind == 'gentps':
                def ch(g=g, w=w, V0=V0): g.w = w.mean(1, keepdim=True).expand_as(w).contiguous(); g.V0 = V0 * 1.0000001
            else:
                def ch(g=g, G=G, w=w): g.G = G[:, :1]; g.w = w[:, :1]
            def un(g=g, G=G, w=w, V0=V0):
                g.G, g.w = G, w
                if V0 is not None: g.V0 = V0
            one('no_restore_' + g.kind, ch, un, f's.groups[{gi}].')
    one('bit_positions', *bit(sl.x), 's.x')
    g0 = sl.groups[0]; one('bit_group_G', *bit(g0.G), 's.groups[0].G')
    for k, rb in sl.rb.items(): one('bit_rigid_body', *bit(rb['c']), 's.rb['); break
    for i, p in enumerate(sl.passes):
        for n in ('force_n', 'gap', 'stick', 'anchor_L', 'tie_off'):
            if torch.is_tensor(getattr(p, n, None)) and getattr(p, n).numel() and ('bit_pass_' + n) not in out: one('bit_pass_' + n, *bit(getattr(p, n)), f's.passes[{i}].{n}')
    st = torch.get_rng_state(); one('random_number', lambda: torch.rand(1), lambda: torch.set_rng_state(st), 'rng.torch')
    return out


def state_check(sl, controls=False):
    ps = rep.setdefault('plot_state', dict(calls=0, same=0, first_diff=None, leaves=None, skipped=None, missing=None, seconds=0.0, controls=[])); t0 = time.time()
    if 'first_call_diff' not in ps:                                      # the first plot state of the process: kernel table
        a0 = statefp.fingerprint(sl); xplt_write.fields(sl); ps['first_call_diff'] = statefp.diff(a0, statefp.fingerprint(sl))
        ps['kernel_table'] = sorted(map(repr, sl._cfun))
    a = statefp.fingerprint(sl)
    if controls is not True: plot.add(sl); b = statefp.fingerprint(sl); d = statefp.diff(a, b); ps['calls'] += 1; ps['same'] += not d
    else: d = []
    if d and ps['first_diff'] is None: ps['first_diff'] = dict(t=sl.t, leaves=d[:20])
    ps['leaves'] = len(a['leaves']); ps['skipped'] = a['skipped']
    need = ['s.x', 's.t', 's.vp', 's.ap'] + [f's.rb[{k!r}][{n!r}]' for k, v in sl.rb.items() for n in ('c', 'R', 'F', 'M', 'vp', 'ap', 'wp', 'alp', 'hp', 'dhp') if n in v]
    need += [f's.passes[{i}].{n}' for i, p in enumerate(sl.passes) for n in ('anchor_tri', 'anchor_L', 'anchor_ok', 'stick', 'cand', 'tie_off', 'tied_done', 'force_n', 'force_t', 'gap', 'lam')]
    need += [f's.groups[{i}].{n}' for i, g in enumerate(sl.groups) for n in ('G', 'w', 'conn') + (('V0',) if hasattr(g, 'V0') else ())]
    ps['missing'] = [n for n in need if n not in a['leaves']]; ps['required'] = len(need)
    if controls or not ps['controls']: ps['controls'].append(dict(t=sl.t, checks=state_controls(sl, a)))
    ps['seconds'] += time.time() - t0


def _balance(sl):
    """force and moment sums of the state that an increment accepted, taken right after the Newton loop: before the solver makes
    the new velocities and accelerations the 'previous' ones (after that the inertia terms of the residual belong to the next step)"""
    with torch.no_grad():
        rr = sl.residual(sl.x); ff = rr * sl.freeN; nrm = lambda v: float(v.norm()); mom = lambda f, xx: torch.cross(xx, f, dim=-1).sum(0)
        Fs = [nrm(rr[b['nodes']].sum(0)) for b in sl.rb.values()]; Ms = [nrm(mom(rr[b['nodes']], sl.x[b['nodes']])) for b in sl.rb.values()]
        rF = []; rM = []                                               # residual of the free rigid dofs: reaction + applied load (+ inertia), the solver's own formula at this state
        for k, b in sl.rb.items():
            cols = sl.rcols.get(k, {})
            if not cols or k in sl.joint: continue
            fn = rr[b['nodes']]; Fa, Ma = sl._rigid_targets(k); Rf = fn.sum(0) + Fa; Rm = torch.cross(sl.x[b['nodes']] - b['c'], fn, dim=-1).sum(0) + Ma
            if getattr(sl, 'dyn', None): Fi, Mi = sl._rigid_inertia(b); Rf = Rf + Fi; Rm = Rm + Mi
            rF += [abs(float(Rf[i])) for i in cols if i < 3]; rM += [abs(float(Rm[i - 3])) for i in cols if i >= 3]
        return dict(F_free=nrm(ff.sum(0)), M_free=nrm(mom(ff, sl.x)), F_all=nrm(rr.sum(0)), M_all=nrm(mom(rr, sl.x)), F_scale=max(Fs, default=0.0), M_scale=max(Ms, default=0.0), res_nodes=nrm(ff),
                    rigid_F=max(rF, default=0.0), rigid_M=max(rM, default=0.0))


if BAL:
    _relax0 = newton.NewtonSolver.relax
    def _relax_bal(self, label=''):
        info = _relax0(self, label)
        if info['converged']: self._v6_balance = _balance(self)
        return info
    newton.NewtonSolver.relax = _relax_bal


def on(sl, row):
    n_inc[0] += 1; u = sl.x - sl.X0; r = dict(t=sl.t, step=row['step'], iters=row['iters'], cuts=row['cuts'], fac=row['factorizations'], res=row['res'], conv_by=row.get('conv_by'), cycle_amp=row.get('cycle_amp'), wall=time.time() - t_run)
    for l in logs:
        f = fh[l['file']]; f.write(f"*Step  = {n_inc[0]}\n*Time  = {sl.t:.9g}\n*Data  = {l['data']}\n")
        if l['kind'] == 'node_data':
            ui = u[ids[l['file']]].cpu().numpy()
            f.write(''.join(f"{i},{a[0]:.12g},{a[1]:.12g},{a[2]:.12g}\n" for i, a in zip(l['ids'], ui)))
        elif l['kind'] == 'rigid_connector_data':                                               # the joint is connector 1 (feb.read allows one joint); FEBio writes zeros for the other numbers
            mj = next((sl.rb[k]['Mj'].tolist() for k in sl.joint), [0.0, 0.0, 0.0]); r['drive'] = mj
            for k in l['ids']: f.write(f"{k}," + ','.join(f'{v:.12g}' for v in [0.0, 0.0, 0.0] + (mj if k == 1 else [0.0, 0.0, 0.0])) + '\n')
        else:
            for k in l['ids']:
                b = body(sl, k); rb = sl.rb[k]; pos = rb['c'].tolist()                       # FEBio logs the position of the reference point
                f.write(f"{k}," + ','.join(f'{v:.12g}' for v in pos + b[3:]) + '\n'); r['c3'] = b
        f.flush()
    if cage_f and c4_f:
        r['cage_mean'] = u[ids[cage_f]].mean(0).tolist(); r['c4_mean'] = u[ids[c4_f]].mean(0).tolist()
    if BAL: r['balance'] = getattr(sl, '_v6_balance', None)
    fr = {}
    for p in sl.passes:
        if p.kind == 'sliding' and p.fric:
            act = p.force_n > 0; d = fr.setdefault(p.name, dict(in_contact=0, stick=0, normal_N=0.0, tangential_N=0.0))
            d['in_contact'] += int(act.sum()); d['stick'] += int((p.stick & act).sum()); d['normal_N'] += float(p.force_n.sum())
            d['tangential_N'] += float((p.force_t - p.force_n[:, None] * 0).norm(dim=-1).sum()) if p.force_t is not None else 0.0
    r['friction'] = fr; rep['rows'].append(r); rep['t_end'] = sl.t; rep['wall_s'] = time.time() - t_run
    if getattr(sl, 'cycle_log', None) is not None: rep['cycle_log'] = sl.cycle_log     # option cycle_accept: every detected two-state pattern
    save('v20_window_' + tag, rep); print(f"t {sl.t:.4f} iters {row['iters']} cuts {row['cuts']} wall {rep['wall_s']:.0f}s", flush=True)
    if PLOT == 2: state_check(sl)
    elif PLOT: plot.add(sl)
    for ts in SNAP:
        if abs(sl.t - ts) < 1e-9: torch.save(sl._snap(), os.path.join(RUN, f'snap_t{ts:g}.pt'))
    for ts in RETIE:
        if abs(sl.t - ts) < 1e-9:
            for p in sl.passes:
                if p.kind == 'tied' and p.tied_done:
                    off = p.tie_off.clone(); p.tie(sl.x); rep.setdefault('retie', []).append(dict(t=sl.t, name=p.name, mean_abs_change_mm=(p.tie_off - off).abs().mean(0).tolist(), mean_change_mm=(p.tie_off - off).mean(0).tolist()))
    if STOP_AT is not None and sl.t >= STOP_AT - 1e-9: raise Stop()
    if time.time() - t_run > budget: raise Stop()


def read_log(p):
    out, t = {}, None
    for line in open(p):
        if line.startswith('*Time'): t = float(line.split('=')[1]); out[t] = []
        elif line[:1].isdigit() and t is not None: out[t].append([float(v) for v in line.split(',')[1:]])
    return {k: np.array(v) for k, v in out.items()}


def compare():
    d = os.path.dirname(path); rows = rep['rows']
    if not rows or 'c3' not in rows[-1]: return None
    rb_file = next(l['file'] for l in logs if l['kind'] == 'rigid_body_data')
    if not os.path.exists(os.path.join(d, rb_file)): return None
    F = read_log(os.path.join(d, rb_file)); tf = np.array(sorted(F)); tg = np.array([r['t'] for r in rows])
    tf = tf[(tf >= tg[0] - 1e-9) & (tf <= tg[-1] + 1e-9)]
    if not len(tf): return None
    Ff = np.array([F[t][0] for t in tf]); G = np.array([r['c3'] for r in rows]); out = dict(n_times=int(len(tf)), t_first=float(tf[0]), t_last=float(tf[-1]), c3={})
    names = ('x', 'y', 'z', 'thx', 'thy', 'thz', 'Fx', 'Fy', 'Fz', 'Mx', 'My', 'Mz')
    for j, nm in enumerate(names[:Ff.shape[1]]):
        gi = np.interp(tf, tg, G[:, j]); sc = float(np.abs(Ff[:, j]).max()); dd = np.abs(gi - Ff[:, j])
        out['c3'][nm] = dict(febio_max_abs=sc, max_diff=float(dd.max()), rel=float(dd.max() / sc) if sc > 0 else None, febio_last=float(Ff[-1, j]), gpufe_last=float(gi[-1]))
    if cage_f and c4_f and os.path.exists(os.path.join(d, cage_f)) and os.path.exists(os.path.join(d, c4_f)):
        C = read_log(os.path.join(d, cage_f)); E4 = read_log(os.path.join(d, c4_f))
        rf = np.array([C[t].mean(0) - E4[t].mean(0) for t in tf]); rg = np.array([np.array(r['cage_mean']) - np.array(r['c4_mean']) for r in rows])
        gi = np.stack([np.interp(tf, tg, rg[:, j]) for j in range(3)], 1); dd = np.linalg.norm(gi - rf, axis=1)
        out['cage_vs_c4_mm'] = dict(febio_last=rf[-1].tolist(), gpufe_last=gi[-1].tolist(), diff_last_mm=float(dd[-1]), max_diff_mm=float(dd.max()),
                                    febio_norm_last=float(np.linalg.norm(rf[-1])), gpufe_norm_last=float(np.linalg.norm(gi[-1])),
                                    febio_change_in_window=(rf[-1] - rf[0]).tolist(), gpufe_change_in_window=(gi[-1] - gi[0]).tolist())
    return out


try: s.run(on_increment=on, resume=torch.load(RESUME, map_location=s.dev) if RESUME else None); rep['stop'] = 'finished'
except Stop: rep['stop'] = f'stop_at {STOP_AT}' if (STOP_AT is not None and s.t >= STOP_AT - 1e-9) else f'budget {budget} s'
except Exception as ex: rep['stop'] = repr(ex)[:400]
for f in fh.values(): f.close()
if PLOT == 2 and rep['stop'] == 'finished': state_check(s, controls=True)                      # controls again on the final state
if rep['stop'] == 'finished': torch.save(s._snap(), os.path.join(RUN, 'final.pt'))            # state for later read-outs (V3 strain samples)
rep['wall_s'] = time.time() - t_run; rep['total_wall_s'] = time.time() - t_all; rep['t_end'] = float(s.t)
rep['counts'] = dict(increments=len(rep['rows']), iterations=sum(r['iters'] for r in rep['rows']), factorizations=sum(r['fac'] for r in rep['rows']), cuts=sum(r['cuts'] for r in rep['rows']),
                     plans=getattr(s, 'n_plans', 0), patterns=getattr(s, 'n_patterns', 0), fallbacks=getattr(s, 'n_fallback', 0), guard_blocks=getattr(s, 'n_guard', 0), rejected_steps=getattr(s, 'n_rejected', 0), alloc_retries=getattr(s, 'n_alloc_retries', 0), ndof=int(s.nd))
rep['solver_timers'] = dict(s.tm); rep['compare'] = compare()
print('saved', save('v20_window_' + tag, rep), rep['stop'], 't_end', rep['t_end'], 'total wall', round(rep['total_wall_s'], 1), 'counts', rep['counts'])
if rep['compare']:
    print('C3', {k: (None if v['rel'] is None else round(v['rel'], 4)) for k, v in rep['compare']['c3'].items()})
    print('cage vs C4', rep['compare'].get('cage_vs_c4_mm'))
