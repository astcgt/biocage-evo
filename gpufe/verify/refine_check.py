"""Check that a refinement comparison refines the whole path: the finer run must also refine the FIRST increment after
the start time, and every time of the coarser run must be a time of the finer run (so that the two can be compared).

Why: a comparison of halved increments that keeps the first increment cannot see an effect that is made in the first
     increment of a step (found 2026-12-23: 22 to 58 times the V6 bound in the release step).
usage: python3 refine_check.py <coarse report.json> <fine report.json> <start time> [factor, default 2]
       reports: v20_window_<tag>.json (list 'rows' with 't'). Exit 0 = refined, 1 = not refined (the reason is printed).
"""
# preflight-env: /opt/tljh/user/bin/python3
import sys, json


def check(coarse, fine, t0, factor=2.0):
    tc = [x['t'] for x in coarse if x['t'] > t0 + 1e-9]; tf = [x['t'] for x in fine if x['t'] > t0 + 1e-9]
    if not tc or not tf: return ['a report has no increment after the start time']
    bad = []; end = min(tc[-1], tf[-1]) + 1e-9
    if tf[0] - t0 > (tc[0] - t0) / factor * (1 + 1e-6): bad.append('first increment not refined: coarse %.6g, fine %.6g' % (tc[0] - t0, tf[0] - t0))
    miss = [t for t in tc if t <= end and not any(abs(t - u) < 1e-7 for u in tf)]
    if miss: bad.append('%d times of the coarse run are not times of the fine run (first: %.6g)' % (len(miss), miss[0]))
    return bad


if __name__ == '__main__':
    c, f = (json.load(open(p))['rows'] for p in sys.argv[1:3]); t0 = float(sys.argv[3]); k = float(sys.argv[4]) if len(sys.argv) > 4 else 2.0
    bad = check(c, f, t0, k); print('REFINED' if not bad else 'NOT REFINED: ' + '; '.join(bad)); raise SystemExit(1 if bad else 0)
