"""Registered read-out of plan item V20, second registration (tied cage class, gpufe against the FEBio restart windows).
No solve: it reads the reports of the registered runs and applies the rule of
results/gpufe_verify/v2/GPUFE_V20B_PREREGISTRATION.md.

Per window (design x {flexion, extension}) the reports are
  v19_gpufe_<prefix>_<design>_<window>.json        the verdict programs on both codes (written by v19_plot.py gpufe)
  v20_window_<prefix>_<design>_<window>.json       the gpufe run
  v20b_ref_<refprefix>_<design>_<window>.json      FEBio-only check of the reference read-out (v20b_ref_check.py): R

Against the first registration (v20_read.py): the reader audit and the penalty-form check are known facts of the
registration, not gates; the reference measure is R (detrended) and not J; the report name carries the prefix; the
target_reached flip is counted only when FEBio's largest valid moment is more than 5 % away from the target.
A window that does not reach the target in both codes must be read at one time (v19_plot.py with 'sametime'); a different
read-out time is a failed window. The comparison reports must be made with 'sametime' (gate).

usage: v20b_read.py <prefix> <refprefix> <design> [<design> ...]      (registered: v20b hold p039 p046 p121 p131 p137)
"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
from prov import provenance, save, OUT
if __name__ != '__main__': raise SystemExit(0)                        # imported (load check): no run
TOL = 0.05                                                            # the PI threshold of the plan (not moved)
FLOOR = dict(mu_squeeze=0.005, e05_peak=0.05, N_total=10.0, M_end=50.0)   # below the floor: absolute limit TOL * floor
R_MAX = 0.05; WORST_GAP = 0.10; NEAR = 0.05; MIN_WINDOWS = 8; WINDOWS = ('flexion', 'extension')
PRE, REF = sys.argv[1], sys.argv[2]; designs = sys.argv[3:]
def load(name):
    p = os.path.join(OUT, name + '.json'); return json.load(open(p)) if os.path.exists(p) else None
def cmp(name, g, f):
    if g is None or f is None: return dict(name=name, gpufe=g, febio=f, ok=False, why='missing')
    fl = FLOOR[name]
    if abs(f) < fl: d = abs(g - f); return dict(name=name, gpufe=g, febio=f, abs_diff=d, limit_abs=TOL * fl, floor_used=True, ok=bool(d <= TOL * fl))
    r = g / f - 1.0; return dict(name=name, gpufe=g, febio=f, rel_diff=r, limit_rel=TOL, floor_used=False, ok=bool(abs(r) <= TOL))
rep = dict(prov=provenance(), prefix=PRE, refprefix=REF, rule=dict(TOL=TOL, FLOOR=FLOOR, R_MAX=R_MAX, WORST_GAP=WORST_GAP, NEAR=NEAR, MIN_WINDOWS=MIN_WINDOWS), designs={}, gates={}, flips=[], failed_numbers=[])
gate_ok = True; n_valid_mu = 0; n_counted = 0
for d in designs:
    D = dict(windows={}); rep['designs'][d] = D
    mu = {}
    for w in WINDOWS:
        tag = f'{PRE}_{d}_{w}'; v = load('v19_gpufe_' + tag); run = load('v20_window_' + tag); sp = load(f'v20b_ref_{REF}_{d}_{w}')
        W = dict(tag=tag); D['windows'][w] = W
        W['run_finished'] = bool(run and run.get('stop') == 'finished' and run.get('t_end', 0) > 4.0 - 1e-6)
        W['retie_at'] = run.get('retie_at') if run else None; W['gate_restart_time'] = bool(run and run.get('retie_at') == [3.5] and len(run.get('retie', [])) == 2)
        gate_ok &= W['gate_restart_time'] if W['run_finished'] else True
        W['R'] = sp.get('R') if sp else None; W['reference_valid_for_mu_squeeze'] = bool(sp and sp.get('R') is not None and sp['R'] <= R_MAX)
        gate_ok &= sp is not None
        if not (W['run_finished'] and v):                           # a run that did not finish is a failed window, not a dropped one
            W['numbers'] = []; W['ok'] = False; rep['failed_numbers'].append(f'{tag}: run not finished or read-out missing'); continue
        fe, ge = v['febio'], v['gpufe']; f4, g4 = fe['e04']['windows'][w], ge['e04']['windows'][w]
        W['target_reached'] = dict(febio=bool(f4.get('target_reached')), gpufe=bool(g4.get('target_reached')))
        near = bool(sp and sp.get('margin') is not None and abs(sp['margin'] - 1.0) <= NEAR)   # FEBio's largest valid moment within 5 % of the target
        W['target_reached']['counted'] = not near
        if W['target_reached']['febio'] != W['target_reached']['gpufe'] and not near: rep['flips'].append(f'{tag}: target_reached differs')
        W['read_time'] = dict(febio=f4.get('t'), gpufe=g4.get('t')); W['same_time'] = v.get('same_time')
        W['gate_same_time_rule'] = bool((v.get('same_time') or {}).get('asked')); gate_ok &= W['gate_same_time_rule']
        time_ok = True                                                # not-reached windows: both codes read at one time (same-time rule of v19_plot.py)
        if not W['target_reached']['febio'] and not W['target_reached']['gpufe']: time_ok = abs(g4['t'] - f4['t']) <= 1e-6
        W['read_time']['ok'] = bool(time_ok)
        if not time_ok: rep['failed_numbers'].append(f"{tag}: read-out time gpufe {g4['t']} febio {f4['t']}")
        nums = []
        c = cmp('mu_squeeze', g4.get('mu_squeeze'), f4.get('mu_squeeze')); c['counted'] = W['reference_valid_for_mu_squeeze']; nums.append(c)
        if c['counted']: n_valid_mu += 1
        c = cmp('N_total', g4.get('N_total'), f4.get('N_total')); c['counted'] = True; nums.append(c)
        c = cmp('e05_peak', ge['e05']['windows'][w].get('peak'), fe['e05']['windows'][w].get('peak')); c['counted'] = True; nums.append(c)
        if not W['target_reached']['febio']:
            c = cmp('M_end', g4.get('M_at_target'), f4.get('M_at_target')); c['counted'] = True; nums.append(c)
        f3 = (fe.get('e03') or {}).get('windows', {}).get(w, {}); g3 = (ge.get('e03') or {}).get('windows', {}).get(w, {})
        W['e03_mu_drop_descriptive'] = dict(febio=f3.get('mu_drop'), gpufe=g3.get('mu_drop'))
        W['numbers'] = nums; W['ok'] = time_ok and all(x['ok'] for x in nums if x['counted']); n_counted += sum(1 for x in nums if x['counted'])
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
save(f'{PRE}_readout', rep)
for d, D in rep['designs'].items():
    for w, W in D['windows'].items():
        print(d, w, 'R %s' % (None if W['R'] is None else round(W['R'], 4)), ' '.join('%s %+.2f%%%s' % (x['name'], 100 * x['rel_diff'], '' if x['counted'] else '(not counted)') if 'rel_diff' in x else '%s abs %.2e' % (x['name'], x.get('abs_diff', float('nan'))) for x in W.get('numbers', [])), 'ok' if W.get('ok') else 'NOT OK')
print('gates', rep['gates'], 'flips', rep['flips'], 'valid mu windows', n_valid_mu, 'verdict', verdict)
