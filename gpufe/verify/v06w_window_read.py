"""V6W read-out (registered: results/gpufe_verify/v2/GPUFE_V6W_PREREGISTRATION.md): in the two dynamic steps of one
production friction deck, started from one saved state, on listed increments and with the option deterministic on,
does the tolerance ladder of stop rule E close, and how large are the other effects (run-to-run difference with and
without the deterministic option, the 0.05 N floor, the increment size)?

What: compares the slip (mean cage node displacement minus mean C4 endplate node displacement, a vector) of
      v20_window reports at the listed times they share. Ratio = |slip difference| / (0.1 % x max(|slip|, 0.031 mm)),
      the bound of plan item V6. Ranges: 'whole' = every listed time after the start state, 'window' = from the
      start of the first load window of the deck's schedule.
Why:  the earlier ladders mixed three things (run-to-run differences, increments changed by a cut, the tolerance).
How:  a pair is read up to the last listed time before the first cut of either run ('clean' range): up to there the
      two runs used the same increments. The verdict is on the pair tol/10 against tol/100.
Legs (tag = <prefix>_<leg>): d1 = rule E, deck tolerances, deterministic; g = the same, stopped at t 3.15 (the gate:
      a deterministic run repeats); t10, t100 = as d1 with tolerances / 10, / 100; n1, n2 = as d1 without deterministic;
      fn = as n1 with the shipped 0.05 N floor; hn = as n1 on half increments (after the first one).
usage: python3 v06w_window_read.py <prefix>
"""
# preflight-env: /opt/tljh/user/bin/python3
import os, sys, json, collections, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, '..', '..', 'results', 'gpufe_verify', 'v2')
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
U, REL, GATE = 0.031, 0.001, 0.01
LEGS = ('d1', 'g', 't10', 't100', 'n1', 'n2', 'fn', 'hn'); NEED = ('d1', 'g', 't10', 't100'); T_GATE = 3.15


def load(tag):
    p = os.path.join(OUT, 'v20_window_%s.json' % tag)
    return json.load(open(p)) if os.path.exists(p) else None


def facts(r, grid):
    rows = r['rows']; on = [round(x['t'], 9) in grid for x in rows]
    bad = [x['t'] for x, g in zip(rows, on) if x['cuts'] or not g]
    clean = max([x['t'] for x in rows if x['t'] < min(bad) - 1e-9], default=None) if bad else (rows[-1]['t'] if rows else None)
    return dict(stop=str(r.get('stop')), t_end=r.get('t_end'), increments=len(rows), iterations=sum(x['iters'] for x in rows),
                cuts=sum(x['cuts'] for x in rows), first_cut_t=min(bad) if bad else None, clean_to=clean,
                max_residual_N=float('%.3g' % max(x['res'] for x in rows)) if rows else None,
                accepted_by=dict(collections.Counter(str(x.get('conv_by')) for x in rows)), cycle_acceptances=len(r.get('cycle_log') or []),
                wall_s=round(r.get('wall_s') or 0), options=r.get('prov', {}).get('opts'), git=r.get('prov', {}).get('git'), gpu=r.get('prov', {}).get('gpu'))


def series(r):
    return {round(x['t'], 9): np.array(x['cage_mean']) - np.array(x['c4_mean']) for x in r['rows'] if 'cage_mean' in x}


def compare(a, b, fa, fb, grid, tw, t_last):
    """a against b (b = reference of the bound) at the listed times both hold, up to the clean range of both"""
    lim = min(fa['clean_to'] or -1, fb['clean_to'] or -1, t_last); out = dict(read_to=lim, fully_read=bool(lim >= t_last - 1e-9))
    for name, lo in (('whole', -1.0), ('window', tw)):
        ts = sorted(t for t in a if t in b and t in grid and lo - 1e-9 <= t <= lim + 1e-9)
        if not ts: out[name] = None; continue
        d = [(float(np.linalg.norm(a[t] - b[t])), float(np.linalg.norm(a[t] - b[t]) / (REL * max(np.linalg.norm(b[t]), U))), t) for t in ts]
        w = max(d, key=lambda q: q[1])
        out[name] = dict(times=len(ts), ratio=float('%.4g' % w[1]), diff_mm=float('%.3g' % w[0]), t_worst=w[2], ratio_at_last=float('%.4g' % d[-1][1]), t_last=d[-1][2])
    return out


def worst(c):
    v = [c[k]['ratio'] for k in ('whole', 'window') if c and c.get(k)]
    return max(v) if v else None


def main(prefix):
    R = {k: load('%s_%s' % (prefix, k)) for k in LEGS}; have = {k: r for k, r in R.items() if r is not None and r.get('rows')}
    rep = dict(prefix=prefix, bound='0.1 % of max(|slip|, 0.031 mm)', gate_repeat=GATE, legs={}, pairs={}, why=[])
    if 'd1' not in have:
        rep['verdict'] = 'cannot be judged'; rep['why'].append('leg d1 has no report'); return rep
    case = have['d1']['case']; sched = json.load(open(os.path.join(os.path.dirname(ROOT), os.path.dirname(case), 'physio_schedule.json')))
    tw = min(w['t0'] for w in sched['windows']); tp = have['d1']['prov']['opts'].get('time_points') or []
    t0 = min(x['t'] for x in have['d1']['rows']); t_last = 4.0 if not tp else max(max(tp), max(x['t'] for x in have['d1']['rows']))
    grids = {}
    for k, r in have.items():
        g = set(round(float(q), 9) for q in (r['prov']['opts'].get('time_points') or [])); g |= {round(tw, 9), round(t_last, 9)}; grids[k] = g
        rep['legs'][k] = facts(r, g)
    S = {k: series(r) for k, r in have.items()}; g1 = grids['d1']
    def pair(a, b, to=None):
        if a in have and b in have: rep['pairs'][a + '_vs_' + b] = compare(S[a], S[b], rep['legs'][a], rep['legs'][b], g1, tw, to or t_last)
        return rep['pairs'].get(a + '_vs_' + b)
    pr = pair('g', 'd1', T_GATE); pt1 = pair('d1', 't10'); pt2 = pair('t10', 't100'); pair('n1', 'n2'); pair('n1', 'd1'); pair('fn', 'n1'); pair('hn', 'n1')
    rep['first_window_t'] = tw; rep['start_t_first_row'] = t0; rep['t_last'] = t_last
    for k in NEED:
        if k not in have: rep['why'].append('leg %s has no report' % k)
        elif not str(have[k].get('stop')).startswith('stop_at' if k == 'g' else 'finished'): rep['why'].append('leg %s did not finish: %s' % (k, str(have[k].get('stop'))[:120]))
    if rep['why']: rep['verdict'] = 'cannot be judged'; return rep
    if not pr['fully_read'] or worst(pr) is None or worst(pr) > GATE:
        rep['verdict'] = 'cannot be judged'; rep['why'].append('gate: two deterministic runs with the same settings differ by %s of the bound up to t %g (limit %g) or were cut there' % (worst(pr), T_GATE, GATE)); return rep
    w2 = worst(pt2)
    if w2 is None: rep['verdict'] = 'cannot be judged'; rep['why'].append('pair t10 / t100 has no shared clean time')
    elif w2 > 1: rep['verdict'] = 'fail'; rep['why'].append('tol/10 against tol/100 on equal increments: %.4g of the bound' % w2)
    elif not pt2['fully_read']: rep['verdict'] = 'cannot be judged'; rep['why'].append('pair t10 / t100 within the bound, but read only to t %s (a cut)' % pt2['read_to'])
    else: rep['verdict'] = 'pass'
    w1 = worst(pt1)
    rep['reading'] = dict(ladder_last_two=w2, deck_against_tol10=w1, deck_tolerances_within_bound=(None if w1 is None else bool(w1 <= 1 and pt1['fully_read'])))
    return rep


if __name__ == '__main__':
    rep = main(sys.argv[1]); path = os.path.join(OUT, 'v06w_window_read_%s.json' % sys.argv[1])
    json.dump(rep, open(path, 'w'), indent=1)
    print(json.dumps({k: v for k, v in rep.items() if k != 'legs'}, indent=1)); print('saved', os.path.relpath(path, HERE), 'VERDICT', rep['verdict'])
