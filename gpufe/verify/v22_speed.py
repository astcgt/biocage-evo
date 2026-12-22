"""V22 (stop rule): wall time of gpufe on a tied deck against the recorded FEBio + cuDSS run of the SAME input, with a per-phase
profile, and the agreement of the C3 rigid-body history with FEBio's C3pot.txt (position of the reference point and the
rotation vector = axis x angle, FEBio's thx / thy / thz, at FEBio's output times; difference / largest absolute value of that component over the run).
No FEBio run. Writes results/gpufe_verify/v2/v22_speed_<tag>.json at every increment, so a stopped run still reports.
usage: CUDA_VISIBLE_DEVICES=n python v22_speed.py <case.feb> <budget_s> [tag] [increments_per_step] [key=value solver options ...]"""
# preflight-env: /opt/tljh/user/bin/python3
import os, sys, time, json, numpy as np
from prov import AL, ROOT, provenance, save
import torch, feb, model as mdl, newton
if __name__ != '__main__': raise SystemExit(0)                        # imported (load check): no run
KV = [a for a in sys.argv[1:] if '=' in a]; ARG = [a for a in sys.argv[1:] if '=' not in a]
path, budget = ARG[0], float(ARG[1]); tag = ARG[2] if len(ARG) > 2 else 'p062_tied'; inc = int(ARG[3]) if len(ARG) > 3 else None
OPT = dict(verbose=False, log_every=0); OPT.update(dict(increments_per_step=inc) if inc else {}); OPT.update({a.split('=', 1)[0]: json.loads(a.split('=', 1)[1]) for a in KV})
T = dict(factor=0.0, solve=0.0, gres=0.0, line_search=0.0, assemble=0.0); N = dict(factor=0, solve=0, gres=0, line_search=0, assemble=0)
def wrap(name, key):
    f = getattr(newton.NewtonSolver, name)
    def g(self, *a, **k):
        t0 = time.time(); r = f(self, *a, **k); T[key] += time.time() - t0; N[key] += 1; return r
    setattr(newton.NewtonSolver, name, g)
for n_, k_ in (('_factor', 'factor'), ('_solve', 'solve'), ('_gres', 'gres'), ('_line_search_energy', 'line_search')): wrap(n_, k_)
t_all = time.time()
t0 = time.time(); m = feb.read(path); M = mdl.build(m); s = newton.NewtonSolver(M, OPT); setup = time.time() - t0
def body(sl):
    k = [k for k, rb in sl.rb.items() if rb['name'] != 'Fixed'][0]; rb = sl.rb[k]
    return (rb['c'] - rb['com0']).tolist() + newton.S.R_to_rotvec(rb['R']).tolist()      # FELogRigidBodyAngPos*: rotation vector (not Euler angles)
def agreement(rows):
    ref = os.path.join(os.path.dirname(path), 'C3pot.txt')
    if not os.path.exists(ref) or len(rows) < 2: return None
    R, t = [], None
    for line in open(ref):
        if line.startswith('*Time'): t = float(line.split('=')[1])
        elif line[:1].isdigit() and t is not None: R.append([t] + [float(v) for v in line.split(',')[1:7]])
    R = np.array(R); tg = np.array([r['t'] for r in rows]); G = np.array([r['c3'] for r in rows])
    R = R[(R[:, 0] > 0) & (R[:, 0] <= tg[-1] + 1e-9)]
    if not len(R): return None
    out = {}
    for j, nm in enumerate(('x', 'y', 'z', 'thx', 'thy', 'thz')):
        gi = np.interp(R[:, 0], tg, G[:, j]); sc = float(np.abs(R[:, 1 + j]).max()); dmax = float(np.abs(gi - R[:, 1 + j]).max())
        out[nm] = dict(febio_max_abs=sc, max_diff=dmax, rel=dmax / sc if sc > 0 else None, t_worst=float(R[int(np.abs(gi - R[:, 1 + j]).argmax()), 0]))
    out['max_rel'] = max(v['rel'] for v in out.values() if isinstance(v, dict) and v['rel'] is not None)
    out['n_times'] = int(len(R)); return out
rep = dict(prov=provenance([path], OPT), case=os.path.relpath(os.path.abspath(path), os.path.dirname(ROOT)), setup_s=setup, rows=[], stop=None); t_run = time.time()
class Stop(Exception): pass
def on(sl, row):
    rep['rows'].append(dict(t=sl.t, step=row['step'], iters=row['iters'], cuts=row['cuts'], fac=row['factorizations'], wall=time.time() - t_run, res=row['res'], c3=body(sl)))
    rep['timers'] = dict(T); rep['calls'] = dict(N); rep['t_end'] = sl.t; rep['wall_s'] = time.time() - t_run; rep['newton_iters'] = sum(r['iters'] for r in rep['rows'])
    save('v22_speed_' + tag, rep); print(f"t {sl.t:.4f} iters {row['iters']} cuts {row['cuts']} wall {rep['wall_s']:.0f}s", flush=True)
    if time.time() - t_run > budget: raise Stop()
try: s.run(on_increment=on); rep['stop'] = 'finished'
except Stop: rep['stop'] = f'budget {budget} s'
except Exception as ex: rep['stop'] = repr(ex)[:400]
rep['wall_s'] = time.time() - t_run; rep['timers'] = dict(T); rep['calls'] = dict(N); rep['t_end'] = float(s.t)
rep['total_wall_s'] = time.time() - t_all; rep['solver_timers'] = dict(s.tm); rep['solver_calls'] = dict(s.tn)
rep['counts'] = dict(increments=len(rep['rows']), iterations=sum(r['iters'] for r in rep['rows']), factorizations=sum(r['fac'] for r in rep['rows']), cuts=sum(r['cuts'] for r in rep['rows']),
                     plans=getattr(s, 'n_plans', 0), patterns=getattr(s, 'n_patterns', 0), fallbacks=getattr(s, 'n_fallback', 0), rejected_steps=getattr(s, 'n_rejected', 0), ndof=int(s.nd))
rep['agreement_c3'] = agreement(rep['rows'])
fb = os.path.join(os.path.dirname(path), 'resources.json')
if os.path.exists(fb):
    rep['febio'] = json.load(open(fb)); rep['speed_ratio_total'] = rep['febio']['wall_s'] / rep['total_wall_s'] if rep['stop'] == 'finished' else None
print('saved', save('v22_speed_' + tag, rep), rep['stop'], 't_end', rep['t_end'], 'total wall', round(rep['total_wall_s'], 1), 'setup', round(setup, 1), 'counts', rep['counts'],
      'ratio', rep.get('speed_ratio_total'), 'agreement', {k: (round(v['rel'], 4) if isinstance(v, dict) else v) for k, v in (rep['agreement_c3'] or {}).items()})
