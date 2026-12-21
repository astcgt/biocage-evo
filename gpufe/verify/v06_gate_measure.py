"""V6 development measurement (no verdict): gates 1b-1e with the Newton solver, the tolerances of the deck and the stop options
of the command line; per accepted increment the out-of-balance force |g|, the rule that accepted it and the reference force
F_ref = norm of the assembled internal nodal forces at the accepted state, and the largest node move of the last correction.\nNo change of gpufe: the numbers are read from outside.
usage: CUDA_VISIBLE_DEVICES=n python v06_gate_measure.py <tag> key=value [...]      -> v2/v06_meas2_<tag>.json"""
# preflight-env: /opt/tljh/user/bin/python3
import sys
if __name__ != '__main__': raise SystemExit(0)                        # imported (load check): no run
import os, sys, json, importlib
from prov import provenance, save, OUT
import newton, solver as slv
tag = sys.argv[1]; STOP = {a.split('=', 1)[0]: json.loads(a.split('=', 1)[1]) for a in sys.argv[2:]}; RUN = os.path.join(OUT, 'runs', 'v06_meas2_' + tag)
_init = newton.NewtonSolver.__init__; _relax = newton.NewtonSolver.relax; seen = []; incs = []


def init(self, model, opts=None):
    o = {k: v for k, v in (opts or {}).items() if k not in ('dtol', 'etol', 'rtol', 'res_abs', 'res_ref', 'tol_r', 'tol_dx', 'search_every')}
    o.update(STOP); o['probe'] = probe; _init(self, model, o); seen.append(id(self)); self._sid = len(seen)


def probe(s_, x, g, it):
    s_._v6_xprev = x.clone()


def relax(self, label=''):
    info = _relax(self, label)
    incs.append(dict(solver=self._sid, t=float(getattr(self, 't', 0.0)), iters=info['iters'], res=info['res'], conv=info['converged'], by=info['conv_by'],
                     F_ref=float(self.internal(self.x).norm()), du_last=float((self.x - self._v6_xprev).norm(dim=1).max()), dyn=bool(getattr(self, 'dyn', False))))
    return info


newton.NewtonSolver.__init__ = init; newton.NewtonSolver.relax = relax
slv.Solver = newton.NewtonSolver
GATES = (('1b', 'gate1b_equilibrium'), ('1c', 'gate1c_friction'), ('1d', 'gate1d_stick_memory'), ('1e', 'gate1e_dynamic'))
only = STOP.pop('gates', None)
rep = dict(prov=provenance(opts=STOP), stop=STOP, gates={})
for g, name in GATES:
    if only and g not in only: continue
    mod = importlib.import_module(name); mod.OUT = os.path.join(RUN, name); os.makedirs(mod.OUT, exist_ok=True); n0 = len(incs); s0 = len(seen)
    print('=====', name, 'stop', STOP, flush=True)
    try: mod.main(); r = json.load(open(os.path.join(mod.OUT, f'gate{g}_report.json'))); err = None
    except Exception as ex: r = {}; err = repr(ex)[:300]
    cases = r.get('cases', []) + ([r['control']] if isinstance(r.get('control'), dict) else []) + (r.get('controls', []) if isinstance(r.get('controls'), list) else [])
    by = {}
    for i in incs[n0:]:
        b = by.setdefault(i['solver'] - s0, dict(n=0, iters=0, by={}, F_ref=[], res=[], ratio=[], du=[]))
        b['du'].append(i['du_last'])
        b['n'] += 1; b['iters'] += i['iters']; b['by'][str(i['by'])] = b['by'].get(str(i['by']), 0) + 1; b['F_ref'].append(i['F_ref']); b['res'].append(i['res'])
        if i['F_ref'] > 0: b['ratio'].append(i['res'] / i['F_ref'])
    for b in by.values():
        D = sorted(b.pop('du')); b.update(du_last_min=D[0], du_last_med=D[len(D) // 2], du_last_max=D[-1])
        F = sorted(b.pop('F_ref')); R = sorted(b.pop('res')); Q = sorted(b.pop('ratio'))
        b.update(F_ref_min=F[0], F_ref_med=F[len(F) // 2], F_ref_max=F[-1], F_ref_last=incs[n0:][-1]['F_ref'], res_max=R[-1], res_med=R[len(R) // 2], ratio_max=Q[-1] if Q else None)
    rep['gates'][g] = dict(all_passed=bool(r.get('all_passed')), error=err, solvers=by,
                           cases=[{k: v for k, v in c.items() if not isinstance(v, (list, dict))} for c in cases if isinstance(c, dict)])
    save('v06_meas2_' + tag, rep)
rep['pass'] = all(g['all_passed'] for g in rep['gates'].values()); rep['failed_gates'] = [g for g, v in rep['gates'].items() if not v['all_passed']]
print(save('v06_meas2_' + tag, rep)); print('stop', STOP, 'PASS' if rep['pass'] else 'FAILED gates ' + ' '.join(rep['failed_gates']))
