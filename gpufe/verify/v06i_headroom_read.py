"""Read-out of the registration GPUFE_HEADROOM (results/gpufe_verify/v2/GPUFE_HEADROOM_PREREGISTRATION.md): how many
Newton iterations a better first iterate of an increment can save with stop rule E.

What: reads the reports of v06e_stall_probe.py mode=headroom (stall_probe_<tag>.json; older reports carry the prefix
      v06e_). For every converged increment the probe solved the increment again from the same start state with another
      first iterate: exact = the accepted state itself, a099 / a09 / a05 = start + 99 % / 90 % / 50 % of the accepted
      increment, extrap = linear extrapolation of the last two accepted states. The probe gives a variant at most the
      iterations of the baseline; a variant that does not converge inside that limit is counted with the baseline's
      iterations (its cost is at least that), so a saving is never below 1 and is an upper limit.
      saving(variant) = sum of the baseline iterations / sum of the counted iterations of the variant, over the
      increments that carry the variant. Baseline attempts that failed and were cut are not in the sums; they are listed.
Why:  the PI's idea of a learned first guess (platform pending item 81): an upper limit of what a perfect guess saves.
How:  verdict on the first dynamic step from two repeats of the same run (repeats of this step differ in iterations):
      'pass' = saving(exact) >= 2 in both (a bounded trial of a predictor is worth proposing), 'fail' = below 2 in both,
      'cannot be judged' = a report is missing or did not finish, fewer than MIN_INC increments count, or the two
      repeats fall on different sides of 2.
usage: python3 v06i_headroom_read.py <prefix> <window tag A> <window tag B> <release tag>
"""
# preflight-env: /opt/tljh/user/bin/python3
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, '..', '..', 'results', 'gpufe_verify', 'v2')
VARIANTS = ('exact', 'a099', 'a09', 'a05', 'extrap'); MIN_SAVING = 2.0; MIN_INC = 5


def part(tag, out=None):
    out = out or OUT
    p = next((q for q in (os.path.join(out, n % tag) for n in ('stall_probe_%s.json', 'v06e_stall_probe_%s.json')) if os.path.exists(q)), None)
    if p is None: return dict(state='no report')
    r = json.load(open(p)); inc = r.get('increments') or []
    failed = [a for a in (r.get('attempts') or []) if not a.get('converged')]
    o = dict(file=os.path.basename(p), stop=str(r.get('stop')), increments=len(inc), t_first=inc[0]['t'] if inc else None, t_last=inc[-1]['t'] if inc else None,
             baseline_iterations=sum(x['base']['iters'] for x in inc), baseline_max_residual_N=max((x['base']['res'] for x in inc), default=None),
             baseline_failed_attempts=len(failed), baseline_failed_iterations=sum(a.get('iters') or 0 for a in failed),
             wall_s=r.get('wall_s'), options=r.get('options'), saving={}, counted={}, not_converged={}, end_diff_max_mm={})
    for v in VARIANTS:
        has = [x for x in inc if v in (x.get('variants') or {})]
        ok = [x for x in has if x['variants'][v].get('converged')]
        o['counted'][v] = len(has); o['not_converged'][v] = len(has) - len(ok)
        b = sum(x['base']['iters'] for x in has)
        q = sum(x['variants'][v]['iters'] if x['variants'][v].get('converged') else x['base']['iters'] for x in has)
        o['saving'][v] = float('%.4g' % (b / q)) if q else None
        o['end_diff_max_mm'][v] = max((x['variants'][v].get('end_diff_max') or 0 for x in ok), default=None)
    o['per_increment'] = [dict(t=round(x['t'], 5), base=x['base']['iters'], base_res=float('%.3g' % x['base']['res']),
                               **{v: (x['variants'][v]['iters'] if x['variants'][v].get('converged') else None) for v in VARIANTS if v in (x.get('variants') or {})}) for x in inc]
    o['state'] = 'ok' if o['stop'].startswith('finished') else 'did not finish'
    return o


def main(wa, wb, rel, out=None):
    rep = dict(min_saving=MIN_SAVING, min_increments=MIN_INC, window_a=part(wa, out), window_b=part(wb, out), release=part(rel, out), why=[])
    side = []
    for k in ('window_a', 'window_b'):
        w = rep[k]
        if w['state'] != 'ok': rep['why'].append('%s report: %s' % (k, w['state']))
        elif w['counted']['exact'] < MIN_INC or w['saving']['exact'] is None: rep['why'].append('%s: only %d increments count' % (k, w['counted']['exact']))
        else: side.append(w['saving']['exact'] >= MIN_SAVING)
    if rep['why']: rep['verdict'] = 'cannot be judged'
    elif side[0] != side[1]: rep['verdict'] = 'cannot be judged'; rep['why'].append('the two repeats fall on different sides of %g' % MIN_SAVING)
    else: rep['verdict'] = 'pass' if side[0] else 'fail'
    return rep


if __name__ == '__main__':
    rep = main(*sys.argv[2:5]); path = os.path.join(OUT, 'v06i_headroom_read_%s.json' % sys.argv[1])
    json.dump(rep, open(path, 'w'), indent=1)
    for k in ('window_a', 'window_b', 'release'):
        print(k, {q: rep[k].get(q) for q in ('state', 'increments', 'baseline_iterations', 'baseline_failed_attempts', 'saving', 'counted', 'not_converged')})
    print('saved', os.path.relpath(path, HERE), 'VERDICT', rep['verdict'], rep['why'])
