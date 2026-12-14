"""Check that the stored split-window tied read-outs agree with the CURRENT read programs: fresh e05 (compression) and e04 (dislocation) read
of every split-window source that results/method/split/best_by_design_merged.json uses, compared with the stored values (e05: peak, evaluation
time, reached; e04: every numeric / flag leaf the two records share). The live caches are not written.
usage: python ops/split_cache_recheck.py   -> results/method/numconv/split_cache_recheck.json (fresh read-outs in results/method/numconv/split_cache_fresh/)"""
import os, sys, json
for k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ.setdefault(k, '1')
from concurrent.futures import ProcessPoolExecutor
E = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); R = os.path.join(os.path.dirname(E), 'biocage_simulation_test_oct2026', 'human_study', 'al_v2') + '/'
OUT = os.path.join(E, 'results/method/numconv/split_cache_fresh'); sys.path[:0] = [E + '/methods', E + '/common']


def one(job):
    p, wn, src = job; name = src.replace('/', '__'); r = dict(design=p, window=wn, source=src)
    for tag, mod in (('e05', 'e05_compression'), ('e04', 'e04_dislocation')):
        o = os.path.join(OUT, name + '.' + tag + '.json')
        if not os.path.exists(o):
            try: __import__(mod).main(R + src, o)
            except Exception as ex: r[tag + '_err'] = repr(ex)[:200]
    return r


def leaves(o, pre=''):
    if isinstance(o, dict):
        for k, v in o.items(): yield from leaves(v, pre + '/' + str(k))
    elif isinstance(o, (int, float)) and not isinstance(o, bool): yield pre, float(o)
    elif isinstance(o, bool) or o is None or isinstance(o, str): yield pre, o


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True); b = json.load(open(E + '/results/method/split/best_by_design_merged.json')); c = json.load(open(E + '/results/method/split/comp_by_design_merged.json'))
    jobs = sorted({(p, wn, r['source']) for p, d in b.items() for wn, r in d.items() if isinstance(r, dict) and r.get('source') and '/w_' in r['source']})
    print(len(jobs), 'split-window sources', flush=True)
    with ProcessPoolExecutor(2) as ex: res = list(ex.map(one, jobs))
    out = dict(n=len(jobs), errors=[r for r in res if any(k.endswith('_err') for k in r)], e05=[], e04=[])
    for p, wn, src in jobs:
        name = src.replace('/', '__'); f5 = os.path.join(OUT, name + '.e05.json'); f4 = os.path.join(OUT, name + '.e04.json')
        if os.path.exists(f5):
            new = json.load(open(f5)); nw = (new.get('windows') or {}).get(wn) or {}; old = ((c.get(p) or {}).get('windows') or {}).get(wn) or {}
            if old.get('source') == src:
                out['e05'].append(dict(design=p, window=wn, source=src, peak_old=old.get('peak'), peak_new=nw.get('peak'), t_old=old.get('t_eval'), t_new=nw.get('t_eval'),
                                       reached_old=old.get('reached'), reached_new=nw.get('reached')))
        if os.path.exists(f4):
            new = json.load(open(f4)); nw = (new.get('windows') or {}).get(wn) if isinstance(new.get('windows'), dict) else None
            if nw is None and isinstance(new.get('windows'), list): nw = next((x for x in new['windows'] if x.get('name') == wn), None)
            old = b[p][wn]; ol = dict(leaves(old)); nl = dict(leaves(nw or {})); common = [k for k in nl if k in ol]
            dif = {k: (ol[k], nl[k]) for k in common if (isinstance(nl[k], float) and isinstance(ol[k], float) and abs(nl[k] - ol[k]) > 1e-9) or (not isinstance(nl[k], float) and nl[k] != ol[k])}
            out['e04'].append(dict(design=p, window=wn, source=src, n_common=len(common), n_diff=len(dif), diff=dict(list(dif.items())[:8])))
    d5 = [abs(x['peak_new'] - x['peak_old']) for x in out['e05'] if x['peak_new'] is not None and x['peak_old'] is not None]
    out['summary'] = dict(e05_compared=len(out['e05']), e05_max_abs_peak_diff=max(d5, default=None), e05_n_diff_gt_1e6=sum(v > 1e-6 for v in d5),
                          e05_reached_changed=sum(x['reached_old'] != x['reached_new'] for x in out['e05']),
                          e04_compared=len(out['e04']), e04_windows_with_diff=sum(x['n_diff'] > 0 for x in out['e04']), e04_min_common=min((x['n_common'] for x in out['e04']), default=None),
                          n_errors=len(out['errors']))
    import time; out['generated'] = time.strftime('%Y-%m-%dT%H:%M')
    json.dump(out, open(os.path.join(E, 'results/method/numconv/split_cache_recheck.json'), 'w'), indent=1); print(json.dumps(out['summary']), flush=True)
