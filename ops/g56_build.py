"""G56 (pre-registration results/method/fric/G56_PREREGISTRATION.md; PI pending item 56, rule triggered by REL56): process-G parent decks
for the step-release designs. Parameters = pilot_mu03/<design>_params.json (the mu 0.3 production parent of the verdict set) + the 7 process-G
keys of the settings class pilot_mu03G (all_dynamic, follower_in_release, insertion_process, min_residual, release_all_dofs, restart_env,
window_min_residual). Arm Gd adds release_dtmax 0.025 and physio_dt 0.0125 (as pilot_rel49Gd). Every other key must be unchanged
(asserted), h14 builds the deck, h24 must pass. Existing build or run directories are left alone.
usage (platform root): python3 ../biocage-evo/ops/g56_build.py <G|Gd> p077 p105 ...
"""
import json, os, subprocess, sys, glob
P = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../biocage_simulation_test_oct2026'))
os.chdir(P); sys.path.insert(0, 'scripts/5_compute'); import h24_preflight
A = 'human_study/al_v2/'
GKEYS = {'all_dynamic': True, 'follower_in_release': [2.0, 2.5], 'insertion_process': 'G', 'min_residual': 0.0001, 'release_all_dofs': True,
         'restart_env': {'BIOCAGE_STICK_MEMORY': '1'}, 'window_min_residual': 0.0001}
ARM = {'G': {}, 'Gd': {'release_dtmax': 0.025, 'physio_dt': 0.0125}}
arm, ids = sys.argv[1], sys.argv[2:]
cls = json.load(open('human_study/current_settings.json'))['classes']['human_study/al_v2/pilot_mu03G/']
ref = json.load(open(A + 'pilot_mu03G/p039_params.json'))   # insertion_process is a params label, not a settings-class key: checked against a stored G deck
assert all(cls.get(k, ref[k]) == v and ref[k] == v for k, v in GKEYS.items()), 'G keys differ from the pilot_mu03G class / stored G params'
bad = 0
for p in ids:
    out = A + f'pilot_g56{arm}/{p}'
    if os.path.exists(out) or glob.glob(out + '_gpu*'): print('exists', out); continue
    src = json.load(open(A + f'pilot_mu03/{p}_params.json')); assert src['mu'] == 0.3, (p, src['mu'])
    prm = dict(src); prm.update(GKEYS); prm.update(ARM[arm])
    changed = sorted(k for k in set(prm) | set(src) if prm.get(k) != src.get(k))
    assert set(changed) <= set(GKEYS) | set(ARM[arm]), (p, changed)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(prm, open(out + '_params.json', 'w'), indent=1)
    subprocess.run([sys.executable, 'scripts/3_cage_case/h14_build_case.py', out + '_params.json', out], check=True, stdout=subprocess.DEVNULL)
    r = h24_preflight.check(out); bad += not r['ok']
    print(p, arm, 'changed keys', changed, 'h24', r['ok'], r['errors'][:2], flush=True)
sys.exit(1 if bad else 0)
