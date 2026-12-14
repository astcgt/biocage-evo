"""FEBio-only check of one reference window: is the verdict number resolved at the read-out, and how far is the end moment
from the target. It replaces the measure J of v20_ref_spread.py, which counted a steep but smooth trend as spread.

Input: the per-state values that v20_ref_spread.py stored (mu_squeeze of every plot state; no new evaluation) and the
bracket of the verdict programs themselves (methods/e03_mu_req.target_bracket: the two valid logged states around the
target moment; micro-step, residual and spike states are dropped there).

  read-out   mu_squeeze interpolated between the bracket states with the bracket's own fraction (what e04 reports)
  R          largest residual of a straight-line fit of mu_squeeze against time through four valid plot states around the
             read-out (the bracket states and one neighbour on each side; the last four when the target is not reached),
             divided by |read-out|. A smooth trend gives R near 0 whatever its slope.
  margin     largest |moment| of the valid states divided by the target (above 1: the window passes the target)

usage: v20b_ref_check.py <FEBio window directory> <name of the stored v20_ref_spread report> <tag>
"""
import os, sys, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); EVO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, os.path.join(EVO, 'methods')); sys.path.insert(0, os.path.join(EVO, 'common'))
from prov import provenance, save, OUT
import e03_mu_req as e3
if __name__ != '__main__': raise SystemExit(0)                        # imported (load check): no run
cd, stored, tag = sys.argv[1], sys.argv[2], sys.argv[3]
sch = json.load(open(os.path.join(cd, 'physio_schedule.json'))); br = e3.target_bracket(cd, sch)
st = json.load(open(os.path.join(OUT, stored + '.json')))['states']
wname = os.path.basename(os.path.normpath(cd))[2:]; k = br[wname]; Mt = float(sch['target_moment_Nmm'])
vt = np.array(k['valid_times']); S = [s for s in st if len(vt) and np.abs(vt - s['t']).min() < 1e-6]      # valid plot states
t = np.array([s['t'] for s in S]); mu = np.array([s['mu_squeeze'] for s in S])
def at(tt):
    i = int(np.abs(t - tt).argmin())
    if abs(t[i] - tt) > 1e-6: raise SystemExit(f'no valid plot state at t {tt}')
    return i
ia, ib = at(k['t_a']), at(k['t_b']); ro = float(mu[ia] + k['frac'] * (mu[ib] - mu[ia]))
lo = max(0, min(ia - 1, len(S) - 4)); hi = min(len(S), lo + 4); x = t[lo:hi] - t[lo:hi].mean(); y = mu[lo:hi]
A = np.c_[np.ones(len(x)), x]; c = np.linalg.lstsq(A, y, rcond=None)[0]; R = float(np.abs(y - A @ c).max() / abs(ro))
wi = [w['name'] for w in sch['windows']].index(wname); dof = sch['windows'][wi]['dof']
Mmax = max(abs(d[wi + 1][e3.COL[dof]]) for tt, d in e3.drive_rows(cd) if (wi + 1) in d and len(vt) and np.abs(vt - tt).min() < 1e-9)   # over the valid logged states
rep = dict(prov=provenance([os.path.join(cd, 'case.feb')]), window_dir=os.path.relpath(os.path.abspath(cd), os.path.dirname(EVO)), stored=stored, window=wname,
           reached=bool(k['reached']), t_a=k['t_a'], t_b=k['t_b'], frac=k['frac'], coarse=bool(k['coarse']), M_a=k['M_a'], M_b=k['M_b'], n_invalid=k['check']['n_invalid'],
           mu_squeeze_readout=ro, fit_times=[float(v) for v in t[lo:hi]], fit_values=[float(v) for v in y], n_fit=int(hi - lo), R=R,
           margin=float(Mmax / Mt))
save(f'v20b_ref_{tag}', rep)
print(f"{tag}: reached {rep['reached']} t_a {k['t_a']:.4f} t_b {k['t_b']:.4f} read-out {ro:.5f} R {R:.4f} (n {hi - lo}) margin {rep['margin']:.3f} invalid rows {k['check']['n_invalid']}", flush=True)
