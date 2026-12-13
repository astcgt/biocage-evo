"""V6, exploratory count (no verdict): in how many increments of stored window reports could the absolute residual floor
(res_abs, 0.05 N; newton.py accepts an iterate when the residual norm is at or below it, without the displacement and
energy criteria) have decided convergence? The reports keep the final residual norm of every increment, not the
criterion that fired, so the count of increments with a final residual <= res_abs is an UPPER bound of the increments
accepted by the floor alone; increments with a larger final residual were accepted by the displacement / energy criteria.
usage: python v06_floor_count.py <out name> <report tag>..."""
# preflight-env: /opt/tljh/user/bin/python3
import sys, json, os, numpy as np
from prov import provenance, save, OUT
if __name__ != '__main__': raise SystemExit(0)                        # imported (load check): no run
FLOOR = 0.05; rep = dict(prov=provenance([], dict(floor_N=FLOOR)), windows={}); tot = dict(static=[0, 0], dynamic=[0, 0])
for tag in sys.argv[2:]:
    rows = json.load(open(os.path.join(OUT, f'v20_window_{tag}.json')))['rows']; w = {}
    for name, lo, hi in (('static', 0.0, 3.0), ('dynamic', 3.0, 4.0)):
        q = np.array([r['res'] for r in rows if lo < r['t'] <= hi + 1e-9])
        if len(q) == 0: continue
        k = int((q <= FLOOR).sum()); tot[name][0] += k; tot[name][1] += len(q)
        w[name] = dict(increments=len(q), final_residual_at_or_below_floor=k, median_N=float(np.median(q)), max_N=float(q.max()))
    rep['windows'][tag] = w; print(tag, w)
rep['total'] = {k: dict(at_or_below_floor=v[0], increments=v[1]) for k, v in tot.items()}
print('saved', save(sys.argv[1], rep), rep['total'])
