"""Plan item V16: the friction difference between gpufe and FEBio is explained by the rule for the stick point (anchor).

Deck: the sliding deck of gate 1c (gate1c_friction.write): the top face is pressed (t 0-0.5), then dragged 0.3 mm (t 0.5-1) in 20
fixed increments. Same input file for every solver. Two pairs:
  R  FEBio 4 as shipped (every node takes a new stick point in every increment)  against  gpufe with that rule. The rule is put
     in by this program (contact.Pass.set_anchor is replaced for the run: every node takes its projection); no solver file changes.
  P  FEBio 4 with the stick-memory patch (the build of the production windows, BIOCAGE_STICK_MEMORY=1)  against  gpufe with
     friction_anchor='return_map'.
Read-out: q(t) = |Fx| / |Fz| of the top face in every increment of the drag (t > 0.5). Difference of a pair = largest
|q_gpufe(t) - q_FEBio(t)| / mu over those increments. Pass: <= 1 % (plan). The normal force is not compared (plan: item V10).

Legs of gpufe (opts of NewtonSolver; everything not named is the shipped default):
  reset        {} + the reset rule                         (pair R)
  reset2       {} + the reset rule + a second reset after the first line search of every increment (FEBio's code read that way;
               put in by this program around NewtonSolver._line_search_energy)                      (pair R)
  rmap         friction_anchor='return_map'                (pair P)
  shipped      {}  (reported against both FEBio builds; not a member of a pair)
The option auto_penalty_modulus='febio' changes nothing on this deck (axis-aligned hexahedra; development runs equal to 12 digits).

usage: v16_anchor_rule.py run <tag> mu=0.3 [press=0.04 drag=0.3 febio_only=1]   -> v2/v16_<tag>.json
       v16_anchor_rule.py read <prefix> <report tags ...>                       -> v2/v16_<prefix>_readout.json
"""
import os, sys, json, subprocess, shutil, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); G = os.path.dirname(HERE); ROOT = os.path.dirname(G)
sys.path.insert(0, G); sys.path.insert(0, HERE)
OUT = os.path.join(ROOT, 'results/gpufe_verify/v2'); TOL, T_DRAG = 0.01, 0.5                              # frozen in the registration
LEGS = dict(reset=(dict(), 1, 'prod'), reset2=(dict(), 2, 'prod'), rmap=(dict(friction_anchor='return_map'), 0, 'stickmem'), shipped=(dict(), 0, None))
FIRST = [False]


def reset_anchor(self, x):                                            # FEBio 4 without stick memory: a new stick point for every node at the start of an increment
    tri, L, q, nrm, d = self.project(x); self.anchor_tri, self.anchor_L, self.anchor_ok = tri, L, d < self.R; FIRST[0] = True


def second_reset(ls):
    """FEBio's second reset (read from its code, plan section 5): the stick points are taken again after the first line search of an increment."""
    def f(self, x, du, g):
        a, xn, gnew, r = ls(self, x, du, g)
        if FIRST[0]:
            for p in self.passes:
                if p.kind == 'sliding' and p.fric: reset_anchor(p, xn)
            FIRST[0] = False; gnew, r = self._gres(xn)
        return a, xn, gnew, r
    return f


def q_of(rows): return {r['t']: abs(r['F'][0]) / max(abs(r['F'][2]), 1e-300) for r in rows if r['t'] > T_DRAG + 1e-9}


def diff(qa, qb, mu):
    if not qa or set(qa) != set(qb): return None
    return float(max(abs(qa[t] - qb[t]) for t in qa) / mu)


def run(tag, mu, press=0.04, drag=0.3, febio_only=0):
    import gate1c_friction as g1c
    from paths import FEBIO, MKL
    from gate1_patch import read_log
    from prov import OLD
    d = os.path.join(OUT, 'runs', f'v16_{tag}'); os.makedirs(d, exist_ok=True); fp = os.path.join(d, 'case.feb'); top = g1c.write(fp, mu, drag=drag, press=press)
    rep = dict(params=dict(mu=mu, press=press, drag=drag), tol=TOL, febio={}, gpufe={}, febio_only=bool(febio_only)); Q = {}
    for name, binary, env in (('prod', FEBIO, {}), ('stickmem', os.path.join(OLD, 'third_party/FEBio/cbuild_fric/bin/febio4'), dict(BIOCAGE_STICK_MEMORY='1'))):
        dd = os.path.join(d, name); os.makedirs(dd, exist_ok=True); shutil.copy(fp, os.path.join(dd, 'case.feb')); e = dict(os.environ, LD_LIBRARY_PATH=MKL, OMP_NUM_THREADS='1', **env)
        if not env: e.pop('BIOCAGE_STICK_MEMORY', None)
        subprocess.run([binary, '-i', 'case.feb', '-silent'], cwd=dd, capture_output=True, env=e)
        ok = 'N O R M A L   T E R M I N A T I O N' in open(os.path.join(dd, 'case.log')).read(); fe = dict(normal_termination=ok)
        if ok:
            Rf = read_log(os.path.join(dd, 'react.txt')); rows = [dict(t=round(t, 6), F=v.sum(0).tolist()) for t, v in sorted(Rf.items())]; Q[name] = q_of(rows)
            fe.update(increments=len(rows), q=[Q[name][t] for t in sorted(Q[name])], q_end=rows[-1] and Q[name][max(Q[name])], Fz_end=rows[-1]['F'][2])
        rep['febio'][name] = fe
    if 'prod' in Q and 'stickmem' in Q: rep['febio']['builds_differ'] = diff(Q['prod'], Q['stickmem'], mu)
    for name, (o, reset, ref) in ({} if febio_only else LEGS).items():
        import feb, model as mdl, newton, contact
        d0 = contact.DELTA; keep = contact.Pass.set_anchor; keep_ls = newton.NewtonSolver._line_search_energy
        if reset: contact.Pass.set_anchor = reset_anchor
        if reset == 2: newton.NewtonSolver._line_search_energy = second_reset(keep_ls)
        try:
            s = newton.NewtonSolver(mdl.build(feb.read(fp)), dict(verbose=False, log_every=0, **o)); rows = []
            def cb(sol, row): rows.append(dict(t=round(sol.t, 6), F=sol.residual(sol.x).cpu().numpy()[top].sum(0).tolist(), iters=row['iters'], converged=bool(row['converged'])))
            s.run(on_increment=cb); q = q_of(rows)
            rep['gpufe'][name] = dict(converged=bool(all(r['converged'] for r in rows)) and abs(rows[-1]['t'] - 1) < 1e-9, increments=len(rows), iterations=int(sum(r['iters'] for r in rows)), q=[q[t] for t in sorted(q)], Fz_end=rows[-1]['F'][2],
                                      against=ref, diff=(diff(q, Q[ref], mu) if ref in Q else None), diff_prod=diff(q, Q.get('prod', {}), mu), diff_stickmem=diff(q, Q.get('stickmem', {}), mu))
        except Exception as e:
            rep['gpufe'][name] = dict(converged=False, error=type(e).__name__ + ': ' + str(e)[:300])
        finally:
            contact.DELTA = d0; contact.Pass.set_anchor = keep; newton.NewtonSolver._line_search_energy = keep_ls
    rep['verdict'] = {k: ('reported' if LEGS[k][2] is None else ('not computable' if (not v.get('converged')) or v.get('diff') is None else ('pass' if v['diff'] <= TOL else 'fail'))) for k, v in rep['gpufe'].items()}
    return rep


if __name__ == '__main__':
    from prov import provenance
    mode, tag = sys.argv[1], sys.argv[2]
    if mode == 'read':
        reps = {t: json.load(open(os.path.join(OUT, f'v16_{t}.json'))) for t in sys.argv[3:]}; legs = {}
        for k in LEGS:
            v = [r['verdict'].get(k, 'not computable') for r in reps.values()]; legs[k] = 'reported' if LEGS[k][2] is None else ('not computable' if 'not computable' in v else ('pass' if all(x == 'pass' for x in v) else 'fail'))
        res = dict(prov=provenance(), reports={t: dict(params=r['params'], verdict=r['verdict'], febio_builds_differ=r['febio'].get('builds_differ'),
                                                       diff={k: dict(against=v.get('against'), diff=v.get('diff'), diff_prod=v.get('diff_prod'), diff_stickmem=v.get('diff_stickmem')) for k, v in r['gpufe'].items()}) for t, r in reps.items()}, legs=legs)
        json.dump(res, open(os.path.join(OUT, f'v16_{tag}_readout.json'), 'w'), indent=1); print(json.dumps(res['legs'])); raise SystemExit(0)
    kw = {a.split('=')[0]: float(a.split('=')[1]) for a in sys.argv[3:]}
    rep = run(tag, **kw); rep['prov'] = provenance(); rep['legs'] = {k: dict(opts=v[0], reset_rule=v[1], against=v[2]) for k, v in LEGS.items()}
    json.dump(rep, open(os.path.join(OUT, f'v16_{tag}.json'), 'w'), indent=1)
    for k, v in rep['febio'].items(): print('febio', k, (dict(ok=v['normal_termination'], q=[round(x, 4) for x in v.get('q', [])]) if isinstance(v, dict) else v))
    for k, v in rep['gpufe'].items(): print(k, {q: ([round(x, 4) for x in w] if isinstance(w, list) else (round(w, 5) if isinstance(w, float) else w)) for q, w in v.items()})
    print('verdict', rep['verdict'])
