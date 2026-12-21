"""V6 development measurement (no verdict): reference force F_ref = norm of the internal nodal forces, and the accepted
out-of-balance force, per increment of a production deck run with the shipped options, up to a given time. No gpufe change.
usage: CUDA_VISIBLE_DEVICES=n python v06_fref_prod.py <tag> <case.feb> <t_stop> [key=value ...]   -> v2/v06_fref_<tag>.json (+ _failed for increments that did not converge)"""
# preflight-env: /opt/tljh/user/bin/python3
import sys
if __name__ != '__main__': raise SystemExit(0)                        # imported (load check): no run
import sys, json, time, torch
from prov import provenance, save
import feb, model as mdl, newton
tag, path, t_stop = sys.argv[1], sys.argv[2], float(sys.argv[3]); O = {a.split('=', 1)[0]: json.loads(a.split('=', 1)[1]) for a in sys.argv[4:]}
_relax = newton.NewtonSolver.relax; rows = []; t0 = time.time(); trace = []
def probe(s_, x, g, it):                                             # iterate before the step of this iteration
    if it > 1 and getattr(s_, '_v6_xprev', None) is not None: s_._dus.append(float((x - s_._v6_xprev).norm(dim=1).max()))
    else: s_._dus = []
    s_._v6_xprev = x.clone(); s_._gs = getattr(s_, '_gs', []) if it > 1 else []; s_._gs.append(float(g.norm()))
class Stop(Exception): pass
def relax(self, label=''):
    info = _relax(self, label)
    if info['converged']:
        fi = self.internal(self.x); free = ~(self.fixed | self.is_rigid[:, None])
        du_last = float((self.x - self._v6_xprev).norm(dim=1).max()); dus = self._dus + [du_last]
        rows.append(dict(t=float(self.t), iters=info['iters'], res=info['res'], by=info['conv_by'], F_ref=float(fi.norm()), F_free=float((fi * free).norm()), du_last=du_last, du_max=max(dus),
                         du_tail=dus[-4:], g_tail=self._gs[-4:],
                         F_max_node=float(fi.norm(dim=1).max()), dyn=bool(self.dyn), wall=time.time() - t0))
        if len(rows) % 20 == 0: print(rows[-1], flush=True)
        if len(rows) % 20 == 0 or self.t >= t_stop - 1e-9: save('v06_fref_' + tag, dict(prov=PROV, rows=rows, failed=trace))
        if self.t >= t_stop - 1e-9: raise Stop()
    elif getattr(self, '_gs', None):
        trace.append(dict(t=float(self.t), why=info.get('why'), res=info['res'], g=self._gs[-30:], du=self._dus[-30:]))
    return info
newton.NewtonSolver.relax = relax
o = dict(verbose=False, log_every=0, probe=probe); o.update(O); PROV = provenance([path], dict(O, t_stop=t_stop))
s = newton.NewtonSolver(mdl.build(feb.read(path)), o)
try: s.run()
except Stop: print('stopped at', s.t)
print(save('v06_fref_' + tag, dict(prov=PROV, rows=rows, failed=trace))); print('done', len(rows), time.time() - t0)
