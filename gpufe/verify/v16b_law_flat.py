"""Development check (no verdict): the sliding decks of plan item V16 with friction_anchor='return_map_law'.

What: for a registered V16 report (v16_<ref>.json: its deck parameters and FEBio's numbers are taken from it, no FEBio run here)
      the deck is written again and gpufe runs the legs rmap (friction_anchor='return_map', must repeat the registered leg) and
      law (friction_anchor='return_map_law'). Read-out as V16: q(t) = |Fx| / |Fz| of the top face in the drag; difference =
      largest |q_a(t) - q_b(t)| / mu. Reported: law against rmap, law against FEBio with stick memory (the pair P of V16,
      threshold 1 %), and rmap against the registered rmap leg.
Why:  the new anchor rule must not change the answer on a flat master surface.
usage: v16b_law_flat.py <tag> ref=<registered report tag>
"""
import os, sys, json
if __name__ != '__main__': raise SystemExit(0)
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import v16_anchor_rule as v16
from prov import provenance
import gate1c_friction as g1c
import feb, model as mdl, newton, contact
tag = sys.argv[1]; ref = dict(a.split('=') for a in sys.argv[2:])['ref']; R0 = json.load(open(os.path.join(v16.OUT, f'v16_{ref}.json'))); P = R0['params']; mu = P['mu']
d = os.path.join(v16.OUT, 'runs', f'v16b_{tag}'); os.makedirs(d, exist_ok=True); fp = os.path.join(d, 'case.feb'); top = g1c.write(fp, mu, drag=P['drag'], press=P['press'])
rep = dict(prov=provenance(), params=P, ref=ref, tol=v16.TOL, gpufe={}, note='development, no verdict'); Q = {}
for name, o in (('rmap', dict(friction_anchor='return_map')), ('law', dict(friction_anchor='return_map_law'))):
    d0 = contact.DELTA
    try:
        s = newton.NewtonSolver(mdl.build(feb.read(fp)), dict(verbose=False, log_every=0, **o)); rows = []
        def cb(sol, row): rows.append(dict(t=round(sol.t, 6), F=sol.residual(sol.x).cpu().numpy()[top].sum(0).tolist(), iters=row['iters'], converged=bool(row['converged'])))
        s.run(on_increment=cb); Q[name] = v16.q_of(rows)
        rep['gpufe'][name] = dict(converged=bool(all(r['converged'] for r in rows)) and abs(rows[-1]['t'] - 1) < 1e-9, increments=len(rows), iterations=int(sum(r['iters'] for r in rows)), q=[Q[name][t] for t in sorted(Q[name])])
    finally: contact.DELTA = d0
ts = sorted(Q['rmap']); qf = R0['febio'].get('stickmem', {}).get('q'); q0 = R0['gpufe'].get('rmap', {}).get('q')
mx = lambda a, b: float(max(abs(x - y) for x, y in zip(a, b)) / mu) if a and b and len(a) == len(b) else None
rep['law_minus_rmap'] = v16.diff(Q['law'], Q['rmap'], mu)
rep['law_minus_febio_stickmem'] = mx([Q['law'][t] for t in sorted(Q['law'])], qf); rep['rmap_minus_febio_stickmem'] = mx([Q['rmap'][t] for t in ts], qf)
rep['rmap_minus_registered_rmap'] = mx([Q['rmap'][t] for t in ts], q0); rep['registered_rmap_diff'] = R0['gpufe'].get('rmap', {}).get('diff')
json.dump(rep, open(os.path.join(v16.OUT, f'v16b_{tag}.json'), 'w'), indent=1)
print(json.dumps({k: rep[k] for k in ('params', 'law_minus_rmap', 'law_minus_febio_stickmem', 'rmap_minus_febio_stickmem', 'rmap_minus_registered_rmap', 'registered_rmap_diff')}), {k: (v['converged'], v['iterations']) for k, v in rep['gpufe'].items()})
