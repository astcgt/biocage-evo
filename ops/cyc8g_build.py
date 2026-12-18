"""CYC8G build (pre-registration results/method/e10/CYC8G_PREREGISTRATION.md, PI pending item 68 b): 8-cycle runs from the process-G parent recipe
for p094, p110, p036, p086. Class pilot_cyc8g56GNdt = pilot_cyc8m03GN (process G, one h18 run: insertion + flexion window with 8 cycles, full Newton,
route E, mu 0.3) + window_dt 0.005. Params = pilot_g56G/<p>_params.json (the G56 parent) updated with the class settings; built by h14 into
pilot_cyc8g56GNdt/<p> (run A) and pilot_cyc8g56GNdt/<p>r1 (run B, same params file content), checked by h24.
Gate 1: the new params differ from pilot_g56G/<p>_params.json only in the class keys; h24 passes; A and B case.feb byte-identical.
usage: python3 ops/cyc8g_build.py [design ...]      -> results/method/e10/cyc8g/build.json; exit 1 when a gate fails"""
import json, os, subprocess, sys, filecmp
PLAT = '/raid/jupyter-alz.ee09/projects/claude-work/biocage_simulation_test_oct2026'; EV = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = 'human_study/al_v2'; CLS = 'pilot_cyc8g56GNdt'; DESIGNS = ['p094', 'p110', 'p036', 'p086']
KEYS = {'window_cycles', 'physio_windows', 'window_max_ups', 'window_drive_mode', 'window_dt'}
sys.path.insert(0, os.path.join(PLAT, 'scripts/5_compute')); os.chdir(PLAT)
import h24_preflight


def main(designs):
    S = json.load(open('human_study/current_settings.json'))['classes'][f'{A}/{CLS}/']; out = {}
    for p in designs:
        src = json.load(open(os.path.join(A, 'pilot_g56G', f'{p}_params.json'))); prm = dict(src); prm.update(S)
        diff = sorted(k for k in set(prm) | set(src) if prm.get(k) != src.get(k)); row = dict(params_diff=diff, gate1_params=set(diff) <= KEYS)
        for tag in (p, p + 'r1'):
            cd = os.path.join(A, CLS, tag); pf = os.path.join(A, CLS, f'{tag}_params.json')
            if os.path.isdir(cd) and h24_preflight.valid(cd): row[tag] = 'valid (kept)'; continue
            os.makedirs(os.path.join(A, CLS), exist_ok=True); json.dump(prm, open(pf, 'w'), indent=1)
            r = subprocess.run([sys.executable, 'scripts/3_cage_case/h14_build_case.py', pf, cd], capture_output=True, text=True)
            row[tag] = ('h24 OK' if h24_preflight.check(cd)['ok'] else 'h24 FAIL') if r.returncode == 0 else 'BUILD FAILED: ' + r.stderr[-300:]
        fa, fb = (os.path.join(A, CLS, t, 'case.feb') for t in (p, p + 'r1'))
        row['gate1_AB_identical'] = os.path.isfile(fa) and os.path.isfile(fb) and filecmp.cmp(fa, fb, shallow=False)
        row['gate1'] = bool(row['gate1_params'] and row['gate1_AB_identical'] and all(str(row[t]).startswith(('h24 OK', 'valid')) for t in (p, p + 'r1')))
        out[p] = row; print(p, row, flush=True)
    os.makedirs(os.path.join(EV, 'results/method/e10/cyc8g'), exist_ok=True)
    f = os.path.join(EV, 'results/method/e10/cyc8g/build.json'); old = json.load(open(f)) if os.path.exists(f) else {}; old.update(out)
    json.dump(old, open(f, 'w'), indent=1)
    return out


if __name__ == '__main__':
    res = main(sys.argv[1:] or DESIGNS); sys.exit(0 if all(r['gate1'] for r in res.values()) else 1)
