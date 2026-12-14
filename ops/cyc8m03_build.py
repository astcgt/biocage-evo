"""Build the 8-cycle runs at mu 0.3 for the 25 PASS designs (PI 2026-12-08, pending item 20 option A; pre-registration
results/method/e10/CYC8M03_PREREGISTRATION.md, commit 5f0c025).

Same recipe as the mu 0.35 runs of 2026-11-22 (platform human_study/al_v2/pilot_cyc8v/lanes8.sh): params = the design's source
params (production insertion: physio_fric3/<p>_params.json; process-G insertion: physio_relG/<p>_params.json) updated with the class
settings of human_study/current_settings.json (pilot_cyc8m03 = pilot_cyc8v + mu 0.3; pilot_cyc8m03GN = pilot_cyc8vGN + mu 0.3),
built by h14 and checked by h24. The window class pilot_cyc8m03rN is built later by h47 from the finished insertion (cyc8m03_lane.sh).
Gate 1 of the pre-registration: the decks of p036 / p124 (production) and p140 (process G) may differ from the mu 0.35 decks only in
the cage friction coefficient.

usage: python3 ops/cyc8m03_build.py [design ...]      (run from anywhere; default = all 25; skips a case with a valid h24 check)
"""
import json, os, re, subprocess, sys

PLAT = '/raid/jupyter-alz.ee09/projects/claude-work/biocage_simulation_test_oct2026'
A = 'human_study/al_v2'
PROD = 'p036 p063 p065 p066 p067 p077 p094 p105 p110 p111 p124 p131 p139 p146'.split()
PROCG = 'p039 p052 p064 p082 p083 p088 p101 p120 p121 p129 p140'.split()
SRC = {**{p: ('physio_fric3', 'pilot_cyc8m03') for p in PROD}, **{p: ('physio_relG', 'pilot_cyc8m03GN') for p in PROCG}}
OLD = {'p036': 'pilot_cyc8v', 'p124': 'pilot_cyc8v', 'p140': 'pilot_cyc8vGN'}     # mu 0.35 decks for gate 1
sys.path.insert(0, os.path.join(PLAT, 'scripts/5_compute'))
os.chdir(PLAT)
import h24_preflight


def deck_without_friction(path):
    return re.sub(r'(<fric_coeff lc="\d+">)[0-9.eE+-]+(</fric_coeff>)', r'\1MU\2', open(path).read())


def gate1(p, new_cd):
    old = os.path.join(A, OLD[p], p, 'case.feb'); new = os.path.join(new_cd, 'case.feb')
    a, b = deck_without_friction(old), deck_without_friction(new)
    mus = sorted(set(re.findall(r'<fric_coeff lc="\d+">([0-9.eE+-]+)</fric_coeff>', open(new).read())))
    return a == b, mus


def main(designs):
    out = {}
    for p in designs:
        src, cls = SRC[p]; cd = os.path.join(A, cls, p)
        if os.path.isdir(cd) and h24_preflight.valid(cd):
            out[p] = 'valid (kept)'; continue
        S = json.load(open('human_study/current_settings.json'))['classes'][f'{A}/{cls}/']
        prm = json.load(open(os.path.join(A, src, f'{p}_params.json'))); prm.update(S)
        os.makedirs(os.path.join(A, cls), exist_ok=True)
        pf = os.path.join(A, cls, f'{p}_params.json'); json.dump(prm, open(pf, 'w'), indent=1)
        r = subprocess.run([sys.executable, 'scripts/3_cage_case/h14_build_case.py', pf, cd], capture_output=True, text=True)
        if r.returncode: out[p] = 'BUILD FAILED: ' + r.stderr[-400:]; print(p, out[p], flush=True); continue
        ok = h24_preflight.check(cd)['ok']
        g = ''
        if p in OLD:
            same, mus = gate1(p, cd); g = f'; gate 1 {"PASS" if same else "FAIL"} (fric_coeff {mus})'
            if not same: ok = False
        out[p] = f'h24 {"OK" if ok else "FAIL"}{g}'
        print(p, out[p], flush=True)
    return out


if __name__ == '__main__':
    res = main(sys.argv[1:] or PROD + PROCG)
    bad = {p: v for p, v in res.items() if 'FAIL' in v}
    print(json.dumps(res, indent=1)); sys.exit(1 if bad else 0)
