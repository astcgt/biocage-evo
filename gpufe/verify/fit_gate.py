"""Gate of the screen check (no solve): do the tuning-side runs allow the test designs to be run?
Read: every tuning flexion window run with the screen's option set (dev_fit3_<design>_fle of 2026-12-24 and
dev_fit4_<design>_fle) and the two new tuning extension windows of the other deck family (dev_fit4_<design>_ext).
Gate (results/gpufe_verify/v2/GPUFE_SCREEN_PREREGISTRATION.md), all must hold:
  1. no tuning flexion window with an answer under-reads FEBio's horizontal displacement by more than GATE_U;
  2. no new tuning extension window with an answer under-reads FEBio's posterior displacement by more than GATE_POST;
  3. at least GATE_MIN_NEW_FLEXION of the seven new flexion windows have an answer, and both new extension windows have one.
A gate that does not hold ends the check before any test design is run (the registration is void, 作廢).
usage: python3 fit_gate.py     -> results/gpufe_verify/v2/fit_gate.json ; exit code 0 = gate holds, 4 = gate does not hold
       python3 fit_gate.py selftest"""
# preflight-env: /opt/tljh/user/bin/python3
import os, sys, json
from prov import OUT, save
import fit_screen_rule as R
if __name__ != '__main__': raise SystemExit(0)
def gate(rows):
    """rows: dicts with window, new, state, under (FEBio - gpufe of the window's quantity, or None) -> (holds, reasons)"""
    why = []
    for r in rows:
        lim = R.GATE_U if r['window'] == 'flexion' else R.GATE_POST
        if r['state'] == 'answer' and (r['window'] == 'flexion' or r['new']) and r['under'] > lim: why.append(f"{r['tag']}: under-read {r['under']:.4f} mm > {lim} mm")
    nf = sum(1 for r in rows if r['new'] and r['window'] == 'flexion' and r['state'] == 'answer'); ne = [r for r in rows if r['new'] and r['window'] == 'extension']
    if nf < R.GATE_MIN_NEW_FLEXION: why.append(f'only {nf} new flexion windows have an answer (needed {R.GATE_MIN_NEW_FLEXION})')
    if any(r['state'] != 'answer' for r in ne): why.append('a new extension window has no answer: ' + ', '.join(r['tag'] for r in ne if r['state'] != 'answer'))
    return (not why), why
if len(sys.argv) > 1 and sys.argv[1] == 'selftest':
    mk = lambda w, new, state, under, tag='t': dict(window=w, new=new, state=state, under=under, tag=tag)
    base = [mk('flexion', True, 'answer', 0.01)] * 5 + [mk('extension', True, 'answer', 0.0)] * 2
    assert gate(base)[0] and not gate(base[:4] + base[5:])[0] and not gate(base + [mk('flexion', False, 'answer', 0.051)])[0] and gate(base + [mk('flexion', False, 'answer', 0.05)])[0]
    assert not gate(base[:5] + [mk('extension', True, 'answer', 0.026), base[6]])[0] and not gate(base[:5] + [mk('extension', True, 'no answer', None), base[6]])[0] and gate(base + [mk('flexion', True, 'no answer', None)])[0]
    print('selftest ok'); raise SystemExit(0)
sp = json.load(open(os.path.join(OUT, 'fit_split.json'))); D = sp['designs']; jl = lambda f: json.load(open(f)) if os.path.exists(f) else None
TAGS = [(f'dev_fit3_{p}_fle', p, 'flexion', False) for p in ('p051', 'p093', 'p026', 'p062')] + [(f'dev_fit4_{p}_fle', p, 'flexion', True) for p in ('p039', 'p121', 'p086', 'p117', 'p075', 'p072', 'p060')] \
     + [(f'dev_fit4_{p}_ext', p, 'extension', True) for p in ('p039', 'p121')]
rows = []
for tag, p, w, new in TAGS:
    fw = D[p]['windows'][w]; s = R.run_state(jl(os.path.join(OUT, f'v20_window_{tag}.json')), jl(os.path.join(OUT, f'fit_read_{tag}.json')), R.KIND[w])
    q = 'u_h_mm' if w == 'flexion' else 'post_mm'; gv = None if s[0] != 'answer' else (s[2] if w == 'flexion' else s[1])
    rows.append(dict(tag=tag, design=p, window=w, new=new, state=s[0], quantity=q, febio=fw[q], gpufe=gv, under=None if gv is None else fw[q] - gv))
ok, why = gate(rows)
for r in rows: print(f"{r['tag']:22s} {r['window']:9s} {'new' if r['new'] else 'old'} {r['state']:13s} FEBio {r['febio']:.4f} gpufe {r['gpufe'] if r['gpufe'] is None else round(r['gpufe'], 4)} under-read {r['under'] if r['under'] is None else round(r['under'], 4)}")
print('gate', 'HOLDS' if ok else 'DOES NOT HOLD', why)
save('fit_gate', dict(holds=ok, reasons=why, constants=dict(GATE_U=R.GATE_U, GATE_POST=R.GATE_POST, GATE_MIN_NEW_FLEXION=R.GATE_MIN_NEW_FLEXION), rows=rows)); raise SystemExit(0 if ok else 4)
