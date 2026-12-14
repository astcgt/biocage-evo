"""Plan item V12: a block held in stick under a constant tangential force must not drift, whatever the number of increments.

Deck: the verifier's block deck (work/agents/verifier/v07_stick_creep.py, write): an upper block (E_up) on a clamped lower block,
sliding-elastic contact, mu 0.3, automatic penalty; a rigid plate on top carries the normal force Fn and the tangential force
T = ratio * mu * Fn (force control; static steps, n increments). Two load histories:
  hold   t 0-0.4 press, 0.4-0.5 T ramps on, 0.5-1 constant.     drift   = x(1.0) - x(0.5)
  cycle  T on at 0.5, 0.7, 0.9 and off at 0.6, 0.8; 0.9-1 hold.  ratchet = x(0.9) - x(0.5), hold = x(1.0) - x(0.9)
x = displacement of the plate along the force. Exact answer for stick: no drift, no ratchet, and x does not depend on n.
A leg passes if every run converges to t 1, every |drift|, |ratchet|, |hold| is <= 0.01 mm (plan, NUM-13) and, for each (E_up, ratio),
x(1.0) of the hold history differs between the increment counts by <= 0.01 mm. FEBio 4 runs the same decks; its numbers are facts
and do not enter the verdict (FEBio without the stick-memory option takes a new anchor in every increment: v17h).

Legs of gpufe (opts of NewtonSolver; everything not named is the shipped default):
  shipped   {}                                      rounding 0.005 mm (static steps), absolute floor 0.05 N
  narrow    res_abs='deck', contact_delta=1e-5      FEBio's own floor, rounding of the dynamic production steps
  rmap, rmap_narrow: the same two with friction_anchor='return_map' (a node that slipped keeps the stretch of the friction limit)

usage: v12_stick_hold.py run <tag> E=10 ratio=0.9 [Fn=4 febio_only=1]   (runs n = 10, 20, 40, both histories) -> v2/v12_<tag>.json
       v12_stick_hold.py read <prefix> <report tags ...>                                                  -> v2/v12_<prefix>_readout.json
"""
import os, sys, json, importlib.util, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); G = os.path.dirname(HERE); ROOT = os.path.dirname(G)
sys.path.insert(0, G); sys.path.insert(0, HERE)
OUT = os.path.join(ROOT, 'results/gpufe_verify/v2'); TOL, NS = 0.01, (10, 20, 40)                    # frozen in the registration
LEGS = dict(shipped=dict(), narrow=dict(res_abs='deck', contact_delta=1e-5), rmap=dict(friction_anchor='return_map'),
            rmap_narrow=dict(res_abs='deck', contact_delta=1e-5, friction_anchor='return_map'))
CYCLE = '<point>0,0</point><point>0.4,0</point><point>0.5,1</point><point>0.6,0</point><point>0.7,1</point><point>0.8,0</point><point>0.9,1</point><point>1,1</point>'
HOLD = '<point>0,0</point><point>0.4,0</point><point>0.5,1</point><point>1,1</point>'


def numbers(xt, hist):
    at = lambda t: next((x for tt, x in xt if abs(tt - t) < 1e-6), None)
    if any(at(t) is None for t in (0.5, 0.9, 1.0)): return dict(complete=False)
    return dict(complete=True, x_end=at(1.0), **(dict(drift=at(1.0) - at(0.5)) if hist == 'hold' else dict(ratchet=at(0.9) - at(0.5), hold=at(1.0) - at(0.9))))


def run(tag, E, ratio, Fn=4.0, febio_only=0):
    sp = importlib.util.spec_from_file_location('v07', os.path.join(ROOT, 'work/agents/verifier/v07_stick_creep.py')); v = importlib.util.module_from_spec(sp); sp.loader.exec_module(v)
    v.RATIO, v.FN = ratio, Fn; rep = dict(params=dict(E_up=E, ratio=ratio, Fn=Fn, mu=v.MU), tol=TOL, febio_only=bool(febio_only), runs=[])
    for hist in ('hold', 'cycle'):
        for n in NS:
            d = os.path.join(OUT, 'runs', f'v12_{tag}', f'{hist}_n{n}'); os.makedirs(d, exist_ok=True); fp = os.path.join(d, 'case.feb'); v.write(fp, E, n)
            if hist == 'cycle':
                s = open(fp).read(); assert s.count(HOLD) == 1; open(fp, 'w').write(s.replace(HOLD, CYCLE))
            ok, R = v.febio(d); row = dict(history=hist, n=n, febio=dict(normal_termination=ok, **numbers(sorted((t, r[0]) for t, r in R.items()), hist)), gpufe={})
            for name, o in ({} if febio_only else LEGS).items():
                import feb, model as mdl, newton, contact
                d0 = contact.DELTA
                try:
                    s = newton.NewtonSolver(mdl.build(feb.read(fp)), dict(verbose=False, log_every=0, **o)); rows = []
                    def cb(sol, r_): rows.append((round(sol.t, 6), float(r_['rigid'][3]['x'][0]), bool(r_['converged']), int(r_['iters']), float(np.mean([p.stick.float().mean().item() for p in sol.passes]))))
                    s.run(on_increment=cb)
                    row['gpufe'][name] = dict(converged=bool(all(r_[2] for r_ in rows)) and abs(rows[-1][0] - 1) < 1e-9, increments=len(rows), iterations=sum(r_[3] for r_ in rows), stick_at_end=rows[-1][4],
                                              **numbers([(r_[0], r_[1]) for r_ in rows], hist))
                except Exception as e:
                    row['gpufe'][name] = dict(converged=False, error=type(e).__name__ + ': ' + str(e)[:300])
                finally:
                    contact.DELTA = d0
            rep['runs'].append(row)
    def judge(get):
        rs = [get(r) for r in rep['runs']]
        if any((not q.get('complete')) or (not q.get('converged', q.get('normal_termination'))) for q in rs): return dict(verdict='not computable')
        worst = max(abs(q[k]) for q in rs for k in ('drift', 'ratchet', 'hold') if k in q); xs = [q['x_end'] for q, r in zip(rs, rep['runs']) if r['history'] == 'hold']; spread = max(xs) - min(xs)
        return dict(verdict='pass' if worst <= TOL and spread <= TOL else 'fail', worst=float(worst), spread_over_n=float(spread))
    rep['summary'] = dict(febio=judge(lambda r: r['febio']), **({} if febio_only else {k: judge(lambda r, k=k: r['gpufe'][k]) for k in LEGS}))
    return rep


if __name__ == '__main__':
    from prov import provenance
    mode, tag = sys.argv[1], sys.argv[2]
    if mode == 'read':
        reps = {t: json.load(open(os.path.join(OUT, f'v12_{t}.json'))) for t in sys.argv[3:]}; legs = {}
        for k in LEGS:
            vv = [r['summary'].get(k, {}).get('verdict', 'not computable') for r in reps.values()]; legs[k] = 'not computable' if 'not computable' in vv else ('pass' if all(x == 'pass' for x in vv) else 'fail')
        res = dict(prov=provenance(), reports={t: dict(params=r['params'], summary=r['summary']) for t, r in reps.items()}, legs=legs)
        json.dump(res, open(os.path.join(OUT, f'v12_{tag}_readout.json'), 'w'), indent=1); print(json.dumps(res['legs'])); raise SystemExit(0)
    kw = {a.split('=')[0]: float(a.split('=')[1]) for a in sys.argv[3:]}
    rep = run(tag, **kw); rep['prov'] = provenance(); rep['legs'] = LEGS
    json.dump(rep, open(os.path.join(OUT, f'v12_{tag}.json'), 'w'), indent=1)
    for r in rep['runs']:
        f = lambda q: ' '.join(f"{k} {q[k]:+.5f}" for k in ('x_end', 'drift', 'ratchet', 'hold') if k in q) + (f" conv {q.get('converged', q.get('normal_termination'))}" if 'error' not in q else ' ' + q['error'][:90])
        print(f"{r['history']:5s} n {r['n']:2d} | FEBio {f(r['febio'])} | " + ' | '.join(f"{k} {f(q)}" for k, q in r['gpufe'].items()))
    print('summary', json.dumps(rep['summary']))
