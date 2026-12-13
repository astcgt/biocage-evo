"""V21a follow-up (where the difference with FEBio starts): slip vector s = mean cage-node displacement - mean C4
endplate-node displacement at the end of each deck step BEFORE the window (t 1, 2, 3, 3.5), FEBio from the plot file of
the parent run (float32 nodal displacement), gpufe from the rows of the window runner (verify/v20_window.py).
No solver run. usage: python v21a_window_start.py <design>:<window>:<gpufe tag> ..."""
# preflight-env: /opt/tljh/user/bin/python3
import os, sys, json, numpy as np
from prov import AL, provenance, save, OUT, ROOT
if __name__ != '__main__': raise SystemExit(0)
sys.path[:0] = [ROOT]
import feb
from common import xplt
rep = dict(prov=provenance([], dict(args=sys.argv[1:])), cases=[])
for a in sys.argv[1:]:
    des, win, tag = a.split(':'); d = os.path.join(AL, 'pilot_mu03rN', des)
    m = feb.read(os.path.join(d, win, 'case.feb'))
    ids = {l['file']: np.array(l['ids']) - 1 for l in m['logs'] if l['kind'] == 'node_data' and l['data'] == 'ux;uy;uz'}
    cf = next(f for f in ids if 'cage' in f); ef = next(f for f in ids if 'C4' in f)
    X = xplt.read(os.path.join(d, 'case.xplt'))
    rows = json.load(open(os.path.join(OUT, f'v20_window_{tag}.json')))['rows']
    tg = np.array([r['t'] for r in rows]); rg = np.array([np.array(r['cage_mean']) - np.array(r['c4_mean']) for r in rows])
    out = []
    for st in X['states']:
        t = float(st['time'])
        if t <= 0: continue
        u = list(st['node']['displacement'].values())[0]; sf = u[ids[cf]].mean(0) - u[ids[ef]].mean(0); i = int(np.argmin(abs(tg - t)))
        out.append(dict(t=t, t_gpufe=float(tg[i]), febio=sf.tolist(), gpufe=rg[i].tolist(), diff_mm=float(np.linalg.norm(sf - rg[i])),
                        febio_norm=float(np.linalg.norm(sf)), gpufe_norm=float(np.linalg.norm(rg[i]))))
        print(f"{des} {win} t {t:.2f} FEBio {np.round(sf, 4).tolist()} gpufe {np.round(rg[i], 4).tolist()} diff {out[-1]['diff_mm']:.4f} mm", flush=True)
    rep['cases'].append(dict(design=des, window=win, tag=tag, steps=out))
print('saved', save('v21a_window_start', rep))
