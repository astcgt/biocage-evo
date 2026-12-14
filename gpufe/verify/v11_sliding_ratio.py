"""Plan item V11: while a block slides, tangential / normal force = friction coefficient (Newton solver, node rule).

Deck: the two-block deck of gate 1c (gate1c_friction.write: lower block clamped, upper block pressed down by `press` until t 0.5
and then dragged along x by `drag` until t 1; sliding-elastic, automatic penalty, one pass, static steps). FEBio 4 and gpufe on
the same input. Number: err = max over the increments with t >= 0.85 of |Fx / Fz - mu| / mu, Fx and Fz = reaction of the
prescribed top face. Threshold 0.02 (plan). The reference is Coulomb's law, not FEBio: FEBio's own err is written to the report as a
fact and does not enter the verdict of gpufe (FEBio 4 reads up to 15 % below mu on some of these decks; likely cause, not tested:
without the stick-memory option it takes a new anchor in every time step, and the slip of one step is then too small to reach
the friction limit). A leg passes if it converges to t 1, every
contact node slides in every judged increment (so the judged state is sliding) and err <= 0.02.

Legs of gpufe (opts of NewtonSolver; everything not named is the shipped default; friction exists only in the node rule):
  shipped   {}                                      rounding 0.005 mm (static steps), absolute floor 0.05 N
  narrow    res_abs='deck', contact_delta=1e-5      FEBio's own floor, rounding of the dynamic production steps

usage: v11_sliding_ratio.py run <tag> mu=0.3 [press=0.02 drag=0.3 febio_only=1]   -> results/gpufe_verify/v2/v11_<tag>.json
       v11_sliding_ratio.py read <prefix> <report tags ...>                       -> results/gpufe_verify/v2/v11_<prefix>_readout.json
"""
import os, sys, json, subprocess, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); G = os.path.dirname(HERE); ROOT = os.path.dirname(G)
sys.path.insert(0, G); sys.path.insert(0, HERE)
OUT = os.path.join(ROOT, 'results/gpufe_verify/v2'); TOL, T_SLIDE = 0.02, 0.85                       # frozen in the registration
LEGS = dict(shipped=dict(), narrow=dict(res_abs='deck', contact_delta=1e-5))


def ratio_err(rows, mu):
    sl = [r for r in rows if r['t'] >= T_SLIDE - 1e-9]
    return float(max(abs(abs(r['F'][0]) / max(abs(r['F'][2]), 1e-12) - mu) / mu for r in sl)) if sl else None


def run(tag, mu, press=0.02, drag=0.3, febio_only=0):
    import gate1c_friction as g1c
    from paths import FEBIO, MKL
    from gate1_patch import read_log
    d = os.path.join(OUT, 'runs', f'v11_{tag}'); os.makedirs(d, exist_ok=True); fp = os.path.join(d, 'case.feb'); top = g1c.write(fp, mu, drag=drag, press=press)
    subprocess.run([FEBIO, '-i', 'case.feb', '-silent'], cwd=d, capture_output=True, env=dict(os.environ, LD_LIBRARY_PATH=MKL, OMP_NUM_THREADS='1'))
    ok = 'N O R M A L   T E R M I N A T I O N' in open(os.path.join(d, 'case.log')).read(); fe = dict(normal_termination=ok)
    if ok:
        Rf = read_log(os.path.join(d, 'react.txt')); rows = [dict(t=t, F=v.sum(0).tolist()) for t, v in sorted(Rf.items())]
        fe.update(t_end=rows[-1]['t'], err=ratio_err(rows, mu), Fz_end=rows[-1]['F'][2], increments=len(rows))
    rep = dict(params=dict(mu=mu, press=press, drag=drag), tol=TOL, t_slide=T_SLIDE, febio=fe, gpufe={}, febio_only=bool(febio_only))
    for name, o in ({} if febio_only else LEGS).items():
        import feb, model as mdl, newton, contact
        d0 = contact.DELTA
        try:
            s = newton.NewtonSolver(mdl.build(feb.read(fp)), dict(verbose=False, log_every=0, **o)); rows = []
            def cb(sol, row):
                r = sol.residual(sol.x).cpu().numpy()[top].sum(0)
                rows.append(dict(t=round(sol.t, 6), F=r.tolist(), iters=row['iters'], converged=bool(row['converged']), stick=float(np.mean([p.stick.float().mean().item() for p in sol.passes]))))
            s.run(on_increment=cb)
            rep['gpufe'][name] = dict(converged=bool(all(r['converged'] for r in rows)) and abs(rows[-1]['t'] - 1) < 1e-9, t_end=rows[-1]['t'], increments=len(rows), iterations=int(sum(r['iters'] for r in rows)),
                                      err=ratio_err(rows, mu), Fz_end=rows[-1]['F'][2], stick_max_sliding=float(max(r['stick'] for r in rows if r['t'] >= T_SLIDE - 1e-9)), Fz_vs_febio=(rows[-1]['F'][2] / fe['Fz_end'] - 1) if ok else None)
        except Exception as e:
            rep['gpufe'][name] = dict(converged=False, error=type(e).__name__ + ': ' + str(e)[:300])
        finally:
            contact.DELTA = d0
    rep['verdict'] = dict(febio=('pass' if ok and abs(fe.get('t_end', 0) - 1) < 1e-6 and fe['err'] <= TOL else 'fail'),
                          **{k: ('not computable' if not v.get('converged') else ('pass' if v['err'] <= TOL and v['stick_max_sliding'] == 0 else 'fail')) for k, v in rep['gpufe'].items()})
    return rep


if __name__ == '__main__':
    from prov import provenance
    mode, tag = sys.argv[1], sys.argv[2]
    if mode == 'read':
        reps = {t: json.load(open(os.path.join(OUT, f'v11_{t}.json'))) for t in sys.argv[3:]}; legs = {}
        for k in LEGS:
            v = [r['verdict'].get(k, 'not computable') for r in reps.values()]; legs[k] = 'not computable' if 'not computable' in v else ('pass' if all(x == 'pass' for x in v) else 'fail')
        res = dict(prov=provenance(), reports={t: dict(params=r['params'], verdict=r['verdict'], febio_err=r['febio'].get('err'), err={k: v.get('err') for k, v in r['gpufe'].items()}) for t, r in reps.items()}, legs=legs)
        json.dump(res, open(os.path.join(OUT, f'v11_{tag}_readout.json'), 'w'), indent=1); print(json.dumps(res['legs'])); raise SystemExit(0)
    kw = {a.split('=')[0]: float(a.split('=')[1]) for a in sys.argv[3:]}
    rep = run(tag, **kw); rep['prov'] = provenance(); rep['legs'] = LEGS
    json.dump(rep, open(os.path.join(OUT, f'v11_{tag}.json'), 'w'), indent=1)
    print('febio', {k: (round(v, 5) if isinstance(v, float) else v) for k, v in rep['febio'].items()})
    for k, v in rep['gpufe'].items(): print(k, {q: (round(w, 5) if isinstance(w, float) else w) for q, w in v.items()})
    print('verdict', rep['verdict'])
