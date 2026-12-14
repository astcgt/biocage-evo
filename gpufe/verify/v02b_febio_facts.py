"""FEBio-only facts for a V2b registration (no gpufe evaluation): per design, window and cage face the number of plot states
with t >= 3.5 and how many of them carry a sliding contact force of at least F_MIN, with the reader check within READER_TOL.
A unit (design, window, face) with at least MIN_STATES such states can be judged by v02b_read.py.

usage: v02b_febio_facts.py <tag> <tied window set directory> <design dir> [<design dir> ...]     -> v02b_facts_<tag>.json
"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
from prov import provenance, save, OUT
if __name__ != '__main__': raise SystemExit(0)                        # imported (load check): no run
import numpy as np
ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, ROOT)
import feb
from common import xplt
from v02b_read import F_MIN, READER_TOL, MIN_STATES, FACES, WINDOWS
tag, A = sys.argv[1], os.path.abspath(sys.argv[2]); rep = dict(prov=provenance(), rules=dict(F_MIN=F_MIN, READER_TOL=READER_TOL, MIN_STATES=MIN_STATES), units={}, designs={})
for dd in sys.argv[3:]:
    d = dd.split('_')[0]; rep['designs'][d] = dd
    for w in WINDOWS:
        W = os.path.join(A, dd, 'w_' + w)
        try:
            fb = feb.read(os.path.join(W, 'case.feb')); Xn = np.asarray(fb['X']); win = xplt.read(os.path.join(W, 'case.xplt')); sid = {v: k for k, v in win['surfaces'].items()}
        except Exception as e:
            for face in FACES: rep['units']['%s %s %s' % (d, w, face)] = dict(error=repr(e)[:200], judgeable=False)
            continue
        seen = set(); rows = {f: [] for f in FACES}
        for st in win['states']:
            t = round(float(st['time']), 6)
            if t < 3.5 - 1e-6 or t in seen: continue
            seen.add(t); x = Xn + np.asarray(st['node']['displacement'][0]).reshape(-1, 3)
            for face in FACES:
                F = np.asarray(fb['surfaces'][face]); P = x[F]; Aa = np.linalg.norm(0.5 * np.cross(P[:, 2] - P[:, 0], P[:, 3] - P[:, 1]), axis=1)
                tr = np.asarray(st['face']['contact traction'][sid[face]]); cf = np.asarray(st['face']['contact force'][sid[face]]).reshape(-1); nF = float(np.linalg.norm(cf))
                rc = float(np.linalg.norm((tr * Aa[:, None]).sum(0) - cf) / nF) if nF > 0 else None
                rows[face].append((t, nF, rc))
        for face in FACES:
            ok = [r for r in rows[face] if r[1] >= F_MIN and r[2] is not None and r[2] <= READER_TOL]
            rep['units']['%s %s %s' % (d, w, face)] = dict(states=len(rows[face]), states_judgeable=len(ok), t_last=max(seen) if seen else None,
                                                           F_min=min(r[1] for r in rows[face]) if rows[face] else None, F_max=max(r[1] for r in rows[face]) if rows[face] else None,
                                                           judgeable=len(ok) >= MIN_STATES)
        print(d, w, {f[-3:]: (rep['units']['%s %s %s' % (d, w, f)]['states'], rep['units']['%s %s %s' % (d, w, f)]['states_judgeable']) for f in FACES}, flush=True)
rep['judgeable_units'] = sorted(k for k, u in rep['units'].items() if u['judgeable'])
print('judgeable units %d of %d' % (len(rep['judgeable_units']), len(rep['units']))); print(save('v02b_facts_' + tag, rep))
