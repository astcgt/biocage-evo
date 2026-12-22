"""V6 development read-out (no verdict): in the release step, how much of the slip difference between two
stop-rule levels comes from the tolerance and how much from the increment size.

What: compares the slip (mean cage node displacement minus mean C4 endplate node displacement, as in v06_ladder.py)
      of v20_window reports at the times they share, up to a given time.
Why:  a tight-tolerance run that is cut once keeps the halved increments, so a plain comparison with a
      deck-tolerance run mixes two effects in a path-dependent friction step.
How:  I = same tolerances, different increments; T = same increments, different tolerances; noise = two runs
      with the same tolerances and increments. Ratio = |slip difference| / (0.1 % x max(|slip|, 0.031 mm)).

usage: python3 v06d_release_separation.py <t_hi> fine=<tag> coarse=<tag> coarse2=<tag> tight=<tag> [out_tag]
"""
import os, sys, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, '..', '..', 'results', 'gpufe_verify', 'v2')
U, REL, T0 = 0.031, 0.001, 2.0

def load(tag):
    r = json.load(open(os.path.join(OUT, 'v20_window_%s.json' % tag)))
    return r, {round(x['t'], 6): np.array(x['cage_mean']) - np.array(x['c4_mean']) for x in r['rows'] if 'cage_mean' in x}

def compare(a, b, hi):
    ts = sorted(t for t in a if t in b and T0 - 1e-9 <= t <= hi + 1e-9)
    d = [(float(np.linalg.norm(a[t] - b[t])), float(np.linalg.norm(a[t] - b[t]) / (REL * max(np.linalg.norm(b[t]), U))), t) for t in ts]
    w = max(d, key=lambda q: q[1])
    return dict(shared_times=len(ts), worst_ratio=round(w[1], 2), worst_mm=float('%.3g' % w[0]), t_worst=w[2])

def main():
    hi = float(sys.argv[1]); tags = dict(a.split('=') for a in sys.argv[2:] if '=' in a)
    out_tag = [a for a in sys.argv[2:] if '=' not in a]; R = {k: load(t) for k, t in tags.items()}
    rep = dict(t_hi=hi, tags=tags, bound='0.1 % of max(|slip|, 0.031 mm)', runs={})
    for k, (r, _) in R.items():
        rel = [x for x in r['rows'] if T0 + 1e-9 < x['t'] <= T0 + 1 + 1e-9]
        rep['runs'][k] = dict(stop=str(r.get('stop')), t_end=r.get('t_end'), release_increments=len(rel), iterations=sum(x['iters'] for x in rel),
                              cuts=sum(x['cuts'] for x in rel), max_residual_N=float('%.3g' % max(x['res'] for x in rel)),
                              options=r.get('prov', {}).get('options'), cycle_acceptances=len(r.get('cycle_log') or []))
    S = {k: v[1] for k, v in R.items()}
    rep['noise_same_tolerance_same_increments'] = compare(S['coarse2'], S['coarse'], hi)
    rep['I_increment_effect_same_tolerance'] = compare(S['fine'], S['coarse'], hi)
    rep['T_tolerance_effect_same_increments'] = compare(S['fine'], S['tight'], hi)
    rep['mixed_coarse_against_tight'] = compare(S['coarse'], S['tight'], hi)
    path = os.path.join(OUT, 'v06d_release_separation_%s.json' % (out_tag[0] if out_tag else 'dev'))
    json.dump(rep, open(path, 'w'), indent=1); print(json.dumps({k: v for k, v in rep.items() if k != 'runs'}, indent=1)); print('saved', os.path.relpath(path, HERE))

if __name__ == '__main__':
    main()
