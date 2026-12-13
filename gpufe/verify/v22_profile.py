"""V22 diagnosis: where the time of one Newton iteration goes (GPU-synchronised timers), on the first part of a deck.
usage: CUDA_VISIBLE_DEVICES=n python v22_profile.py <case.feb> <t_stop> [tag]"""
import os, sys, time, json
from prov import provenance, save
import torch, cupy as cp, feb, model as mdl, newton
path, t_stop = sys.argv[1], float(sys.argv[2]); tag = sys.argv[3] if len(sys.argv) > 3 else 'p062_tied'
T, N = {}, {}
def sync(): torch.cuda.synchronize(); cp.cuda.Stream.null.synchronize()
def timed(obj, name, key):
    f = getattr(obj, name)
    def g(*a, **k):
        sync(); t0 = time.time(); r = f(*a, **k); sync(); T[key] = T.get(key, 0.0) + time.time() - t0; N[key] = N.get(key, 0) + 1; return r
    setattr(obj, name, g)
NS = newton.NewtonSolver
for n_, k_ in (('_entries', 'entries (element + contact tangents)'), ('_assemble', 'assemble total (entries + reduce)'), ('_factor', 'factor total'), ('_solve', 'solve'),
               ('_gres', 'residual'), ('_line_search_energy', 'line search total'), ('_rigid_geo', 'rigid geometric term'), ('relax', 'increment total')):
    f = getattr(NS, n_)
    def mk(f, k_):
        def g(self, *a, **k):
            sync(); t0 = time.time(); r = f(self, *a, **k); sync(); T[k_] = T.get(k_, 0.0) + time.time() - t0; N[k_] = N.get(k_, 0) + 1; return r
        return g
    setattr(NS, n_, mk(f, k_))
from nvmath.sparse.advanced import DirectSolver
for n_ in ('plan', 'factorize'):
    f = getattr(DirectSolver, n_)
    def mk(f, k_):
        def g(self, *a, **k):
            sync(); t0 = time.time(); r = f(self, *a, **k); sync(); T[k_] = T.get(k_, 0.0) + time.time() - t0; N[k_] = N.get(k_, 0) + 1; return r
        return g
    setattr(DirectSolver, n_, mk(f, 'cuDSS ' + n_))
t0 = time.time(); m = feb.read(path); M = mdl.build(m); s = NS(M, dict(verbose=False, log_every=0)); setup = time.time() - t0
rows = []
def on(sl, row): rows.append(dict(t=sl.t, iters=row['iters'], cuts=row['cuts'], fac=row['factorizations']))
t1 = time.time(); stop = 'finished'
try: s.run(t_stop=t_stop, on_increment=on)
except Exception as ex: stop = repr(ex)[:300]
rep = dict(prov=provenance([path]), setup_s=setup, wall_s=time.time() - t1, t_end=float(s.t), stop=stop, ndof=int(s.nd), nnz=int(s._Kr.nnz), n_plans=getattr(s, 'n_plans', None),
           iters=sum(r['iters'] for r in rows), timers=T, calls=N, per_call={k: T[k] / N[k] for k in T}, rows=rows)
print(json.dumps({k: v for k, v in rep.items() if k != 'rows'}, indent=1)); print('saved', save('v22_profile_' + tag, rep))
