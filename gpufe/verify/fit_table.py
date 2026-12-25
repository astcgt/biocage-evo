"""Table of fit_read reports (no solve, no verdict): one row per window, then summary numbers of the difference
gpufe - FEBio of the production friction read-out (each code at its own evaluation point).
The rows come from the lane lists when one is given (list=<file>, may repeat): a run of the list that has no read-out
(not started, stopped, no report, evaluation point not reached) stays in the table and in every count as 'no answer'.
The summary numbers of the difference use only rows where both codes are read at the same kind of evaluation point;
rows with different points are listed and counted apart.
skip=<suffix>,<suffix>: rows whose name ends with one of these (option variants of a window that has a base row) are
printed but left out of the summary, so that a window counts once.
usage: python3 fit_table.py <prefix> [<prefix> ...] [list=<lane list file> ...] [skip=<suffix>,...]
       reads results/gpufe_verify/v2/fit_read_<prefix>*.json     -> fit_table_<first prefix>.json"""
# preflight-env: /opt/tljh/user/bin/python3
import os, sys, glob, json, numpy as np
from prov import OUT, save
if __name__ != '__main__': raise SystemExit(0)
rows = []; ARG = [a for a in sys.argv[1:] if not a.startswith('skip=')]; SKIP = [x for a in sys.argv[1:] if a.startswith('skip=') for x in a[5:].split(',') if x]
PRE = [a for a in ARG if not a.startswith('list=')]; LISTS = [a[5:] for a in ARG if a.startswith('list=')]
listed = [ln.split()[0] for L in LISTS for ln in open(L) if ln.strip() and not ln.startswith('#')]
files = {os.path.basename(f)[9:-5]: f for pre in PRE for f in sorted(glob.glob(os.path.join(OUT, f'fit_read_{pre}*.json')))}
for tag in listed + [t for t in files if t not in listed]:
    if tag not in files:
        v = os.path.join(OUT, f'v20_window_{tag}.json'); st = json.load(open(v)).get('stop') if os.path.exists(v) else 'no run report'
        rows.append(dict(tag=tag, design=None, window='?', febio_point=None, gpufe_point=None, febio_post=None, gpufe_post=None, diff_post=None, febio_u_h=None, diff_u_h=None, febio_cls=None, gpufe_cls=None,
                         stop=st, wall_s=None, cuts=None, febio_window_wall_s=None, febio_equals_stored=None, error='no read-out report')); continue
    for f in [files[tag]]:
        r = json.load(open(f)); fe, gf = r['febio'], r['gpufe']; run = r.get('gpufe_run') or {}; fw = r.get('febio_window_resources') or {}
        rows.append(dict(tag=os.path.basename(f)[9:-5], design=r['design'], window=r['window'], febio_point=fe.get('eval_point'), gpufe_point=gf.get('eval_point'), febio_post=fe.get('post_mm'), gpufe_post=gf.get('post_mm'),
                         diff_post=r.get('diff_post_mm'), febio_u_h=fe.get('u_h_mm'), diff_u_h=r.get('diff_u_h_mm'), febio_cls=fe.get('cls'), gpufe_cls=gf.get('cls'), stop=run.get('stop'), wall_s=run.get('total_wall_s'),
                         cuts=(run.get('counts') or {}).get('cuts'), febio_window_wall_s=fw.get('wall_s'), febio_equals_stored=r.get('febio_equals_stored'), error=gf.get('error') or gf.get('note')))
f3 = lambda v: '   -   ' if v is None else f'{v:7.3f}'
print('tag                          win  FEBio   gpufe    diff   u_h dif  class F/g      stop      wall  cuts FEBio-win-wall')
for r in rows:
    print(f"{r['tag']:28s} {r['window'][:3]} {f3(r['febio_post'])} {f3(r['gpufe_post'])} {f3(r['diff_post'])} {f3(r['diff_u_h'])}  {str(r['febio_cls']):4s}/{str(r['gpufe_cls']):4s} {str(r['stop'])[:14]:14s} {(r['wall_s'] or 0):6.0f} {str(r['cuts']):>4s} {str(r['febio_window_wall_s']):>8s}"
          + ('' if r['febio_point'] == r['gpufe_point'] else f"  POINT {r['febio_point']}/{r['gpufe_point']}") + (f"  {r['error'][:60]}" if r['error'] else ''))
summ = {}
for key, sel in (('all', lambda r: True), ('extension', lambda r: r['window'] == 'extension'), ('flexion', lambda r: r['window'] == 'flexion'), ('febio_0p35_to_0p65', lambda r: r['febio_post'] is not None and 0.35 <= r['febio_post'] <= 0.65)):
    x = [r for r in rows if sel(r) and not any(r['tag'].endswith(k) for k in SKIP)]; ok = [r for r in x if r['diff_post'] is not None and r['febio_point'] == r['gpufe_point']]
    d = np.array([r['diff_post'] for r in ok]); u = np.array([r['diff_u_h'] for r in ok])
    if not len(x): continue
    summ[key] = dict(n=len(x), read_same_point=len(d), no_answer=[r['tag'] for r in x if r['gpufe_post'] is None], other_point=[r['tag'] for r in x if r['gpufe_post'] is not None and r['febio_point'] != r['gpufe_point']], same_point=sum(1 for r in x if r['febio_point'] == r['gpufe_point'] and r['gpufe_point']), same_class=sum(1 for r in x if r['febio_cls'] == r['gpufe_cls']),
                     pass_fail_flips=sum(1 for r in x if {r['febio_cls'], r['gpufe_cls']} == {'pass', 'fail'}),
                     diff_post=None if not len(d) else dict(mean=float(d.mean()), median_abs=float(np.median(abs(d))), p90_abs=float(np.percentile(abs(d), 90)), max_abs=float(abs(d).max())),
                     diff_u_h=None if not len(u) else dict(mean=float(u.mean()), median_abs=float(np.median(abs(u))), p90_abs=float(np.percentile(abs(u), 90)), max_abs=float(abs(u).max())),
                     wall_s_median=float(np.median([r['wall_s'] for r in x if r['wall_s']])) if any(r['wall_s'] for r in x) else None)
    if len(d) >= 3:
        fx = np.array([r['febio_post'] for r in ok]); gx = fx + d
        summ[key]['fit_gpufe_on_febio'] = dict(zip(('slope', 'intercept'), map(float, np.polyfit(fx, gx, 1)))); summ[key]['pearson_r'] = float(np.corrcoef(fx, gx)[0, 1])
        rk = lambda v: np.argsort(np.argsort(v)); summ[key]['spearman_r'] = float(np.corrcoef(rk(fx), rk(gx))[0, 1])
print(json.dumps(summ, indent=1)); save('fit_table_' + PRE[0], dict(note='development table, no verdict', skipped_in_summary=SKIP, rows=rows, summary=summ))
