"""V7 (a run can be repeated): compare two or more runs of v20_window.py of the same input and the same options.
Read-out per pair (first run against each other run), over every increment:
  same increments (times), same number of iterations in every increment;
  largest |difference| of the C3 position (mm) and rotation vector (rad), of the mean displacement of the logged cage
  nodes and of the logged C4 endplate nodes (mm); the reaction force and moment of C3 are reported, not judged.
PASS of a pair: both runs finished, same input file (hash), same solver options, same times, largest difference
<= TOL = 1e-6 (mm, rad; plan item V7). 'bit_identical' is reported when every compared number is exactly equal.
Controls on the comparison itself (plan section 2 rule 4): one value of a copy of the second run moved by 2 x TOL must
fail, moved by 0.5 x TOL must not add a failure.
usage: python v07_repeat.py <out tag> <run tag 1> <run tag 2> [<run tag 3> ...]"""
# preflight-env: /opt/tljh/user/bin/python3
import os, sys, json, copy, numpy as np
from prov import provenance, save, OUT
if __name__ != '__main__': raise SystemExit(0)                        # imported (load check): no run
TOL = 1e-6; KEYS = (('c3', 0, 6), ('cage_mean', 0, 3), ('c4_mean', 0, 3))
tag, runs = sys.argv[1], sys.argv[2:]
R = {t: json.load(open(os.path.join(OUT, 'v20_window_' + t + '.json'))) for t in runs}


def pair(a, b):
    A, B = a['rows'], b['rows']
    out = dict(finished=[a['stop'], b['stop']], same_input=a['prov']['inputs'] == b['prov']['inputs'] and bool(a['prov']['inputs']), same_options=a['prov']['opts'] == b['prov']['opts'],
               gpu=[a['prov'].get('gpu'), b['prov'].get('gpu')], increments=[len(A), len(B)], iterations=[sum(r['iters'] for r in A), sum(r['iters'] for r in B)])
    out['same_times'] = len(A) == len(B) and all(abs(x['t'] - y['t']) <= 1e-12 for x, y in zip(A, B))
    out['same_iterations'] = [x['iters'] for x in A] == [y['iters'] for y in B]
    if out['same_times']:
        d = [(float(np.abs(np.array(x[k][i:j]) - np.array(y[k][i:j])).max()), x['t'], k) for x, y in zip(A, B) for k, i, j in KEYS if k in x and k in y]
        out['n_compared'] = len(d); m = max(d) if d else (None, None, None); out['max_abs_diff'], out['at_t'], out['at_key'] = m
        out['bit_identical'] = bool(d) and all(v[0] == 0.0 for v in d)
        fr = [float(np.abs(np.array(x['c3'][6:]) - np.array(y['c3'][6:])).max()) for x, y in zip(A, B) if 'c3' in x and 'c3' in y]
        out['reaction_max_abs_diff'] = max(fr) if fr else None
    else: out['max_abs_diff'] = None; out['bit_identical'] = False; out['n_compared'] = 0
    out['pass'] = bool(out['finished'] == ['finished', 'finished'] and out['same_input'] and out['same_options'] and out['same_times'] and out['n_compared'] > 0
                       and out['max_abs_diff'] is not None and out['max_abs_diff'] <= TOL)
    return out


def moved(b, delta):
    c = copy.deepcopy(b); r = c['rows'][len(c['rows']) // 2]; r['c3'][0] += delta; return c


rep = dict(prov=provenance(), tol=TOL, runs=runs, case=R[runs[0]]['case'], options=R[runs[0]]['prov']['opts'], pairs={}, controls={})
for t in runs[1:]: rep['pairs'][f'{runs[0]} | {t}'] = pair(R[runs[0]], R[t])
a, b = R[runs[0]], R[runs[1]]; base = pair(a, b)
c2 = pair(a, moved(b, 2 * TOL)); ch = pair(a, moved(b, 0.5 * TOL))
rep['controls'] = dict(twice_tol=dict(max_abs_diff=c2['max_abs_diff'], caught=(not c2['pass']) if base['pass'] else None),
                       half_tol=dict(max_abs_diff=ch['max_abs_diff'], not_caught=(ch['pass'] == base['pass'])))
rep['controls_ok'] = bool(rep['controls']['half_tol']['not_caught'] and rep['controls']['twice_tol']['caught'] in (True, None))
rep['pass'] = bool(rep['pairs']) and all(p['pass'] for p in rep['pairs'].values()) and rep['controls_ok']
print(json.dumps({k: v for k, v in rep.items() if k != 'prov'}, indent=1)); print(save('v07_repeat_' + tag, rep))
