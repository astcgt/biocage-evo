"""Stores the nodal displacements of a gpufe run from its plot file before the plot file is deleted (no solve, no verdict):
the states from t 2 on (release, first rotation step, window), float32, for the start-guess study (training and test
data: displacement field at every increment).
usage: python3 fit_extract.py <gpufe run dir> [t_from=2.0]     -> <run dir>/U.npz  (t: times, U: (states, nodes, 3) mm)"""
# preflight-env: /opt/tljh/user/bin/python3
import os, sys, numpy as np
from prov import ROOT
if __name__ != '__main__': raise SystemExit(0)
sys.path.insert(0, os.path.join(ROOT, 'common'))
import xplt
run = sys.argv[1]; t_from = 2.0
for a in sys.argv[2:]:
    if a.startswith('t_from='): t_from = float(a[7:])
d = xplt.read(os.path.join(run, 'case.xplt')); T, U = [], []
for st in d['states']:
    if st['time'] is None or st['time'] < t_from - 1e-6: continue
    reg = st['node'].get('displacement')
    if not reg: continue
    T.append(float(st['time'])); U.append(np.asarray(next(iter(reg.values())), dtype=np.float32))
if not U: raise SystemExit('no displacement states from t %g on in %s' % (t_from, run))
U = np.stack(U); np.savez_compressed(os.path.join(run, 'U.npz.tmp.npz'), t=np.array(T), U=U); os.replace(os.path.join(run, 'U.npz.tmp.npz'), os.path.join(run, 'U.npz'))
print('extracted', U.shape, 'states from t', T[0], 'to', T[-1], '->', os.path.join(run, 'U.npz'), round(os.path.getsize(os.path.join(run, 'U.npz')) / 1e6, 1), 'MB')
