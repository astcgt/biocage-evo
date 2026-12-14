"""Summary of the CYC8DT runs (pre-registration results/method/e10/CYC8DT_PREREGISTRATION.md, commit cbcb607). Written 2026-12-13 after the runs ended.
It only (1) reads results/method/e10/cyc8dt/<design>.json (output of the unchanged methods/e10_cycles.py), (2) reads the end of each window log and the
resources record, (3) counts complete designs and applies the pre-registered main criterion. usage: python ops/cyc8dt_summary.py"""
import os, json
from cyc8m03_summary import peaks_inplane   # 2026-12-14
E = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); R = os.path.join(os.path.dirname(E), 'biocage_simulation_test_oct2026', 'human_study', 'al_v2') + '/'
RUNS = dict(p065=('pilot_cyc8m03rNdt', 'production insertion'), p094=('pilot_cyc8m03rNdt', 'production insertion'), p064=('pilot_cyc8m03GNdt', 'process G'), p082=('pilot_cyc8m03GNdt', 'process G')); N = 8
old = json.load(open(os.path.join(E, 'results/method/e10/cyc8m03_summary.json')))['designs']; rows = {}
for p, (s, route) in RUNS.items():
    d = json.load(open(os.path.join(E, 'results/method/e10/cyc8dt', p + '.json'))); wd = R + f'{s}/{p}/'
    log = open(wd + 'w_flexion/case.log', errors='ignore').read()[-3000:]; res = json.load(open(wd + 'resources_flexion.json')) if os.path.exists(wd + 'resources_flexion.json') else {}
    x = (d.get('steady_state') or {}).get('at_extension_peak') or {}; v = x.get('values', []); nn = ((d.get('steady_state') or {}).get('at_neutral') or {}).get('values', [])
    complete = len(v) == N and len(nn) == N
    end = 'NORMAL' if 'N O R M A L' in log else ('stopped by the h23 watchdog (stall)' if 'watchdog' in log else ('FEBio error termination' if 'E R R O R' in log else 'no end line'))
    ch = x.get('changes', [])
    rows[p] = dict(set=s, route=route, t_end=d.get('t_end'), log_end=end, complete=complete, peaks_done=len(v), state=x.get('state') if complete else None,
                   pending_band=bool(complete and ch and 0.03 < abs(ch[-1]) <= 0.06), peak_posterior_mm=[round(a, 4) for a in v], changes_mm=[round(a, 4) for a in ch],
                   neutral_posterior_mm=[round(a, 4) for a in nn], gpu_h=res.get('gpu_h'), core_h=res.get('core_h'),
                   max_inplane_mm=d.get('max_inplane_mm'), peaks_inplane=peaks_inplane(d),   # 2026-12-14: read by ops/collect_split.py (small-step record of a stopped series)
                   cyc8m03=dict(t_end=old[p].get('t_end'), peaks_done=old[p].get('peaks_done'), peak_posterior_mm=old[p].get('peak_posterior_mm')))
n = sum(r['complete'] for r in rows.values())
out = dict(designs=rows, n_complete=n, n=len(rows), main_criterion=('有效' if n >= 3 else ('部分有效' if n == 2 else '無效')),
           rule='pre-registration: >= 3 of 4 complete = 有效; 2 = 部分有效; 0 or 1 = 無效. complete = 8 extension peaks and 8 neutral read-outs',
           note='p065 was stopped by the platform watchdog h23 (simulated time advanced < 0.005 s in 45 min); the pre-registration names FEBio stops and the 7-day cap only, so this end is recorded as its own kind and counted as not complete')
json.dump(out, open(os.path.join(E, 'results/method/e10/cyc8dt_summary.json'), 'w'), indent=1, ensure_ascii=False)
for p, r in rows.items(): print(p, r['route'], r['log_end'], 't_end', r['t_end'], 'complete', r['complete'], r['state'], r['gpu_h'])
print(n, 'of', len(rows), out['main_criterion'])
