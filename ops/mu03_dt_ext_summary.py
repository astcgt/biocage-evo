"""Summary of the small-step pilots of the process-G extension windows that are not computable at mu 0.3 (window step 0.005).
Rule and designs: results/method/fric/MU03_DT_EXT_PREREGISTRATION.md (fixed before the runs). Reads the single-window read-outs of
ops/pilot_window_read.py (results/method/fric/mu03_dt_ext/<design>_read.json; p104: mu03_dt_pilot2_p104_read.json, listed apart) and the
run records of the platform (resources.json, time_limit_hit). Reference of a window = the raw post_at_rom (no fallback margin) of the
compare.json row that verdicts.json names as the source of that window (the mu 0.35 read-out in use). Pilots are not verdict sources.
usage: python ops/mu03_dt_ext_summary.py   -> results/method/fric/mu03_dt_ext.json"""
import os, json
E = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); A = os.path.join(os.path.dirname(E), 'biocage_simulation_test_oct2026', 'human_study', 'al_v2')
DESIGNS = ['p064', 'p082', 'p121', 'p071', 'p095', 'p116', 'p127', 'p128']; WN = 'extension'; BOUND = 0.11766007027661884; U = 0.031
v = json.load(open(os.path.join(E, 'results/method/fric/verdicts.json'))); c = json.load(open(os.path.join(E, 'results/method/fric/compare.json')))
assert abs(v['_meta']['mu_shift_max_mm'] - BOUND) < 1e-9, 'the bound in verdicts.json changed: read the pre-registration again'


def reference(p):
    x = v[p]['windows'][WN]; r = [y for y in c if (y['set'], y.get('case_dir'), y['window']) == (x['set'], x['case_dir'], WN)]
    assert len(r) == 1 and r[0].get('rom_reached'), (p, len(r))
    return dict(set=x['set'], case_dir=x['case_dir'], post_at_rom=r[0]['post_at_rom'], verdict_value=x['post_at_rom'], fallback_margin=(x.get('fallback') or {}).get('margin_mm'))


def classify(p, f):
    d = os.path.join(A, 'pilot_mu03Grdt', p); out = dict(design=p, reference=reference(p))
    res = json.load(open(os.path.join(d, 'resources.json'))) if os.path.exists(os.path.join(d, 'resources.json')) else None
    out['run'] = None if res is None else {k: res.get(k) for k in ('exit', 'normal', 'wall_s', 'cores', 'gpu', 'valid')}
    if not os.path.exists(f): out['class'] = 'not run'; return out
    r = json.load(open(f)); out['read'] = r
    if os.path.exists(os.path.join(d, 'time_limit_hit')) and not r.get('rom_reached'): out['class'] = 'time limit'
    elif not r.get('rom_reached'): out['class'] = 'void' if (res or {}).get('normal') else 'not computable'
    elif not r.get('monotonic_from_first_production_increment'): out['class'] = 'computable, read-out not usable'
    else:
        s = r['post_at_rom'] - out['reference']['post_at_rom']
        out.update({'class': 'computable', 'shift_mm': s, 'shift_within_U': abs(s) < U, 'shift_within_bound': s <= BOUND})
    return out


rows = [classify(p, os.path.join(E, 'results/method/fric/mu03_dt_ext', p + '_read.json')) for p in DESIGNS]
p104 = classify('p104', os.path.join(E, 'results/method/fric/mu03_dt_pilot2_p104_read.json'))
ok = [r for r in rows if r['class'] == 'computable']; sh = [r['shift_mm'] for r in ok]
cls = {k: [r['design'] for r in rows if r['class'] == k] for k in sorted({r['class'] for r in rows})}
out = dict(pre_registration='results/method/fric/MU03_DT_EXT_PREREGISTRATION.md', bound_mm=BOUND, U_mm=U, n=len(rows), classes=cls, n_computable=len(ok),
           shift_min_mm=min(sh) if sh else None, shift_max_mm=max(sh) if sh else None, n_shift_above_bound=sum(s > BOUND for s in sh), n_shift_above_U=sum(abs(s) >= U for s in sh),
           rows=rows, p104_second_pilot=p104,
           with_p104=dict(n=len(rows) + 1, n_computable=len(ok) + (p104['class'] == 'computable'), shift_max_mm=max(sh + ([p104['shift_mm']] if p104['class'] == 'computable' else []), default=None)))
json.dump(out, open(os.path.join(E, 'results/method/fric/mu03_dt_ext.json'), 'w'), indent=1)
print(json.dumps({k: out[k] for k in out if k not in ('rows', 'p104_second_pilot')}, indent=1))
