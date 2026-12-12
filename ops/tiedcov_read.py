"""Read-out of the tied coverage run TIEDCOV (pre-registration results/method/slipout/TIEDCOV_PREREGISTRATION.md): the tied slip read-out (methods/e04_dislocation.py,
mu_squeeze per window) and the compression read-out (methods/e05_compression.py) of every ended window of the platform set human_study/al_v2/tied_cov_split.
The verdict chain does not read this set. Per design: required coefficient per motion, the largest one and its motion (rule of ops/mu_req_field.py: a window that did
not reach its evaluation moment gives a lower bound), and the state of the run.
usage: python ops/tiedcov_read.py [workers]   -> results/method/slipout/tiedcov/<case dir>__<window>.e04.json / .e05.json + tiedcov_summary.json"""
import os, sys, glob, json, subprocess, re
from concurrent.futures import ThreadPoolExecutor
E = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); R = os.path.join(os.path.dirname(E), 'biocage_simulation_test_oct2026', 'human_study', 'al_v2') + '/'
SET = 'tied_cov_split'; OUT = os.path.join(E, 'results/method/slipout/tiedcov'); WIN = ('flexion', 'extension', 'LB_right', 'LB_left', 'AR_left', 'AR_right')
ended = lambda log: os.path.exists(log) and any(k in open(log, errors='ignore').read()[-4000:] for k in ('N O R M A L', 'E R R O R'))


def one(w):
    tag = os.path.basename(os.path.dirname(w)) + '__' + os.path.basename(w)[2:]
    for m, s, to in (('e04', 'methods/e04_dislocation.py', 1500), ('e05', 'methods/e05_compression.py', 2400)):
        o = os.path.join(OUT, f'{tag}.{m}.json')
        if os.path.exists(o): continue
        r = subprocess.run(['timeout', str(to), sys.executable, os.path.join(E, s), w, o], capture_output=True, text=True, env=dict(os.environ, OMP_NUM_THREADS='2'))
        if r.returncode: open(os.path.join(OUT, f'{tag}.{m}.err'), 'w').write(r.stderr[-3000:])


def summary():
    rows = {}
    for cd in sorted(glob.glob(R + SET + '/p[0-9][0-9][0-9]_gpu*')):
        p = re.search(r'(p\d{3})', os.path.basename(cd)).group(1); log = os.path.join(cd, 'case.log'); txt = open(log, errors='ignore').read()[-4000:] if os.path.exists(log) else ''
        row = dict(case_dir=os.path.relpath(cd, R), insertion=('NORMAL' if 'N O R M A L' in txt else ('stopped' if 'E R R O R' in txt else 'running or not started')),
                   checkpoint=os.path.exists(os.path.join(cd, 'case.dmp')), mu_req={}, reached={}, peak_compression={}, sustained_compression=None)
        for w in WIN:
            f4 = os.path.join(OUT, f'{os.path.basename(cd)}__{w}.e04.json'); f5 = os.path.join(OUT, f'{os.path.basename(cd)}__{w}.e05.json')
            if os.path.exists(f4):
                x = (json.load(open(f4)).get('windows') or {}).get(w)
                if isinstance(x, dict): row['mu_req'][w] = x.get('mu_squeeze'); row['reached'][w] = bool(x.get('target_reached'))
            if os.path.exists(f5):
                j = json.load(open(f5)); c = (j.get('windows') or {}).get(w) or {}; row['peak_compression'][w] = c.get('peak')
                if j.get('sustained') is not None: row['sustained_compression'] = j['sustained']
        mus = {w: v for w, v in row['mu_req'].items() if v is not None}
        row.update(n_windows=len(mus), mu_req_max=(round(max(mus.values()), 4) if mus else None), governing_motion=(max(mus, key=mus.get) if mus else None),
                   six_windows=len(mus) == len(WIN), lower_bound=any(not row['reached'].get(w, False) for w in mus), all_reached=bool(mus) and all(row['reached'].get(w) for w in WIN))
        rows[p] = row
    json.dump(dict(set=SET, designs=rows, n=len(rows), n_six_windows=sum(r['six_windows'] for r in rows.values()), n_all_reached=sum(r['all_reached'] for r in rows.values())),
              open(os.path.join(E, 'results/method/slipout/tiedcov_summary.json'), 'w'), indent=1)
    return rows


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True); wds = [w for w in sorted(glob.glob(R + SET + '/p*_gpu*/w_*')) if ended(w + '/case.log') and os.path.exists(w + '/case.xplt')]
    with ThreadPoolExecutor(int(sys.argv[1]) if len(sys.argv) > 1 else 3) as ex: list(ex.map(one, wds))
    rows = summary(); print(len(wds), 'ended windows;', len(rows), 'designs;', sum(r['six_windows'] for r in rows.values()), 'with six windows;', sum(r['all_reached'] for r in rows.values()), 'all reached')
