"""MURAMPG (pre-registration results/method/fric/MURAMPG_PREREGISTRATION.md): friction ramp decks of the pass list, from the process-G insertion.
Parameters of a design = its stored pilot_g56G parameter file (the process-G mu 0.3 insertion behind its friction verdict) + the window and ramp
keys of the settings class human_study/al_v2/pilot_murampG/ (KEYS below). Nothing else may differ.
Gate 1 of the pre-registration = the assertions here + h24:
  (a) class pilot_murampG = class pilot_g56G + KEYS, and class pilot_murampGr = class pilot_murampG;
  (b) the deck with its load curves removed is byte-identical to the stored insertion deck of pilot_g56G; a load curve that differs has the same
      value at every time up to t 3.5; a load curve that is new starts at t >= 3.5 with value 0;
  (c) the friction curve is (0,0)(2,0)(2.3,1)(3.9,1)(4.9,0.1)(1000,0.1);
  (d) h24 passes on the built case directory.
Existing build or run directories are left alone.
usage (any directory): python3 ops/murampg_build.py          -> platform human_study/al_v2/pilot_murampG/<p>, <p>_params.json
"""
import json, os, re, subprocess, sys, glob
P = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../biocage_simulation_test_oct2026'))
os.chdir(P); sys.path.insert(0, 'scripts/5_compute'); import h24_preflight
A = 'human_study/al_v2/'; DESIGNS = ('p036', 'p094', 'p110'); T_INS = 3.5
KEYS = ('physio_windows', 'physio_rot_rad', 'window_drive_mode', 'window_max_ups', 'physio_hold', 'mu_tail', 'window_dt', 'restart_env')
MU_CURVE = ['0,0', '2,0', '2.3,1', '3.9,1', '4.9,0.1', '1000,0.1']
CL = json.load(open('human_study/current_settings.json'))['classes']
cg, ci, cw = (CL[A + s + '/'] for s in ('pilot_g56G', 'pilot_murampG', 'pilot_murampGr'))
assert ci == cw, 'insertion class and window class differ'
assert {k: v for k, v in ci.items() if k not in KEYS} == {k: v for k, v in cg.items() if k not in KEYS}, 'pilot_murampG differs from pilot_g56G outside the registered keys'
assert all(k in ci for k in KEYS)

CURVE = re.compile(r'<loadcurve id="(\d+)"[^>]*>(.*?)</loadcurve>', re.S)
def curves(text): return {m.group(1): [tuple(float(x) for x in p.split(',')) for p in re.findall(r'<point>([^<]*)</point>', m.group(2))] for m in CURVE.finditer(text)}
def value(pts, t):                      # FEBio linear curve, constant outside its points
    if t <= pts[0][0]: return pts[0][1]
    for (t0, y0), (t1, y1) in zip(pts, pts[1:]):
        if t <= t1: return y0 + (y1 - y0) * (t - t0) / (t1 - t0) if t1 > t0 else y1
    return pts[-1][1]
def deck_gate(new, old):
    a, b = open(old).read(), open(new).read(); err = []
    if CURVE.sub('', a) != CURVE.sub('', b): err.append('the deck differs outside the load curves')
    ca, cb = curves(a), curves(b)
    if set(ca) - set(cb): err.append(f'load curves removed: {sorted(set(ca) - set(cb))}')
    for k in sorted(cb, key=int):
        if k not in ca:
            if not (cb[k][0][0] >= T_INS and cb[k][0][1] == 0): err.append(f'new load curve {k} is not zero up to t {T_INS}')
        elif ca[k] != cb[k]:
            ts = sorted({t for t, _ in ca[k] + cb[k] if t <= T_INS} | {T_INS})
            if any(abs(value(ca[k], t) - value(cb[k], t)) > 0 for t in ts): err.append(f'load curve {k} differs at or before t {T_INS}')
    fr = re.findall(r'<fric_coeff[^>]*lc="(\d+)"', b)
    if not fr or any([f'{t:g},{y:g}' for t, y in cb[k]] != MU_CURVE for k in set(fr)): err.append('friction curve is not the registered one')
    return err

if __name__ == '__main__':
    bad = 0
    for p in DESIGNS:
        out = A + f'pilot_murampG/{p}'
        if os.path.exists(out) or glob.glob(out + '_gpu*'): print('exists', out); continue
        srcs = glob.glob(A + f'pilot_g56G/{p}_gpu*'); assert len(srcs) == 1 and os.path.exists(srcs[0] + '/case.dmp'), (p, srcs)
        src = json.load(open(A + f'pilot_g56G/{p}_params.json'))
        assert src['mu'] == 0.3 and src.get('insertion_process') == 'G', p
        prm = dict(src); prm.update({k: ci[k] for k in KEYS})
        assert {k for k in set(prm) | set(src) if prm.get(k) != src.get(k)} <= set(KEYS)
        os.makedirs(A + 'pilot_murampG', exist_ok=True); json.dump(prm, open(out + '_params.json', 'w'), indent=1)
        subprocess.run([sys.executable, 'scripts/3_cage_case/h14_build_case.py', out + '_params.json', out], check=True, stdout=subprocess.DEVNULL)
        err = deck_gate(out + '/case.feb', srcs[0] + '/case.feb'); r = h24_preflight.check(out); bad += bool(err) or not r['ok']
        print(p, 'from', srcs[0], '| deck gate', err or 'ok', '| h24', r['ok'], r['errors'][:2], flush=True)
    sys.exit(1 if bad else 0)
