"""Platform pending item 55 (descriptive check, no verdict): do the TIEDCOV window-start stops come from the rotation-from-zero convention of the
tied split windows (the joint drive starts at 0 while C3 has already turned by the insertion)?
For every design of human_study/al_v2/tied_cov_split: the C3 rotation about y at t 3.5 (C3pot.txt of the insertion run, column thy) and, per window,
the last converged time in w_<window>/case.log. A window-start stop = the log ends in ERROR with the last converged time <= 3.55 (first production increment).
usage: python ops/item55_offset_check.py   -> results/method/slipout/item55_offset_check.json"""
import os, re, glob, json, statistics as S
E = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); A = os.path.join(os.path.dirname(E), 'biocage_simulation_test_oct2026', 'human_study', 'al_v2', 'tied_cov_split')
WIN = ('flexion', 'extension', 'LB_right', 'LB_left', 'AR_left', 'AR_right')


def thy_at_35(cd):
    t = None; last = None
    for line in open(os.path.join(cd, 'C3pot.txt'), errors='ignore'):
        if line.startswith('*Time'): t = float(line.split('=')[1])
        elif t is not None and t <= 3.5 + 1e-9 and line[:1].isdigit(): last = float(line.strip().split(',')[5])   # id, x, y, z, thx, thy, ...
    return last


rows = {}
for cd in sorted(glob.glob(os.path.join(A, 'p[0-9][0-9][0-9]_gpu*'))):
    if not os.path.exists(os.path.join(cd, 'C3pot.txt')): continue
    th = thy_at_35(cd)
    if th is None: continue
    w = {}
    for wn in WIN:
        log = os.path.join(cd, 'w_' + wn, 'case.log')
        if not os.path.exists(log): continue
        txt = open(log, errors='ignore').read(); ts = [float(x) for x in re.findall(r'converged at time\s*:\s*([0-9.eE+-]+)', txt)]
        last = max(ts) if ts else 3.5; end = 'normal' if 'N O R M A L' in txt[-3000:] else ('error' if 'E R R O R' in txt[-3000:] else 'open')
        w[wn] = dict(end=end, last_converged=last, start_stop=end == 'error' and last <= 3.55 + 1e-9)
    rows[os.path.basename(cd)] = dict(c3_thy_at_3p5_rad=th, windows=w)
stop = sorted(d for d, r in rows.items() if any(x['start_stop'] for x in r['windows'].values()))
other = [r['c3_thy_at_3p5_rad'] for d, r in rows.items() if d not in stop]
out = dict(note=__doc__.split('\n')[0], n_designs=len(rows), designs_with_start_stops=stop,
           start_stop_windows=[(d, wn, x['last_converged']) for d in stop for wn, x in rows[d]['windows'].items() if x['start_stop']],
           thy_start_stop_designs=[rows[d]['c3_thy_at_3p5_rad'] for d in stop],
           thy_other_designs=dict(n=len(other), median=S.median(other), min=min(other), max=max(other)), rows=rows)
json.dump(out, open(os.path.join(E, 'results/method/slipout/item55_offset_check.json'), 'w'), indent=1)
print(json.dumps({k: out[k] for k in ('n_designs', 'designs_with_start_stops', 'thy_start_stop_designs', 'thy_other_designs')}))
