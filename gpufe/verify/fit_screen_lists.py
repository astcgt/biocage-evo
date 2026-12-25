"""Lane lists of the screen check (no solve): which gpufe runs, under which names, with which options.
  tuning : the tuning-side runs that come before the test designs (names dev_fit4_*): flexion of five tuning designs whose
           FEBio horizontal displacement is nearest the limit (whole deck), and both windows of two tuning designs of the
           other deck family (pilot_mu03*), extension first with a snapshot at t 3.5, flexion resumed from it.
  test   : both windows of every test design of fit_split.json (names scr_<design>_ext, scr_<design>_fle): extension with
           a snapshot at t 3.5, flexion resumed from it (the two decks of a design are the same before the window step).
  r2     : one rerun (name + '_r2') of every test window whose first run was a machine stop (fit_screen_rule.py).
Options of every run: fit_screen_rule.OPTIONS. Time limits: extension 2400 s, flexion 3000 s.
usage: python3 fit_screen_lists.py tuning|test|r2 <list file to write>"""
# preflight-env: /opt/tljh/user/bin/python3
import os, sys, json
from prov import AL, OUT
import fit_screen_rule as R
if __name__ != '__main__': raise SystemExit(0)
mode, out = sys.argv[1], sys.argv[2]
sp = json.load(open(os.path.join(OUT, 'fit_split.json'))); D = sp['designs']
deck = lambda p, w: os.path.join(AL, D[p]['windows'][w]['deck'])
snap = lambda name: os.path.join(OUT, 'runs', name, 'snap_t3.5.pt')
ext = lambda name, p, s=True: f"{name} {deck(p, 'extension')} 2400 {R.OPTIONS}" + (' snap=[3.5]' if s else '')
fle = lambda name, p, src=None: f"{name} {deck(p, 'flexion')} 3000 {R.OPTIONS}" + (f' resume="{snap(src)}"' if src else '')
TUNE_FLEX = ['p086', 'p117', 'p075', 'p072', 'p060']; TUNE_FAMILY = ['p039', 'p121']
L = [f'# screen check, list {mode}: written by fit_screen_lists.py']
if mode == 'tuning':
    assert all(p in sp['groups']['tuning'] for p in TUNE_FLEX + TUNE_FAMILY)
    for p in TUNE_FAMILY: L += [ext(f'dev_fit4_{p}_ext', p), fle(f'dev_fit4_{p}_fle', p, f'dev_fit4_{p}_ext')]
    L += [fle(f'dev_fit4_{p}_fle', p) for p in TUNE_FLEX]
elif mode == 'test':
    for p in sp['groups']['test']:
        w = D[p]['windows']
        if w['extension']: L.append(ext(f'scr_{p}_ext', p))
        if w['flexion']: L.append(fle(f'scr_{p}_fle', p, f'scr_{p}_ext') if w['extension'] else fle(f'scr_{p}_fle', p))
elif mode == 'r2':
    jl = lambda f: json.load(open(f)) if os.path.exists(f) else None
    st = lambda tag, w: R.run_state(jl(os.path.join(OUT, f'v20_window_{tag}.json')), jl(os.path.join(OUT, f'fit_read_{tag}.json')), R.KIND[w])[0]
    for p in sp['groups']['test']:
        w = D[p]['windows']; e1 = st(f'scr_{p}_ext', 'extension') if w['extension'] else None; f1 = st(f'scr_{p}_fle', 'flexion') if w['flexion'] else None
        if e1 == 'machine stop':
            L.append(ext(f'scr_{p}_ext_r2', p))
            if w['flexion'] and f1 in ('machine stop', 'no snapshot', 'not started'): L.append(fle(f'scr_{p}_fle_r2', p, f'scr_{p}_ext_r2'))
        elif f1 == 'machine stop': L.append(fle(f'scr_{p}_fle_r2', p, f'scr_{p}_ext' if w['extension'] else None))
else: raise SystemExit('mode: tuning, test or r2')
open(out, 'w').write('\n'.join(L) + '\n'); print(mode, len(L) - 1, 'runs ->', out)
