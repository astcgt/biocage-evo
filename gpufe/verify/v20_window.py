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
plot=1 writes the plot file case.xplt of the run (gpufe/xplt_write.py: nodal displacement, element stress and Lagrange
strain at every increment) to the run directory, the input of the verdict programs (V19).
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
SNAP = OPT.pop('snap', []); RESUME = OPT.pop('resume', None); PLOT = OPT.pop('plot', 0)
t_all = time.time(); m = feb.read(path); s = newton.NewtonSolver(mdl.build(m), OPT); setup = time.time() - t_all
RUN = os.path.join(OUT, 'runs', tag); os.makedirs(RUN, exist_ok=True)
if PLOT: import xplt_write; plot = xplt_write.Plot(os.path.join(RUN, 'case.xplt'), s)
logs = [l for l in m['logs'] if l['file'] and ((l['kind'] == 'node_data' and l['data'] == 'ux;uy;uz') or l['kind'] == 'rigid_body_data')]
fh = {l['file']: open(os.path.join(RUN, l['file']), 'w') for l in logs}
ids = {l['file']: torch.tensor(l['ids'], device=s.dev) - 1 for l in logs if l['kind'] == 'node_data'}
cage_f = next((f for f in ids if 'cage' in f), None); c4_f = next((f for f in ids if 'C4' in f), None)
rep = dict(prov=provenance([path], OPT), case=os.path.relpath(os.path.abspath(path), os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(OUT))))), setup_s=setup, rows=[], stop=None, run_dir=os.path.relpath(RUN, os.path.dirname(OUT)), resumed_from=RESUME)
rep['plot'] = bool(PLOT); t_run = time.time(); n_inc = [0]


def body(sl, k):
    rb = sl.rb[k]; return (rb['c'] - rb['com0']).tolist() + newton.S.R_to_rotvec(rb['R']).tolist() + rb['F'].tolist() + rb['M'].tolist()


class Stop(Exception): pass


def on(sl, row):
    n_inc[0] += 1; u = sl.x - sl.X0; r = dict(t=sl.t, step=row['step'], iters=row['iters'], cuts=row['cuts'], fac=row['factorizations'], res=row['res'], conv_by=row.get('conv_by'), wall=time.time() - t_run)
    for l in logs:
        f = fh[l['file']]; f.write(f"*Step  = {n_inc[0]}\n*Time  = {sl.t:.9g}\n*Data  = {l['data']}\n")
        if l['kind'] == 'node_data':
            ui = u[ids[l['file']]].cpu().numpy()
            f.write(''.join(f"{i},{a[0]:.12g},{a[1]:.12g},{a[2]:.12g}\n" for i, a in zip(l['ids'], ui)))
        else:
            for k in l['ids']:
                b = body(sl, k); rb = sl.rb[k]; pos = rb['c'].tolist()                       # FEBio logs the position of the reference point
                f.write(f"{k}," + ','.join(f'{v:.12g}' for v in pos + b[3:]) + '\n'); r['c3'] = b
        f.flush()
    if cage_f and c4_f:
        r['cage_mean'] = u[ids[cage_f]].mean(0).tolist(); r['c4_mean'] = u[ids[c4_f]].mean(0).tolist()
    fr = {}
    for p in sl.passes:
        if p.kind == 'sliding' and p.fric:
            act = p.force_n > 0; d = fr.setdefault(p.name, dict(in_contact=0, stick=0, normal_N=0.0, tangential_N=0.0))
            d['in_contact'] += int(act.sum()); d['stick'] += int((p.stick & act).sum()); d['normal_N'] += float(p.force_n.sum())
            d['tangential_N'] += float((p.force_t - p.force_n[:, None] * 0).norm(dim=-1).sum()) if p.force_t is not None else 0.0
    r['friction'] = fr; rep['rows'].append(r); rep['t_end'] = sl.t; rep['wall_s'] = time.time() - t_run
    save('v20_window_' + tag, rep); print(f"t {sl.t:.4f} iters {row['iters']} cuts {row['cuts']} wall {rep['wall_s']:.0f}s", flush=True)
    if PLOT: plot.add(sl)
    for ts in SNAP:
        if abs(sl.t - ts) < 1e-9: torch.save(sl._snap(), os.path.join(RUN, f'snap_t{ts:g}.pt'))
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
except Stop: rep['stop'] = f'budget {budget} s'
except Exception as ex: rep['stop'] = repr(ex)[:400]
for f in fh.values(): f.close()
if rep['stop'] == 'finished': torch.save(s._snap(), os.path.join(RUN, 'final.pt'))            # state for later read-outs (V3 strain samples)
rep['wall_s'] = time.time() - t_run; rep['total_wall_s'] = time.time() - t_all; rep['t_end'] = float(s.t)
rep['counts'] = dict(increments=len(rep['rows']), iterations=sum(r['iters'] for r in rep['rows']), factorizations=sum(r['fac'] for r in rep['rows']), cuts=sum(r['cuts'] for r in rep['rows']),
                     plans=getattr(s, 'n_plans', 0), patterns=getattr(s, 'n_patterns', 0), fallbacks=getattr(s, 'n_fallback', 0), rejected_steps=getattr(s, 'n_rejected', 0), alloc_retries=getattr(s, 'n_alloc_retries', 0), ndof=int(s.nd))
rep['solver_timers'] = dict(s.tm); rep['compare'] = compare()
print('saved', save('v20_window_' + tag, rep), rep['stop'], 't_end', rep['t_end'], 'total wall', round(rep['total_wall_s'], 1), 'counts', rep['counts'])
if rep['compare']:
    print('C3', {k: (None if v['rel'] is None else round(v['rel'], 4)) for k, v in rep['compare']['c3'].items()})
    print('cage vs C4', rep['compare'].get('cage_vs_c4_mm'))
