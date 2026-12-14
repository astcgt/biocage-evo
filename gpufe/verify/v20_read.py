"""Registered read-out of plan item V20 (tied cage class, gpufe against the FEBio restart windows). No solve: it reads the
reports of the registered runs and applies the rule of results/gpufe_verify/v2/GPUFE_V20_PREREGISTRATION.md.

Per window (design x {flexion, extension}) the reports are
  v19_gpufe_v20_<design>_<window>.json        the verdict programs on both codes (written by v19_plot.py gpufe)
  v20_window_v20_<design>_<window>.json       the gpufe run
  v20_ref_spread_v20ref_<design>_<window>.json  FEBio-only spread J of the reference read-out
  v01_reader_audit_v20_<design>.json          reader audit of the two window decks
  v20_autopen_check_v20ref_<design>.json      penalty form check on the FEBio parent run

usage: v20_read.py <design> [<design> ...]
"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
from prov import provenance, save, OUT
if __name__ != '__main__': raise SystemExit(0)                        # imported (load check): no run
TOL = 0.05                                                            # the PI threshold of the plan (not moved)
FLOOR = dict(mu_squeeze=0.005, e05_peak=0.05, N_total=10.0, M_end=50.0)   # below the floor: absolute limit TOL * floor
J_MAX = 0.05; WORST_GAP = 0.10; MIN_WINDOWS = 8; WINDOWS = ('flexion', 'extension')
designs = sys.argv[1:]
def load(name):
    p = os.path.join(OUT, name + '.json'); return json.load(open(p)) if os.path.exists(p) else None
def cmp(name, g, f):
    if g is None or f is None: return dict(name=name, gpufe=g, febio=f, ok=False, why='missing')
    fl = FLOOR[name]
    if abs(f) < fl: d = abs(g - f); return dict(name=name, gpufe=g, febio=f, abs_diff=d, limit_abs=TOL * fl, floor_used=True, ok=bool(d <= TOL * fl))
    r = g / f - 1.0; return dict(name=name, gpufe=g, febio=f, rel_diff=r, limit_rel=TOL, floor_used=False, ok=bool(abs(r) <= TOL))
rep = dict(prov=provenance(), rule=dict(TOL=TOL, FLOOR=FLOOR, J_MAX=J_MAX, WORST_GAP=WORST_GAP, MIN_WINDOWS=MIN_WINDOWS), designs={}, gates={}, flips=[], failed_numbers=[])
gate_ok = True; n_valid_mu = 0; n_counted = 0
for d in designs:
    D = dict(windows={}); rep['designs'][d] = D
    ra = load(f'v01_reader_audit_v20_{d}'); ap = load(f'v20_autopen_check_v20ref_{d}')
    D['gate_reader_audit'] = bool(ra and ra.get('PASS')); D['gate_penalty_form'] = None if ap is None else ('NO DATA' if ap.get('no_data') else bool(ap.get('PASS')))
    gate_ok &= D['gate_reader_audit'] and D['gate_penalty_form'] in (True, 'NO DATA')
    mu = {}
    for w in WINDOWS:
        tag = f'v20_{d}_{w}'; v = load('v19_gpufe_' + tag); run = load('v20_window_' + tag); sp = load(f'v20_ref_spread_v20ref_{d}_{w}')
        W = dict(tag=tag); D['windows'][w] = W
        W['run_finished'] = bool(run and run.get('stop') == 'finished' and run.get('t_end', 0) > 4.0 - 1e-6)
        W['retie_at'] = run.get('retie_at') if run else None; W['gate_restart_time'] = bool(run and run.get('retie_at') == [3.5] and len(run.get('retie', [])) == 2)
        gate_ok &= W['gate_restart_time'] if W['run_finished'] else True
        W['J'] = sp.get('J') if sp else None; W['reference_valid_for_mu_squeeze'] = bool(sp and sp.get('J') is not None and sp['J'] <= J_MAX)
        gate_ok &= sp is not None
        if not (W['run_finished'] and v):                           # a run that did not finish is a failed window, not a dropped one
            W['numbers'] = []; W['ok'] = False; rep['failed_numbers'].append(f'{tag}: run not finished or read-out missing'); continue
        fe, ge = v['febio'], v['gpufe']; f4, g4 = fe['e04']['windows'][w], ge['e04']['windows'][w]
        W['target_reached'] = dict(febio=bool(f4.get('target_reached')), gpufe=bool(g4.get('target_reached')))
        if W['target_reached']['febio'] != W['target_reached']['gpufe']: rep['flips'].append(f'{tag}: target_reached differs')
        nums = []
        c = cmp('mu_squeeze', g4.get('mu_squeeze'), f4.get('mu_squeeze')); c['counted'] = W['reference_valid_for_mu_squeeze']; nums.append(c)
        if c['counted']: n_valid_mu += 1
        c = cmp('N_total', g4.get('N_total'), f4.get('N_total')); c['counted'] = True; nums.append(c)
        c = cmp('e05_peak', ge['e05']['windows'][w].get('peak'), fe['e05']['windows'][w].get('peak')); c['counted'] = True; nums.append(c)
        if not W['target_reached']['febio']:
            c = cmp('M_end', g4.get('M_at_target'), f4.get('M_at_target')); c['counted'] = True; nums.append(c)
        f3 = (fe.get('e03') or {}).get('windows', {}).get(w, {}); g3 = (ge.get('e03') or {}).get('windows', {}).get(w, {})
        W['e03_mu_drop_descriptive'] = dict(febio=f3.get('mu_drop'), gpufe=g3.get('mu_drop'))
        W['numbers'] = nums; W['ok'] = all(x['ok'] for x in nums if x['counted']); n_counted += sum(1 for x in nums if x['counted'])
        for x in nums:
            if x['counted'] and not x['ok']: rep['failed_numbers'].append(f"{tag}: {x['name']} gpufe {x['gpufe']} febio {x['febio']}")
        mu[w] = (f4.get('mu_squeeze'), g4.get('mu_squeeze'))
    if len(mu) == 2 and all(v is not None for p in mu.values() for v in p):   # worst motion of the two windows, when FEBio separates them clearly
        (ff, gf), (fx, gx) = mu['flexion'], mu['extension']
        if abs(ff - fx) > WORST_GAP * max(abs(ff), abs(fx)):
            D['worst_motion'] = dict(febio='flexion' if ff > fx else 'extension', gpufe='flexion' if gf > gx else 'extension')
            if D['worst_motion']['febio'] != D['worst_motion']['gpufe']: rep['flips'].append(f'{d}: worst motion differs')
        else: D['worst_motion'] = 'not counted (FEBio values within 10 %)'
rep['gates']['all_pass'] = bool(gate_ok); rep['n_windows'] = len(designs) * len(WINDOWS); rep['n_windows_valid_mu_squeeze'] = n_valid_mu; rep['n_numbers_counted'] = n_counted
if not gate_ok: verdict = '算不出'                                    # a gate failed: void, no design is dropped
elif n_valid_mu < MIN_WINDOWS: verdict = '算不出'
elif rep['failed_numbers'] or rep['flips']: verdict = '不通過'
else: verdict = '通過'
rep['verdict'] = verdict
big = [abs(x['rel_diff']) for D in rep['designs'].values() for W in D['windows'].values() for x in W.get('numbers', []) if x.get('counted') and 'rel_diff' in x]
rep['largest_counted_rel_diff'] = max(big) if big else None
save('v20_readout', rep)
for d, D in rep['designs'].items():
    for w, W in D['windows'].items():
        print(d, w, 'J %s' % (None if W['J'] is None else round(W['J'], 4)), ' '.join('%s %+.2f%%%s' % (x['name'], 100 * x['rel_diff'], '' if x['counted'] else '(not counted)') if 'rel_diff' in x else '%s abs %.2e' % (x['name'], x.get('abs_diff', float('nan'))) for x in W.get('numbers', [])), 'ok' if W.get('ok') else 'NOT OK')
print('gates', rep['gates'], 'flips', rep['flips'], 'valid mu windows', n_valid_mu, 'verdict', verdict)
