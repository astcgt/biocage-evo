"""Development check (no verdict): on a FLAT master surface, does friction_anchor='return_map_law' give the answer of
friction_anchor='return_map'?

What: the block decks of plan item V12 (v12_stick_hold.py: hold and cycle histories, n = 10, 20, 40 increments), gpufe only.
      Legs: shipped, rmap, law (= return_map_law), and the 'narrow' form of rmap and law. For every deck: the plate
      displacement x(t) of each leg, the largest |x_law - x_rmap| over the increments, and the V12 numbers (drift, ratchet,
      hold, spread over n; threshold 0.01 mm) per leg.
Why:  'return_map_law' places the anchor with the normal of the force law. On a flat master the two normals are equal,
      so the rule should repeat 'return_map'; nodes at the edge of the master could differ (plane point, not the clamped
      closest point). The legs shipped and rmap are also compared with the registered V12 reports (same code path as before
      the option was added: the numbers must repeat).
How:  no FEBio run. usage: v12b_law_flat.py <tag> E=10 ratio=0.9 Fn=6 [ref=<registered report tag>]
"""
import os, sys, json, importlib.util, numpy as np
if __name__ != '__main__': raise SystemExit(0)
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import v12_stick_hold as v12
from prov import provenance
import feb, model as mdl, newton, contact
LEGS = dict(shipped=dict(), rmap=dict(friction_anchor='return_map'), law=dict(friction_anchor='return_map_law'),
            rmap_narrow=dict(res_abs='deck', contact_delta=1e-5, friction_anchor='return_map'),
            law_narrow=dict(res_abs='deck', contact_delta=1e-5, friction_anchor='return_map_law'))
tag = sys.argv[1]; kw = dict(a.split('=') for a in sys.argv[2:]); ref = kw.pop('ref', None); E, ratio, Fn = float(kw['E']), float(kw['ratio']), float(kw.get('Fn', 4.0))
sp = importlib.util.spec_from_file_location('v07', os.path.join(v12.ROOT, 'work/agents/verifier/v07_stick_creep.py')); v = importlib.util.module_from_spec(sp); sp.loader.exec_module(v)
v.RATIO, v.FN = ratio, Fn; rep = dict(prov=provenance(), params=dict(E_up=E, ratio=ratio, Fn=Fn, mu=v.MU), tol=v12.TOL, legs=LEGS, runs=[])
R0 = json.load(open(os.path.join(v12.OUT, f'v12_{ref}.json'))) if ref else None
for hist in ('hold', 'cycle'):
    for n in v12.NS:
        d = os.path.join(v12.OUT, 'runs', f'v12b_{tag}', f'{hist}_n{n}'); os.makedirs(d, exist_ok=True); fp = os.path.join(d, 'case.feb'); v.write(fp, E, n)
        if hist == 'cycle':
            s = open(fp).read(); assert s.count(v12.HOLD) == 1; open(fp, 'w').write(s.replace(v12.HOLD, v12.CYCLE))
        row = dict(history=hist, n=n, gpufe={}); xs = {}
        for name, o in LEGS.items():
            d0 = contact.DELTA
            try:
                s = newton.NewtonSolver(mdl.build(feb.read(fp)), dict(verbose=False, log_every=0, **o)); rows = []
                def cb(sol, r_): rows.append((round(sol.t, 6), float(r_['rigid'][3]['x'][0]), bool(r_['converged']), int(r_['iters'])))
                s.run(on_increment=cb); xs[name] = rows
                row['gpufe'][name] = dict(converged=bool(all(r_[2] for r_ in rows)) and abs(rows[-1][0] - 1) < 1e-9, increments=len(rows), iterations=sum(r_[3] for r_ in rows),
                                          **v12.numbers([(r_[0], r_[1]) for r_ in rows], hist))
            except Exception as e:
                row['gpufe'][name] = dict(converged=False, error=type(e).__name__ + ': ' + str(e)[:300])
            finally:
                contact.DELTA = d0
        for a, b in (('law', 'rmap'), ('law_narrow', 'rmap_narrow')):
            if a in xs and b in xs and len(xs[a]) == len(xs[b]):
                row[f'max_abs_x_{a}_minus_{b}'] = float(max(abs(p[1] - q[1]) for p, q in zip(xs[a], xs[b])))
        if R0:
            r0 = next(r for r in R0['runs'] if r['history'] == hist and r['n'] == n)
            for k in ('shipped', 'rmap', 'rmap_narrow'):
                q0, q1 = r0['gpufe'].get(k, {}), row['gpufe'][k]
                if 'x_end' in q0 and 'x_end' in q1: row[f'repeat_{k}'] = dict(x_end_diff=float(abs(q0['x_end'] - q1['x_end'])), iterations=(q0.get('iterations'), q1.get('iterations')))
        rep['runs'].append(row)
        print(hist, n, json.dumps({k: (row[k] if not isinstance(row[k], dict) else row[k]) for k in row if k.startswith(('max_abs', 'repeat'))}), flush=True)
def judge(k):
    rs = [r['gpufe'][k] for r in rep['runs']]
    if any((not q.get('complete')) or (not q.get('converged')) for q in rs): return dict(verdict='not computable')
    worst = max(abs(q[kk]) for q in rs for kk in ('drift', 'ratchet', 'hold') if kk in q); x = [q['x_end'] for q, r in zip(rs, rep['runs']) if r['history'] == 'hold']
    return dict(numbers_meet_v12_threshold=bool(worst <= v12.TOL and max(x) - min(x) <= v12.TOL), worst=float(worst), spread_over_n=float(max(x) - min(x)))
rep['summary'] = {k: judge(k) for k in LEGS}; rep['note'] = 'development, no verdict'
json.dump(rep, open(os.path.join(v12.OUT, f'v12b_{tag}.json'), 'w'), indent=1); print('summary', json.dumps(rep['summary']))
