"""Read-out of the retarget round TIEDCOV2 (pre-registration results/method/slipout/TIEDCOV2_PREREGISTRATION.md).
Windows of human_study/al_v2/tied_cov_split_b are read with the TIEDCOV program (ops/tiedcov_read.py one(): methods/e04 and e05) into results/method/slipout/tiedcov2/.
Merge per design and window with TIEDCOV (results/method/slipout/tiedcov/): a window that reached its target in either round gives a value (round 2 first);
otherwise the larger of the two lower bounds. A design has a VALUE when all six windows have a reached reading; its required coefficient = the largest window value.
Verdict (main criterion, fixed before the run): designs with a value among the round-2 designs >= half of them -> 通過, else 不通過; fewer than half of the
round-2 runs ended (insertion NORMAL) -> 算不出.
usage: python ops/tiedcov2_read.py [workers]   -> results/method/slipout/tiedcov2_summary.json"""
import os, sys, glob, json, re, importlib.util
from concurrent.futures import ThreadPoolExecutor
E = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location('tcr', os.path.join(E, 'ops/tiedcov_read.py')); tcr = importlib.util.module_from_spec(spec); spec.loader.exec_module(tcr)
SET = 'tied_cov_split_b'; OUT = os.path.join(E, 'results/method/slipout/tiedcov2'); OUT1 = tcr.OUT; WIN = tcr.WIN; R = tcr.R
tcr.OUT = OUT     # one() writes into the round-2 folder


def win(folder, case_base, w):
    f = os.path.join(folder, f'{case_base}__{w}.e04.json')
    if not os.path.exists(f): return None
    x = (json.load(open(f)).get('windows') or {}).get(w)
    return dict(mu=x.get('mu_squeeze'), reached=bool(x.get('target_reached'))) if isinstance(x, dict) and x.get('mu_squeeze') is not None else None


def main(workers):
    os.makedirs(OUT, exist_ok=True)
    wds = [w for w in sorted(glob.glob(R + SET + '/p*_gpu*/w_*')) if tcr.ended(w + '/case.log') and os.path.exists(w + '/case.xplt')]
    with ThreadPoolExecutor(workers) as ex: list(ex.map(tcr.one, wds))
    built = sorted(os.path.basename(d) for d in glob.glob(R + SET + '/p[0-9][0-9][0-9]') if os.path.isdir(d)); rows = {}
    for p in built:
        c2 = sorted(glob.glob(R + SET + f'/{p}_gpu*')); c1 = sorted(glob.glob(R + f'tied_cov_split/{p}_gpu*'))
        log = os.path.join(c2[0], 'case.log') if c2 else ''; txt = open(log, errors='ignore').read()[-4000:] if c2 and os.path.exists(log) else ''
        ins = 'NORMAL' if 'N O R M A L' in txt else ('stopped' if 'E R R O R' in txt else 'not ended')
        merged = {}
        for w in WIN:
            a = win(OUT, os.path.basename(c2[0]), w) if c2 else None; b = win(OUT1, os.path.basename(c1[0]), w) if c1 else None
            if a and a['reached']: merged[w] = dict(a, round=2)
            elif b and b['reached']: merged[w] = dict(b, round=1)
            elif a or b: merged[w] = dict(mu=max(x['mu'] for x in (a, b) if x), reached=False, round='lower bound, larger of the two rounds')
        vals = {w: x['mu'] for w, x in merged.items()}
        value = len(merged) == len(WIN) and all(x['reached'] for x in merged.values())
        rows[p] = dict(case_dir_round2=os.path.relpath(c2[0], R) if c2 else None, insertion_round2=ins, windows=merged, n_windows=len(merged), has_value=value,
                       mu_req_max=round(max(vals.values()), 4) if vals else None, governing_motion=max(vals, key=vals.get) if vals else None, lower_bound=not value,
                       reached_round2={w: bool((win(OUT, os.path.basename(c2[0]), w) or {}).get('reached')) for w in WIN} if c2 else {})
    s1 = json.load(open(os.path.join(E, 'results/method/slipout/tiedcov_summary.json')))['designs']; g2 = []   # gate 2: round-1 files read here = round-1 summary
    for p in built[:3]:
        c1 = sorted(glob.glob(R + f'tied_cov_split/{p}_gpu*'))
        for w, v in (s1.get(p, {}).get('mu_req') or {}).items():
            x = win(OUT1, os.path.basename(c1[0]), w) if c1 else None
            g2.append(dict(design=p, window=w, ok=v is None or (x is not None and abs(x['mu'] - v) <= 1e-12)))
    gate2 = bool(g2) and all(x['ok'] for x in g2)
    n = len(rows); ended = sum(r['insertion_round2'] in ('NORMAL', 'stopped') for r in rows.values()); nv = sum(r['has_value'] for r in rows.values())
    verdict = '無法判定' if not gate2 else '算不出' if ended < n / 2 else ('通過' if nv >= n / 2 else '不通過')
    out = dict(preregistration='results/method/slipout/TIEDCOV2_PREREGISTRATION.md', set=SET, n_designs=n, n_insertion_ended=ended, n_with_value=nv, gate2_round1_reread=gate2, verdict=verdict, designs=rows)
    json.dump(out, open(os.path.join(E, 'results/method/slipout/tiedcov2_summary.json'), 'w'), indent=1, ensure_ascii=False)
    print(json.dumps({k: out[k] for k in ('n_designs', 'n_insertion_ended', 'n_with_value', 'verdict')}, ensure_ascii=False))


if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 3)
