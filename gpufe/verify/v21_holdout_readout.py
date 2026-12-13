"""Read-out of the registered comparisons of friction production windows with FEBio (V21A, V21D): per window the
registered quantities from the report of verify/v20_window.py. No solver run.
Registrations: results/gpufe_verify/v2/GPUFE_V21A_PREREGISTRATION.md, results/gpufe_verify/v2/GPUFE_V21D_PREREGISTRATION.md.
  R1  slip vector s = mean cage-node displacement - mean C4 endplate-node displacement; difference from FEBio at the
      last FEBio output time and the largest difference over the FEBio output times of the window;
      limit L = max(5 % of FEBio's |s| at the window end, 0.02 mm);
  R2  C3 reference point x and z: largest difference / largest |value| in the window, limit 5 %;
  complete: the run reached the end of the deck;
  extra points: increments of gpufe in the dynamic steps that are not time points of FEBio (cut increments), when the
      run was given FEBio's time points.
usage: python v21_holdout_readout.py <name of the output> <tag> [<tag> ...]"""
# preflight-env: /opt/tljh/user/bin/python3
import os, sys, json, numpy as np
from prov import provenance, save, OUT
if __name__ != '__main__': raise SystemExit(0)
REL, FLOOR, R2_LIM = 0.05, 0.02, 0.05                                     # frozen in the registrations
rep = dict(prov=provenance([], dict(args=sys.argv[1:])), limits=dict(rel=REL, floor_mm=FLOOR, r2=R2_LIM), windows=[])
for tag in sys.argv[2:]:
    r = json.load(open(os.path.join(OUT, f'v20_window_{tag}.json'))); c = r.get('compare') or {}; s = c.get('cage_vs_c4_mm')
    w = dict(tag=tag, case=r['case'], stop=r['stop'], t_end=r['t_end'], complete=bool(r['stop'] == 'finished'), git=r['prov']['git'], wall_s=r.get('total_wall_s'),
             counts=r.get('counts'))
    tp = r['prov']['opts'].get('time_points')
    if tp:
        fp = np.array(tp); on = lambda t: bool(np.abs(fp - t).min() <= 2e-5)
        dyn = {x['step'] for x in r['rows'] if on(x['t'])}                  # the steps that hold FEBio time points (the dynamic steps)
        last = {st: max(x['t'] for x in r['rows'] if x['step'] == st) for st in dyn}
        w['febio_points'] = len(tp)                                         # extra: increments of those steps that are neither a FEBio point nor the step end
        w['extra_points'] = int(sum(1 for x in r['rows'] if x['step'] in dyn and not on(x['t']) and x['t'] < last[x['step']] - 1e-9))
        w['missed_febio_points'] = int(sum(np.abs(np.array([x['t'] for x in r['rows']]) - f).min() > 2e-5 for f in fp))
    if s:
        L = max(REL * s['febio_norm_last'], FLOOR)
        w.update(febio_slip_end_mm=s['febio_norm_last'], r1_end_mm=s['diff_last_mm'], r1_max_mm=s['max_diff_mm'], L_mm=L, percent_meaningful=bool(s['febio_norm_last'] >= 0.4),
                 r1_ok=bool(w['complete'] and s['diff_last_mm'] <= L and s['max_diff_mm'] <= L), r2_x=c['c3']['x']['rel'], r2_z=c['c3']['z']['rel'],
                 r2_ok=bool(c['c3']['x']['rel'] <= R2_LIM and c['c3']['z']['rel'] <= R2_LIM), n_febio_times=c['n_times'])
    else: w['r1_ok'] = False
    rep['windows'].append(w)
    print(tag, {k: (round(v, 4) if isinstance(v, float) else v) for k, v in w.items() if k not in ('case', 'counts')}, flush=True)
W = rep['windows']
rep['verdict'] = ('not passed' if not all(w['r1_ok'] for w in W) else 'passed' if all(w.get('r2_ok') for w in W) else 'grey zone')
print('verdict:', rep['verdict']); print('saved', save(sys.argv[1], rep))
