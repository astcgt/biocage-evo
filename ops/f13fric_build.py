"""F13FRIC (pre-registration results/method/fric/F13FRIC_PREREGISTRATION.md): process-G mu 0.3 insertion decks of the four open designs that never
had one. p048, p115: physio_relG/<p>_params.json with mu 0.35 -> 0.3 (the 2026-11-21 pilot_mu03/build_e.py rule). p003, p027: the non-design keys of
the 25 stored pilot_mu03G parameter files (identical in all 25, asserted) + the 5 design keys of the design's tied parameter file.
Gate 1 of the pre-registration = the assertions here + h24. Existing build or run directories are left alone.
usage (any directory): python3 ops/f13fric_build.py          -> platform human_study/al_v2/pilot_mu03G/<p>, <p>_params.json
"""
import json, os, subprocess, sys, glob
P = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../biocage_simulation_test_oct2026'))
os.chdir(P); sys.path.insert(0, 'scripts/5_compute'); import h24_preflight
A = 'human_study/al_v2/'
DESIGN = ('cage_npz', 'd', 'E_hard', 'E_soft', 'theta')                      # what differs between the 25 stored decks
SAME = ('sig_hard', 'sig_soft', 'nu_soft', 'cage_mat')                       # design-defining too, but one value in every deck: must equal the tied file
FROM_G = {'p048': 'physio_relG/p048_params.json', 'p115': 'physio_relG/p115_params.json'}
FROM_TIED = {'p003': 'physio_rot_split3/p003_params.json', 'p027': 'physio_rot_split2/p027_params.json'}
DONE = [f for f in sorted(glob.glob(A + 'pilot_mu03G/p*_params.json')) if os.path.basename(f)[:4] not in FROM_G and os.path.basename(f)[:4] not in FROM_TIED]
stored = [json.load(open(f)) for f in DONE]; assert len(stored) == 25, len(stored)
common = {k: v for k, v in stored[0].items() if k not in DESIGN}
assert all({k: v for k, v in x.items() if k not in DESIGN} == common for x in stored), 'the stored pilot_mu03G decks differ in a non-design key'
assert common['mu'] == 0.3 and common['insertion_process'] == 'G' and common['contact_type'] == 'elastic'
bad = 0
for p in sorted(FROM_G) + sorted(FROM_TIED):
    out = A + f'pilot_mu03G/{p}'
    if os.path.exists(out) or glob.glob(out + '_gpu*'): print('exists', out); continue
    if p in FROM_G:
        src = json.load(open(A + FROM_G[p])); assert src['mu'] == 0.35, (p, src['mu'])
        prm = dict(src, mu=0.3)
        assert {k: v for k, v in prm.items() if k not in DESIGN} == common, (p, sorted(k for k in set(prm) | set(common) if k not in DESIGN and prm.get(k) != common.get(k)))
    else:
        src = json.load(open(A + FROM_TIED[p])); assert src['contact_type'] == 'tied', (p, src['contact_type'])
        assert all(src[k] == common[k] for k in SAME), (p, {k: (src[k], common[k]) for k in SAME})
        prm = dict(common); prm.update({k: src[k] for k in DESIGN})
        prm = {k: prm[k] for k in stored[0]}                                 # key order of the stored decks
    assert set(prm) == set(stored[0])
    json.dump(prm, open(out + '_params.json', 'w'), indent=1)
    subprocess.run([sys.executable, 'scripts/3_cage_case/h14_build_case.py', out + '_params.json', out], check=True, stdout=subprocess.DEVNULL)
    r = h24_preflight.check(out); bad += not r['ok']
    print(p, 'from', 'physio_relG (mu 0.35 -> 0.3)' if p in FROM_G else 'tied design keys + stored process-G keys', '| h24', r['ok'], r['errors'][:2], flush=True)
sys.exit(1 if bad else 0)
