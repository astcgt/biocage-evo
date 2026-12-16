"""TIEDCOV2 description (not a verdict; pre-registration results/method/slipout/TIEDCOV2_PREREGISTRATION.md, V7): how each round-2 window ended
(FEBio case.log NORMAL or ERROR termination) against whether it reached the target moment, from tiedcov2_summary.json.
usage: python3 ops/tiedcov2_terms.py   -> results/method/slipout/tiedcov2_terminations.json"""
import os, json, collections
E = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); A = os.path.join(os.path.dirname(E), 'biocage_simulation_test_oct2026/human_study/al_v2')
S = json.load(open(os.path.join(E, 'results/method/slipout/tiedcov2_summary.json')))['designs']; c = collections.Counter(); rows = {}
for p, v in sorted(S.items()):
    for w, r in v['reached_round2'].items():
        log = os.path.join(A, v['case_dir_round2'], 'w_' + w, 'case.log'); t = open(log, errors='ignore').read()[-3000:] if os.path.exists(log) else ''
        end = 'NORMAL' if 'N O R M A L' in t else 'ERROR' if 'E R R O R' in t else 'no log' if not t else 'other'
        c[f"{'reached' if r else 'not reached'}, {end}"] += 1; rows[f'{p} {w}'] = dict(reached=r, end=end)
out = dict(note='description, not a verdict', counts=dict(sorted(c.items())), n_windows=sum(c.values()), windows=rows)
json.dump(out, open(os.path.join(E, 'results/method/slipout/tiedcov2_terminations.json'), 'w'), indent=1); print(out['counts'], out['n_windows'])
