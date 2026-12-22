"""V2a read-out (the only judge): the registered rules applied to the reports of v02a_state_forces.py compare.

usage: v02a_read.py <prefix> <tag> [<tag> ...]        -> v02a_<prefix>_readout.json
reads v02a_<tag>.json: one report per design, made with near=1.0,1.5,2.0 control=all (one control per material that owns an element block).

Rules (frozen in the registration):
  state           the recorded FEBio state nearest to each target time (1.0, 1.5, 2.0); it must lie within STATE_WIN of the target
                  and the three states must be different
  number          rel = largest |stress component of gpufe - of FEBio| over the elements of a block / largest |stress component|
                  of FEBio in that block (both: plain mean over the integration points of an element)
  judged          a block at a state is judged when its FEBio stress scale is > 0 and its noise floor (positions changed in
                  the 12th digit, three seeds) is <= NOISE_MAX. Required: the cortical and trabecular blocks at all three
                  states, every block at the last state. Other blocks that are not judged are listed.
  control (gate)  per design, at the last state: the model with ONE material number times 1.001 must read rel > TOL in every
                  block of that material. A block whose material has no control in the report is marked 'no control';
                  a required block without a control makes the design 'not computable'.
  verdict         'not computable' when a report or a state is missing, a required block is not judged, or a gate control does
                  not read; else 'fail' when one judged block with a control has rel > TOL at one state; else 'pass'.
  rigid body      force and moment on the driven body against FEBio's record: REPORTED ONLY (the registered decks are dynamic,
                  FEBio's record holds the inertia term, the gpufe sum does not).
"""
import os, sys, json
if __name__ != '__main__': raise SystemExit(0)                        # imported (load check): no run
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
from prov import provenance, save, OUT
TOL = 1e-4; NOISE_MAX = 3e-5; TARGETS = (1.0, 1.5, 2.0); STATE_WIN = 0.06
prefix = sys.argv[1]; tags = sys.argv[2:]
res = dict(prov=provenance(), rules=dict(TOL=TOL, NOISE_MAX=NOISE_MAX, TARGETS=TARGETS, STATE_WIN=STATE_WIN, gate='every material that owns an element block'), designs={})
verdicts = []
for tag in tags:
    d = dict(why=[]); res['designs'][tag] = d
    try: r = json.load(open(os.path.join(OUT, f'v02a_{tag}.json')))
    except (OSError, ValueError) as e: d['verdict'] = 'not computable'; d['why'].append('no report: ' + type(e).__name__); verdicts.append(d['verdict']); continue
    ts = [x['t'] for x in r['times']]; d['states'] = ts
    if len(ts) != 3 or any(abs(t - q) > STATE_WIN for t, q in zip(ts, TARGETS)): d['why'].append(f'states {ts} do not match the targets')
    rows, fail, worst = [], False, 0.0
    for i, x in enumerate(r['times']):
        last = i == len(r['times']) - 1
        for name, b in x['blocks'].items():
            mat = b.get('material'); GATE = [int(k) for k in r.get('controls', {})]; req = last or name.endswith(('_cortical', '_trabecular')); judged = b['stress_scale'] > 0 and b['noise_rel'] is not None and b['noise_rel'] <= NOISE_MAX
            row = dict(t=x['t'], block=name, material=mat, rel=b['rel'], noise_rel=b['noise_rel'], stress_scale=b['stress_scale'], judged=bool(judged), required=bool(req), control='gate' if mat in GATE else 'no control')
            if req and mat not in GATE: d['why'].append(f'required block {name} has no control')
            if last and mat in GATE:
                cr = (b.get('control_rel') or {}).get(str(mat)); row['control_rel'] = cr
                if cr is None or not cr > TOL: d['why'].append(f'control of material {mat} does not read in {name}: {cr}')
            if req and not judged: d['why'].append(f'required block {name} not judged at t {x["t"]:g} (scale {b["stress_scale"]:.3g}, noise {b["noise_rel"]})')
            if judged and mat in GATE:
                worst = max(worst, b['rel']); fail = fail or b['rel'] > TOL
            rows.append(row)
        if 'rigid' in x:
            g = x['rigid']; row_r = dict(t=x['t'], F_rel=g['F_diff_plus'] / g['F_norm'] if g['F_norm'] > 0 else None, M_rel=g['M_diff_plus'] / g['M_norm'] if g['M_norm'] > 0 else None,
                                         noise_F_rel=g['noise_F'] / g['F_norm'] if g['F_norm'] > 0 else None, note='reported only')
            d.setdefault('rigid_reported_only', []).append(row_r)
    d['rows'] = rows; d['worst_rel_judged'] = worst
    d['not_judged'] = [f"{q['block']} t {q['t']:g}" for q in rows if not q['judged']]; d['no_control'] = sorted({q['block'] for q in rows if q['control'] == 'no control'})
    d['verdict'] = 'not computable' if d['why'] else ('fail' if fail else 'pass'); verdicts.append(d['verdict'])
res['verdict'] = 'not computable' if (not verdicts or 'not computable' in verdicts) else ('fail' if 'fail' in verdicts else 'pass')
print(json.dumps({k: dict(verdict=v['verdict'], worst=v.get('worst_rel_judged'), why=v['why'], not_judged=v.get('not_judged'), no_control=v.get('no_control')) for k, v in res['designs'].items()}, indent=1))
print('VERDICT', res['verdict']); print('saved', save(f'v02a_{prefix}_readout', res))
