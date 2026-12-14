"""FEBio-only facts for plan items V12 / V16 (no verdict): the FEBio build with the stick-memory patch (the build of the production
windows; BIOCAGE_STICK_MEMORY=1) on copies of the block decks of the registered V12 runs (hold and cycle history, 10 / 20 / 40
increments). Reports the plate displacement along the force at t 0.5 and 1, the hold drift, the end displacement of the four
gpufe legs of the registered V12 report, and for a run that stops the reason FEBio gives and the time.
usage: python v16_stickmem_hold_facts.py   -> results/gpufe_verify/v2/v16_facts_hold_stickmem.json"""
# preflight-env: /opt/tljh/user/bin/python3
import os, sys, re, json, shutil, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); G = os.path.dirname(HERE); sys.path.insert(0, G); sys.path.insert(0, HERE)
if __name__ != '__main__': raise SystemExit(0)
from prov import provenance, OUT, OLD
from paths import MKL
from gate1_patch import read_log
PB = os.path.join(OLD, 'third_party/FEBio/cbuild_fric/bin/febio4'); W = os.path.join(OUT, 'runs', 'v16_facts_hold_stickmem'); rows = []
for case in ('E10_r05', 'E10_r09', 'E650_r05', 'E650_r09'):
    rep = json.load(open(os.path.join(OUT, f'v12_reg_{case}.json')))
    for row in rep['runs']:
        h, n = row['history'], row['n']; d = os.path.join(W, case, f'{h}_n{n}'); os.makedirs(d, exist_ok=True)
        shutil.copy(os.path.join(OUT, 'runs', f'v12_reg_{case}', f'{h}_n{n}', 'case.feb'), os.path.join(d, 'case.feb'))
        subprocess.run([PB, '-i', 'case.feb', '-silent'], cwd=d, capture_output=True, env=dict(os.environ, LD_LIBRARY_PATH=MKL, OMP_NUM_THREADS='1', BIOCAGE_STICK_MEMORY='1'))
        log = open(os.path.join(d, 'case.log')).read(); ok = 'N O R M A L   T E R M I N A T I O N' in log; R = read_log(os.path.join(d, 'rb.txt')) if os.path.exists(os.path.join(d, 'rb.txt')) else {}
        x0 = float(R[min(R)][0][0]) if R else None; at = lambda t: (float(R[round(t, 6)][0][0]) - x0 if round(t, 6) in R else None)
        why = None
        if not ok:
            m = re.findall(r'\* ([A-Za-z][^*\n]*?)\s*\*\n', log.split('E R R O R   T E R M I N A T I O N')[0][-6000:]); f = re.findall(r'failed to converge at time : ([0-9.eE+-]+)', log)
            why = dict(message=[s for s in m if s.strip() != 'ERROR'][-1] if m else None, failed_at=float(f[-1]) if f else None)
        rows.append(dict(case=case, params=rep['params'], history=h, n=n, normal_termination=ok, x_05=at(0.5), x_10=at(1.0), drift_or_change=(None if at(1.0) is None or at(0.5) is None else at(1.0) - at(0.5)), stop=why,
                         gpufe_x_end={k: v.get('x_end') for k, v in row['gpufe'].items()}, febio_as_shipped_x_end=(row['febio'].get('x_end') - x0 if row['febio'].get('x_end') is not None and x0 is not None else None)))
        r = rows[-1]; print(case, h, n, ok, r['x_10'], r['drift_or_change'], r['stop'], flush=True)
json.dump(dict(prov=provenance(), febio=os.path.relpath(PB, os.path.dirname(OLD)), note='x = plate position minus its position in the first record of the log (t 0); FEBio as shipped: the x_end of the registered V12 report on the same scale', rows=rows),
          open(os.path.join(OUT, 'v16_facts_hold_stickmem.json'), 'w'), indent=1)
