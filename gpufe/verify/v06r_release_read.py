"""V6R read-out (registered: results/gpufe_verify/v2/GPUFE_V6R_PREREGISTRATION.md): stop rule E in the static release
step of production friction decks that gpufe had not computed before; three effects against the bound of plan item V6.

What: per design five v20_window reports (tag = <prefix>_<design>_<leg>): base = the deck up to the end of the insertion
      (t 2), state saved; from that state to t 3: c1, c2 = deck increments and tolerances (two runs), fine = half
      increments, tight = half increments and tolerances / 10.
      noise = c2 against c1; increment effect = fine against c1; tolerance effect = fine against tight; at the times
      they share in (2, 3]. Ratio = |slip difference| / (0.1 % x max(|slip|, 0.031 mm)), slip = mean cage node
      displacement minus mean C4 endplate node displacement (a vector).
Why:  on the development design p014 the three effects were 0.03, 0.03, 0.01 of the bound with rule E; this asks the
      same on designs not used in that development.
How:  a design counts when its five runs ended at their stop time. A run stopped by the solver ('not converged')
      fails the design. A run without an end record (the lane's time limit) or with another error (for example no
      device memory) leaves the design out of the count.
usage: python3 v06r_release_read.py <prefix> <design> [<design> ...]
"""
# preflight-env: /opt/tljh/user/bin/python3
import os, sys, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, '..', '..', 'results', 'gpufe_verify', 'v2')
U, REL, T0, T1, MIN_DESIGNS = 0.031, 0.001, 2.0, 3.0, 3
LEGS = ('base', 'c1', 'c2', 'fine', 'tight')


def load(tag):
    p = os.path.join(OUT, 'v20_window_%s.json' % tag)
    return json.load(open(p)) if os.path.exists(p) else None


def series(r):
    return {round(x['t'], 6): np.array(x['cage_mean']) - np.array(x['c4_mean']) for x in r['rows'] if 'cage_mean' in x}


def compare(a, b):
    ts = sorted(t for t in a if t in b and T0 + 1e-9 < t <= T1 + 1e-9)
    if not ts: return None
    d = [(float(np.linalg.norm(a[t] - b[t])), float(np.linalg.norm(a[t] - b[t]) / (REL * max(np.linalg.norm(b[t]), U))), t) for t in ts]
    w = max(d, key=lambda q: q[1])
    return dict(shared_times=len(ts), ratio=float('%.4g' % w[1]), diff_mm=float('%.3g' % w[0]), t_worst=w[2], slip_mm_at_end=float('%.4g' % np.linalg.norm(b[ts[-1]])))


def design(prefix, d):
    R = {k: load('%s_%s_%s' % (prefix, d, k)) for k in LEGS}; out = dict(runs={}, state=None, why=[])
    for k, r in R.items():
        if r is None: out['runs'][k] = None; continue
        rows = [x for x in r['rows'] if x['t'] > (T0 if k != 'base' else -1) + 1e-9]
        out['runs'][k] = dict(stop=str(r.get('stop'))[:160], t_end=r.get('t_end'), increments=len(rows), iterations=sum(x['iters'] for x in rows), cuts=sum(x['cuts'] for x in rows),
                              max_residual_N=float('%.3g' % max(x['res'] for x in rows)) if rows else None, cycle_acceptances=len(r.get('cycle_log') or []),
                              wall_s=round(r.get('wall_s') or 0), options=r.get('prov', {}).get('opts'), git=r.get('prov', {}).get('git'), resumed_from=r.get('resumed_from'))
    for k in LEGS:
        r = R[k]; end = T0 if k == 'base' else T1
        if r is None: out['why'].append('%s: no report' % k); out['state'] = out['state'] or 'not counted'
        elif str(r.get('stop')).startswith('stop_at') and (r.get('t_end') or 0) >= end - 1e-9: pass
        elif r.get('stop') is None or 'not converged' not in str(r.get('stop')): out['why'].append('%s: no end record or an error that is not a solver stop (%s), t_end %s' % (k, str(r.get('stop'))[:120], r.get('t_end'))); out['state'] = out['state'] or 'not counted'
        else: out['why'].append('%s: stopped by the solver: %s' % (k, str(r.get('stop'))[:160])); out['state'] = 'fail'
    if out['state']: return out
    S = {k: series(R[k]) for k in LEGS if k != 'base'}
    out['noise'] = compare(S['c2'], S['c1']); out['increment_effect'] = compare(S['fine'], S['c1']); out['tolerance_effect'] = compare(S['fine'], S['tight'])
    eff = [out[k]['ratio'] if out[k] else None for k in ('noise', 'increment_effect', 'tolerance_effect')]
    if any(e is None for e in eff): out['state'] = 'not counted'; out['why'].append('a pair shares no time')
    elif max(eff) > 1: out['state'] = 'fail'; out['why'].append('largest effect %.4g of the bound' % max(eff))
    else: out['state'] = 'pass'
    out['largest_effect'] = None if any(e is None for e in eff) else max(eff)
    return out


def main(prefix, designs):
    rep = dict(prefix=prefix, bound='0.1 % of max(|slip|, 0.031 mm)', min_designs=MIN_DESIGNS, designs={d: design(prefix, d) for d in designs})
    st = [v['state'] for v in rep['designs'].values()]; rep['counted'] = sum(s in ('pass', 'fail') for s in st); rep['failed'] = [d for d, v in rep['designs'].items() if v['state'] == 'fail']
    rep['not_counted'] = [d for d, v in rep['designs'].items() if v['state'] == 'not counted']
    rep['verdict'] = 'fail' if rep['failed'] else ('pass' if st.count('pass') >= MIN_DESIGNS else 'cannot be judged')
    return rep


if __name__ == '__main__':
    rep = main(sys.argv[1], sys.argv[2:]); path = os.path.join(OUT, 'v06r_release_read_%s.json' % sys.argv[1])
    json.dump(rep, open(path, 'w'), indent=1)
    for d, v in rep['designs'].items(): print(d, v['state'], {k: (v[k]['ratio'] if v.get(k) else None) for k in ('noise', 'increment_effect', 'tolerance_effect')}, v['why'])
    print('saved', os.path.relpath(path, HERE), 'counted', rep['counted'], 'VERDICT', rep['verdict'])
