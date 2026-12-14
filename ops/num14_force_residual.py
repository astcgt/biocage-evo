"""Capability check NUM-14 FRIC: does the rigid-body FORCE residual of the route-E windows move the friction read-outs?

Route-E windows (relative prescribed rotation of the C3 pot) have no moment residual: all three rotations are prescribed. The verdict
code records the force residual of the driven body (e03 rb_fres_max: |F_rb - follower|) and does not use it. This script measures
what the read-outs would be if states above a force-residual cut were dropped.

Rule fixed BEFORE the read (platform human_study/DECISIONS.md 2026-12-08 09:5x):
  for every route-E window that is a verdict source today (results/method/fric/verdicts.json), re-read the verdict quantities
  (posterior translation and any-direction translation at the window's evaluation point) with the states whose force residual
  exceeds the cut removed; cuts 10 % and 20 % of the follower load (10 N and 20 N at 100 N).
  pass side: no window changes its class (pass / grey / fail / no evaluation point) AND the largest read-out change is at most
  U = 0.031 mm (the expanded uncertainty of the read-out, usage limit R19).
The read-outs are rebuilt from the text logs only (C3pot.txt, cage_nodes.txt, C4_endplate_nodes.txt) with the verdict code's own
bracket function (e03.target_bracket; its DYN_F switch is the cut). The baseline (no cut) must reproduce the stored values:
that is the check that this script reads what the verdict reads.
usage: python num14_force_residual.py [workers=2]  -> results/method/numconv/num14_force_residual.json
"""
import os, sys, json, time, math
from concurrent.futures import ProcessPoolExecutor
for k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ.setdefault(k, '1')
import numpy as np
E = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); P = os.path.join(os.path.dirname(E), 'biocage_simulation_test_oct2026')
R = os.path.join(P, 'human_study/al_v2'); sys.path[:0] = [os.path.join(E, 'methods'), os.path.join(E, 'common')]
import e03_mu_req as e3, e04_dislocation as e4
INTACT = dict(flexion=0.1009, extension=0.1286, LB_right=0.0713, LB_left=0.0717, AR_left=0.0905, AR_right=0.0907)   # as ops/fric_compare.py
GREY_LO, GREY_HI, LIM_ANY, U = 0.45, 0.55, 1.0, 0.031
CUTS = (None, 0.10, 0.20, 0.02)                          # fraction of the follower load. 0.02 is POST HOC (added after the 10 % / 20 % result was seen):
# the same fraction as the moment rule DYN_M; reported for information, it is not part of the pre-fixed rule


def cls(ev, post, uh):
    if ev is None or post is None: return 'no evaluation point'
    if uh > LIM_ANY or post > GREY_HI: return 'fail'
    return 'grey' if post >= GREY_LO else 'pass'


def read(cd, wn, logs, cut):
    """Read-outs of one window with force-residual cut `cut` (None = the verdict code as it is)."""
    c3, cn, c4 = logs; sch = json.load(open(os.path.join(cd, 'physio_schedule.json')))
    e3.DYN_F = cut; br = e3.target_bracket(cd, sch)[wn]; e3.DYN_F = None
    rel = lambda t: np.array(list(e4.nearest(cn, t)[0].values())).mean(0) - np.array(list(e4.nearest(c4, t)[0].values())).mean(0)
    out = dict(n_valid=len(br['valid_times']), n_dyn=br['check'].get('n_dyn'), rb_fres_max=br['check'].get('rb_fres_max'), reached=bool(br['reached']))
    if br['reached']:                                    # 1.5 N m state: the two bracketing states, linear in the moment (e04 main)
        ua = rel(br['t_a']); ub = rel(br['t_b']); u = ua + br['frac'] * (ub - ua) if br['frac'] > 0 else ua
        out.update(post_1p5=float(-u[0]), uh_1p5=float(math.hypot(u[0], u[1])))
    pts = []
    for t in br['valid_times']:                          # intact-ROM state (ops/fric_compare.py at_intact_rom)
        th = float(np.linalg.norm(e4.nearest(c3, t)[0][2][3:6])); u = rel(t); pts.append((th, t, float(np.hypot(u[0], u[1])), float(-u[0])))
    k = next((i for i, p in enumerate(pts) if p[0] >= INTACT[wn]), None)
    out['rom_reached'] = k is not None
    if k is not None:
        a, b = (pts[k - 1], pts[k]) if k > 0 else (pts[k], pts[k]); fr = (INTACT[wn] - a[0]) / (b[0] - a[0]) if b[0] > a[0] else 0
        out.update(uh_rom=a[2] + fr * (b[2] - a[2]), post_rom=a[3] + fr * (b[3] - a[3]))
    ev = '1.5Nm' if out['reached'] else ('ROM' if out['rom_reached'] else None)
    out['eval_point'] = ev; out['post'] = out.get('post_1p5') if ev == '1.5Nm' else out.get('post_rom') if ev == 'ROM' else None
    out['uh'] = out.get('uh_1p5') if ev == '1.5Nm' else out.get('uh_rom') if ev == 'ROM' else None; out['class'] = cls(ev, out['post'], out['uh'])
    return out


def one(job):
    p, wn, x = job; cd = os.path.join(R, x['set'], x['case_dir'], 'w_' + wn); r = dict(design=p, window=wn, set=x['set'], case_dir=x['case_dir'])
    try:
        if e3.drive_mode(cd) != 'rigid_relative': return dict(r, skipped='joint-driven window (has a moment residual rule)')
        logs = tuple(e4.read_log(os.path.join(cd, f)) for f in ('C3pot.txt', 'cage_nodes.txt', 'C4_endplate_nodes.txt'))
        r['stored'] = dict(eval_point=x.get('eval_point'), post=x.get('post_at_1p5Nm') if x.get('eval_point') == '1.5Nm' else x.get('post_at_rom'),
                           uh=x.get('u_h_at_1p5Nm') if x.get('eval_point') == '1.5Nm' else x.get('u_h_at_rom'))
        for c in CUTS: r['base' if c is None else f'cut{int(c * 100)}'] = read(cd, wn, logs, c)
    except Exception as ex: r['error'] = repr(ex)[:200]
    return r


if __name__ == '__main__':
    v = json.load(open(os.path.join(E, 'results/method/fric/verdicts.json')))
    jobs = [(p, wn, x) for p, d in sorted(v.items()) if not p.startswith('_') for wn, x in (d.get('windows') or {}).items()
            if not x.get('placeholder') and x.get('set') and not x.get('inherited_from')]
    with ProcessPoolExecutor(int(sys.argv[1]) if len(sys.argv) > 1 else 2) as ex: rows = list(ex.map(one, jobs))
    ok = [r for r in rows if 'base' in r]; S = {}
    repro = [abs(r['base']['post'] - r['stored']['post']) for r in ok if r['base']['post'] is not None and r['stored']['post'] is not None]
    for c in ('cut10', 'cut20', 'cut2'):
        dpost = [abs(r[c]['post'] - r['base']['post']) for r in ok if r[c]['post'] is not None and r['base']['post'] is not None]
        duh = [abs(r[c]['uh'] - r['base']['uh']) for r in ok if r[c]['uh'] is not None and r['base']['uh'] is not None]
        ch = [dict(design=r['design'], window=r['window'], base=r['base']['class'], cut=r[c]['class'], post_base=r['base']['post'], post_cut=r[c]['post'],
                   eval_base=r['base']['eval_point'], eval_cut=r[c]['eval_point']) for r in ok if r[c]['class'] != r['base']['class']]
        S[c] = dict(windows=len(ok), windows_with_states_removed=sum(1 for r in ok if r[c]['n_valid'] < r['base']['n_valid']),
                    states_removed=sum(r['base']['n_valid'] - r[c]['n_valid'] for r in ok), eval_point_changed=sum(1 for r in ok if r[c]['eval_point'] != r['base']['eval_point']),
                    max_abs_dpost_mm=max(dpost, default=None), max_abs_duh_mm=max(duh, default=None), n_dpost_above_U=sum(d > U for d in dpost), n_duh_above_U=sum(d > U for d in duh),
                    class_changes=ch, pass_side=(not ch) and max(dpost + duh, default=0) <= U, post_hoc=c == 'cut2')
    out = dict(time=time.strftime('%Y-%m-%dT%H:%M'), rule='platform DECISIONS 2026-12-08 09:5x (fixed before the read)', U_mm=U, cuts_fraction_of_follower=[0.10, 0.20],
               n_windows_in_verdicts=len(jobs), n_route_E=len(ok), n_joint_skipped=sum(1 for r in rows if 'skipped' in r), errors=[r for r in rows if 'error' in r],
               baseline_reproduces_stored=dict(n=len(repro), max_abs_diff_mm=max(repro, default=None), eval_point_equal=sum(1 for r in ok if r['base']['eval_point'] == r['stored']['eval_point'])),
               fres_base_valid_states_N=dict(median_of_window_max=float(np.median([r['base']['rb_fres_max'] for r in ok if r['base']['rb_fres_max'] is not None])),
                                             max=max(r['base']['rb_fres_max'] for r in ok if r['base']['rb_fres_max'] is not None)),
               summary=S, windows=rows)
    o = os.path.join(E, 'results/method/numconv/num14_force_residual.json'); json.dump(out, open(o, 'w'), indent=1)
    print(json.dumps({k: out[k] for k in out if k not in ('windows', 'summary')}, indent=1)); print(json.dumps({c: {k: v_ for k, v_ in s.items() if k != 'class_changes'} for c, s in S.items()}, indent=1))
    for c, s in S.items():
        for x in s['class_changes']: print(c, x)
