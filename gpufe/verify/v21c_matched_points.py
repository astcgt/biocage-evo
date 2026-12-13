"""V21c (cause of the V21a difference before the window): does gpufe reproduce FEBio's cage slip at the end of the
follower-load step (t 3.5) when it takes FEBio's own time points in that step?
Registered use: results/gpufe_verify/v2/GPUFE_V21C_PREREGISTRATION.md.
Two gpufe runs of the same parent deck (verify/v20_window.py), FEBio from the node logs of its own run:
  arm A  default increments (the control: the difference must be present here);
  arm B  time_points = FEBio's converged times inside the last step.
Slip vector s = mean cage-node displacement - mean C4 endplate-node displacement.
No solver run here.
usage: python v21c_matched_points.py points <case.feb>          prints FEBio's converged times inside the last step (JSON)
       python v21c_matched_points.py read <case.feb> <tag A> <tag B>"""
# preflight-env: /opt/tljh/user/bin/python3
import os, re, sys, json, numpy as np
from prov import provenance, save, OUT
if __name__ != '__main__': raise SystemExit(0)
import feb

TOL = 0.010                                                               # mm, frozen in the registration


def febio_times(case):
    """Converged times of the FEBio run (case.log beside the deck) inside the last step of the deck."""
    m = feb.read(case); t0 = 0.0
    for st in m['steps'][:-1]: t0 += st['control']['time_steps'] * st['control']['step_size']
    c = m['steps'][-1]['control']; t1 = t0 + c['time_steps'] * c['step_size']
    ts = [float(v) for v in re.findall(r'converged at time : ([0-9.eE+-]+)', open(os.path.join(os.path.dirname(case), 'case.log')).read())]
    return m, t0, t1, [t for t in ts if t0 + 1e-9 < t < t1 + 1e-9]


def read_log(p):
    out, t = {}, None
    for line in open(p):
        if line.startswith('*Time'): t = float(line.split('=')[1]); out[t] = []
        elif line[:1].isdigit() and t is not None: out[t].append([float(v) for v in line.split(',')[1:]])
    return {k: np.array(v) for k, v in out.items()}


mode, case = sys.argv[1], sys.argv[2]
m, t0, t1, ts = febio_times(case)
if mode == 'points':
    print(json.dumps([t for t in ts if t < t1 - 1e-9])); raise SystemExit(0)
d = os.path.dirname(case)
files = [l['file'] for l in m['logs'] if l['kind'] == 'node_data' and l['data'] == 'ux;uy;uz']
C = read_log(os.path.join(d, next(f for f in files if 'cage' in f))); E = read_log(os.path.join(d, next(f for f in files if 'C4' in f)))
RB = read_log(os.path.join(d, next(l['file'] for l in m['logs'] if l['kind'] == 'rigid_body_data')))
key = lambda D, t: min(D, key=lambda k: abs(k - t))                       # the log prints 6 significant digits
sf = np.array([C[key(C, t)].mean(0) - E[key(E, t)].mean(0) for t in ts]); bf = np.array([RB[key(RB, t)][0] for t in ts]); tf = np.array(ts)
rep = dict(prov=provenance([case], dict(args=sys.argv[1:])), case=case, step=[t0, t1], tol_mm=TOL, febio_times=len(ts),
           febio=dict(slip_end=sf[-1].tolist(), slip_end_norm=float(np.linalg.norm(sf[-1])), c3_x_max=float(bf[:, 0].max()), c3_z_max=float(bf[:, 2].max())), arms={})
for arm, tag in zip('AB', sys.argv[3:5]):
    r = json.load(open(os.path.join(OUT, f'v20_window_{tag}.json'))); rows = [x for x in r['rows'] if x['t'] > t0 + 1e-9]
    tg = np.array([x['t'] for x in rows]); sg = np.array([np.array(x['cage_mean']) - np.array(x['c4_mean']) for x in rows]); bg = np.array([x['c3'] for x in rows])
    gi = np.stack([np.interp(tf, tg, sg[:, j]) for j in range(3)], 1); dd = np.linalg.norm(gi - sf, axis=1)
    matched = len(tg) == len(tf) and bool(np.abs(tg - tf).max() < 2e-5)
    a = dict(tag=tag, stop=r['stop'], t_end=r['t_end'], git=r['prov']['git'], dirty=r['prov']['dirty_gpufe'], opts=r['prov']['opts'], increments_in_step=len(rows),
             iterations_in_step=int(sum(x['iters'] for x in rows)), cuts_in_step=int(sum(x['cuts'] for x in rows)), time_points_equal_febio=matched,
             slip_end=sg[-1].tolist(), slip_end_norm=float(np.linalg.norm(sg[-1])), diff_end_mm=float(dd[-1]), max_diff_in_step_mm=float(dd.max()), t_of_max=float(tf[dd.argmax()]),
             c3_x_max=float(bg[:, 0].max()), c3_z_max=float(bg[:, 2].max()), complete=bool(r['stop'] == 'finished' and abs(r['t_end'] - t1) < 1e-6))
    rep['arms'][arm] = a
    print(f"arm {arm} {tag}: complete {a['complete']} increments {a['increments_in_step']} cuts {a['cuts_in_step']} points equal FEBio {matched} | slip end FEBio {np.round(sf[-1], 4).tolist()} "
          f"gpufe {np.round(sg[-1], 4).tolist()} diff {a['diff_end_mm']:.4f} mm, max in step {a['max_diff_in_step_mm']:.4f} at t {a['t_of_max']:.4f} | C3 x max {a['c3_x_max']:.3f} (FEBio {rep['febio']['c3_x_max']:.3f}) "
          f"z max {a['c3_z_max']:.3f} (FEBio {rep['febio']['c3_z_max']:.3f})", flush=True)
A, B = rep['arms'].get('A'), rep['arms'].get('B')
if A and B:
    if not (A['complete'] and B['complete']): v = 'not computed (a run did not reach the end of the step)'
    elif A['diff_end_mm'] <= TOL: v = 'void (the control arm already agrees: no difference to explain on this deck)'
    elif not B['time_points_equal_febio']: v = 'void (arm B did not take FEBio\'s time points: increments were cut)'
    elif B['diff_end_mm'] <= TOL: v = 'explained (with FEBio\'s time points the slip at the end of the step agrees within the tolerance)'
    elif B['diff_end_mm'] <= 0.5 * A['diff_end_mm']: v = 'partly explained (the difference at least halves but stays above the tolerance)'
    else: v = 'not explained (the difference stays with FEBio\'s time points)'
    rep['verdict'] = v; rep['ratio_B_over_tol'] = B['diff_end_mm'] / TOL; rep['ratio_B_over_A'] = B['diff_end_mm'] / A['diff_end_mm']
    print('verdict:', v, '| B/tol', round(rep['ratio_B_over_tol'], 3), '| B/A', round(rep['ratio_B_over_A'], 3))
print('saved', save('v21c_matched_points', rep))
