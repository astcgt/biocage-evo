"""V1, part 'a surface load inside a step must not stay on silently'.
FEBio switches the loads of a step off when the step ends. gpufe adds the loads of a step to one list and never removes
them, so in a deck with several steps a step load would stay on in every later step, with no message. No production
deck has a Loads block (0 of the 110 folders of GPUFE_V1B); the path is closed with an error instead of a silent
difference. Deterministic test on the two-step deck of gate 1e (neo-Hookean case, file written by gate1e_dynamic.py):
  control    the deck as written: the step set-up of both steps raises nothing
  test 1     a pressure load in the first of the two steps -> the step set-up must raise NotImplementedError that names the loads
  test 2     the same load as a global load -> must not raise (global loads hold in every step, as in FEBio)
  test 3     the same load in the only step of a one-step deck -> must not raise
PASS: all four outcomes as stated.
usage: CUDA_VISIBLE_DEVICES=n python v01e_step_load_error.py"""
# preflight-env: /opt/tljh/user/bin/python3
import os, sys, copy
from prov import provenance, save, OUT
if __name__ != '__main__': raise SystemExit(0)                        # imported (load check): no run
import numpy as np, feb, model as mdl, newton
path = os.path.join(os.path.dirname(OUT), 'gate1e', 'neo_hex_cap_computed_centre', 'case.feb')     # written by gate1e_dynamic.py
F0 = feb.read(path); surf = 'v01e_face'; F0['surfaces'][surf] = [np.array(F0['blocks'][0]['conn'][0][:4])]     # one quad face of the first hexahedron
lc = sorted(F0['lcs'])[0]; LOAD = dict(kind='pressure', surface=surf, lc=lc, scale=1e-3)


def setup(F):
    try:
        sl = newton.NewtonSolver(mdl.build(F), dict(verbose=False, compile_contact=False)); t = 0.0
        for st in F['steps']: t1 = t + st['control']['time_steps'] * st['control']['step_size']; sl._step_setup(st, t, t1); t = t1
        return dict(raised=False, loads_on=len(sl.pressure))
    except NotImplementedError as ex: return dict(raised=True, message=str(ex)[:200], names_loads='surface loads' in str(ex))


def deck(where):
    F = copy.deepcopy(F0)
    if where == 'step': F['steps'][0]['loads'] = [dict(LOAD)]
    elif where == 'global': F['global_loads'] = [dict(LOAD)]
    elif where == 'one_step': F['steps'] = F['steps'][:1]; F['steps'][0]['loads'] = [dict(LOAD)]
    return F


rows = {k: setup(deck(k)) for k in ('control', 'step', 'global', 'one_step')}; want = dict(control=False, step=True, **{'global': False}, one_step=False)
for k, r in rows.items(): r['expected_raise'] = want[k]; r['ok'] = r['raised'] == want[k] and (not r['raised'] or r['names_loads'])
rows['global']['ok'] = rows['global']['ok'] and rows['global'].get('loads_on') == 1; rows['one_step']['ok'] = rows['one_step']['ok'] and rows['one_step'].get('loads_on') == 1
rep = dict(prov=provenance([path]), rows=rows, surface=surf); rep['pass'] = all(r['ok'] for r in rows.values())
for k, r in rows.items(): print(k, r)
print(save('v01e_step_load_error', rep)); print('PASS' if rep['pass'] else 'FAILED')
