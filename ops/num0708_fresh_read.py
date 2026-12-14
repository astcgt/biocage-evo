"""Fresh e04 read (current methods/e04_dislocation.py) of both sides of two platform checks, so that neither side comes from an old cache:
  NUM-07  p062 sequential run (physio_rot) against the independent windows (physio_rot_split2)
  NUM-08  p062 and p002 static (physio_rot) against slow dynamic (physio_rot_dyn)
The live caches results/method/e04_rot and results/method/split are not read and not written. Per window: difference of mu_squeeze and of
one_face_slip_bound_mm (second minus first).
usage: python ops/num0708_fresh_read.py   -> results/method/numconv/num0708_fresh_read.json (read-outs in results/method/numconv/num0708_fresh/)"""
import os, sys, json, glob
for k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ.setdefault(k, '1')
E = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); R = os.path.join(os.path.dirname(E), 'biocage_simulation_test_oct2026', 'human_study', 'al_v2') + '/'
OUT = os.path.join(E, 'results/method/numconv/num0708_fresh'); sys.path[:0] = [E + '/methods', E + '/common']; os.makedirs(OUT, exist_ok=True)
import e04_dislocation as e4
def fresh(src):
    o = os.path.join(OUT, src.replace('/', '__') + '.json')
    if not os.path.exists(o):
        try: e4.main(R + src, o)
        except Exception as ex: print('ERR', src, repr(ex)[:200], flush=True); return {}
    w = json.load(open(o)).get('windows') or {}
    return w if isinstance(w, dict) else {x['name']: x for x in w}
def row(a, b, wn):
    x, y = a.get(wn) or {}, b.get(wn) or {}
    g = lambda d, k: d.get(k)
    dm = None if g(x, 'mu_squeeze') is None or g(y, 'mu_squeeze') is None else y['mu_squeeze'] - x['mu_squeeze']
    ds = None if g(x, 'one_face_slip_bound_mm') is None or g(y, 'one_face_slip_bound_mm') is None else y['one_face_slip_bound_mm'] - x['one_face_slip_bound_mm']
    return dict(window=wn, reached=(g(x, 'target_reached'), g(y, 'target_reached')), M=(g(x, 'M_at_target'), g(y, 'M_at_target')), mu=(g(x, 'mu_squeeze'), g(y, 'mu_squeeze')), d_mu=dm,
                slip=(g(x, 'one_face_slip_bound_mm'), g(y, 'one_face_slip_bound_mm')), d_slip=ds)
out = {}
for p, st, dy in (('p062', 'physio_rot/p062_gpu3', 'physio_rot_dyn/p062_gpu2'), ('p002', 'physio_rot/p002_gpu4', 'physio_rot_dyn/p002_gpu3')):
    a, b = fresh(st), fresh(dy); out['NUM-08 ' + p] = [row(a, b, wn) for wn in sorted(set(a) | set(b))]; print('done NUM-08', p, flush=True)
seq = fresh('physio_rot/p062_gpu3'); spl = {}
for w in sorted(glob.glob(R + 'physio_rot_split2/p062*/w_*')):
    if os.path.exists(w + '/case.xplt'): spl.update(fresh(os.path.relpath(w, R)))
out['NUM-07 p062 sequential vs split'] = [row(seq, spl, wn) for wn in sorted(set(seq) | set(spl))]
summ = {k: dict(max_abs_d_mu=max(abs(r['d_mu']) for r in rows if r['d_mu'] is not None), max_abs_d_slip_mm=max(abs(r['d_slip']) for r in rows if r['d_slip'] is not None),
                max_rel_d_mu=max(abs(r['d_mu']) / abs(r['mu'][0]) for r in rows if r['d_mu'] is not None and r['mu'][0]), max_rel_d_slip=max(abs(r['d_slip']) / abs(r['slip'][0]) for r in rows if r['d_slip'] is not None and r['slip'][0]),
                all_reached=all(all(r['reached']) for r in rows), n_windows=len(rows)) for k, rows in out.items()}
import time
json.dump(dict(generated=time.strftime('%Y-%m-%dT%H:%M'), note='both sides read with the current e04 program; second minus first', summary=summ, rows=out), open(os.path.join(E, 'results/method/numconv/num0708_fresh_read.json'), 'w'), indent=1)
print(json.dumps(summ, indent=1))
for k, rows in out.items():
    print(k)
    for r in rows: print('  ', r['window'], 'reached', r['reached'], 'mu', [None if v is None else round(v, 4) for v in r['mu']], 'd_mu', None if r['d_mu'] is None else round(r['d_mu'], 4), 'slip', [None if v is None else round(v, 4) for v in r['slip']], 'd_slip', None if r['d_slip'] is None else round(r['d_slip'], 4))
