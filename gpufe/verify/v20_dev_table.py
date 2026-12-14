"""Table of the V20 tied-window comparisons, made from the report files only (no number is typed in).

Usage:  v20_dev_table.py <out name> <report name> [<report name> ...]
A report name is the part after 'v19_gpufe_' / 'v20_window_' (shell patterns are allowed).

For each name the program reads results/gpufe_verify/v2/v19_gpufe_<name>.json (the comparison with FEBio through
the verdict programs) and v20_window_<name>.json (the solver options of the run). It writes one row per run:
design, window, configuration, and gpufe / FEBio - 1 for mu_squeeze, N_total, the e05 peak and the drive moment,
plus the difference of the net push in N. Rows of one configuration are summarised (count, largest and mean
absolute difference). A run without an e04 read-out on both sides gets a row with the reason.
Development aid: it judges nothing.
"""
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, '..', '..', 'results', 'gpufe_verify', 'v2'))


def config(win):
    o = (win.get('prov') or {}).get('opts') or {}
    # the re-tie at the restart is read from what the run did (older reports have no 'retie_at' key)
    done = sorted({round(x['t'], 6) for x in (win.get('retie') or [])})
    return dict(penalty=o.get('auto_penalty_modulus', 'exact'), retie_at=done or 'none',
                points=o.get('contact_points', 'nodes'), delta=o.get('contact_delta', 'default'),
                other={k: v for k, v in o.items() if k not in (
                    'verbose', 'log_every', 'deterministic', 'auto_penalty_modulus', 'contact_points',
                    'contact_delta')})


def rel(a, b):
    return None if a is None or b is None or b == 0 else a / b - 1.0


def row(name):
    pc = os.path.join(OUT, 'v19_gpufe_%s.json' % name)
    pw = os.path.join(OUT, 'v20_window_%s.json' % name)
    out = dict(name=name)
    if not (os.path.exists(pc) and os.path.exists(pw)):
        out['reason'] = 'report missing'
        return out
    c = json.load(open(pc))
    w = json.load(open(pw))
    case = w.get('case') or c.get('case') or ''
    m = re.search(r'/(p\d+)[^/]*/w_([A-Za-z_]+)/', case)
    out.update(design=m.group(1) if m else None, window=m.group(2) if m else None, case=case,
               config=config(w), stop=w.get('stop'), same_time=c.get('same_time'))
    g4 = ((c.get('gpufe') or {}).get('e04') or {}).get('windows') or {}
    f4 = ((c.get('febio') or {}).get('e04') or {}).get('windows') or {}
    wn = out['window']
    bad = [s for s, d in (('gpufe', g4), ('FEBio', f4)) if not isinstance(d.get(wn), dict)
           or d[wn].get('mu_squeeze') is None]
    if bad:
        out['reason'] = 'no e04 read-out on %s: %s' % (
            ' and '.join(bad), str((g4 if bad[0] == 'gpufe' else f4).get(wn))[:120])
        return out
    g, f = g4[wn], f4[wn]
    g5 = (((c.get('gpufe') or {}).get('e05') or {}).get('windows') or {}).get(wn) or {}
    f5 = (((c.get('febio') or {}).get('e05') or {}).get('windows') or {}).get(wn) or {}
    out.update(
        febio=dict(mu_squeeze=f.get('mu_squeeze'), N_total=f.get('N_total'), net_push_N=f.get('net_push_N'),
                   t=f.get('t'), target_reached=f.get('target_reached'), M=f.get('M_at_target'),
                   e05_peak=f5.get('peak')),
        gpufe=dict(mu_squeeze=g.get('mu_squeeze'), N_total=g.get('N_total'), net_push_N=g.get('net_push_N'),
                   t=g.get('t'), target_reached=g.get('target_reached'), M=g.get('M_at_target'),
                   e05_peak=g5.get('peak')),
        same_target=g.get('target_reached') == f.get('target_reached'),
        rel=dict(mu_squeeze=rel(g.get('mu_squeeze'), f.get('mu_squeeze')), N_total=rel(g.get('N_total'), f.get('N_total')),
                 e05_peak=rel(g5.get('peak'), f5.get('peak')),
                 M=None if f.get('target_reached') else rel(g.get('M_at_target'), f.get('M_at_target'))),
        abs=dict(mu_squeeze=g.get('mu_squeeze') - f.get('mu_squeeze'), net_push_N=g.get('net_push_N') - f.get('net_push_N')))
    return out


def key(cfg):
    return 'penalty=%s retie=%s points=%s delta=%s%s' % (
        cfg['penalty'], cfg['retie_at'], cfg['points'], cfg['delta'],
        '' if not cfg['other'] else ' other=' + json.dumps(cfg['other'], sort_keys=True))


def pct(x):
    return '   n/a' if x is None else '%+6.2f' % (100 * x)


def main():
    out_name = sys.argv[1]
    names = []
    for a in sys.argv[2:]:
        hits = sorted(glob.glob(os.path.join(OUT, 'v19_gpufe_%s.json' % a)))
        names += [os.path.basename(h)[len('v19_gpufe_'):-5] for h in hits] or [a]
    rows = [row(n) for n in dict.fromkeys(names)]
    groups = {}
    for r in rows:
        if 'rel' in r:
            groups.setdefault(key(r['config']), []).append(r)
    summary = {}
    for k, rs in groups.items():
        s = dict(n=len(rs), windows=sorted('%s %s' % (r['design'], r['window']) for r in rs),
                 same_target_all=all(r['same_target'] for r in rs))
        for q in ('mu_squeeze', 'N_total', 'e05_peak', 'M'):
            v = [abs(r['rel'][q]) for r in rs if r['rel'][q] is not None]
            s[q] = dict(n=len(v), max_abs=max(v) if v else None, mean_abs=sum(v) / len(v) if v else None,
                        n_within_1pct=sum(x <= 0.01 for x in v), n_within_5pct=sum(x <= 0.05 for x in v))
        v = [abs(r['abs']['mu_squeeze']) for r in rs]
        s['mu_squeeze_abs_max'] = max(v)
        s['net_push_abs_max_N'] = max(abs(r['abs']['net_push_N']) for r in rs)
        summary[k] = s
    rep = dict(note='development table, no verdict; every number is read from the report files', rows=rows,
               summary=summary)
    p = os.path.join(OUT, 'v20_dev_table_%s.json' % out_name)
    json.dump(rep, open(p, 'w'), indent=1)
    for k in sorted(groups):
        print('\n' + k)
        print('  design window     mu_sq%   N%   e05%    M%   d_push_N  d_mu      FEBio_mu  same_target')
        for r in sorted(groups[k], key=lambda r: (r['design'], r['window'])):
            print('  %-6s %-9s %s %s %s %s  %+8.3f %+9.5f  %.5f   %s' % (
                r['design'], r['window'], pct(r['rel']['mu_squeeze']), pct(r['rel']['N_total']),
                pct(r['rel']['e05_peak']), pct(r['rel']['M']), r['abs']['net_push_N'], r['abs']['mu_squeeze'],
                r['febio']['mu_squeeze'], r['same_target']))
        s = summary[k]
        print('  n %d | mu_squeeze max %.2f %% mean %.2f %% within 1 %%: %d | N_total max %.2f %% | M max %s | '
              'd_mu max %.5f | d_push max %.3f N' % (
                  s['n'], 100 * s['mu_squeeze']['max_abs'], 100 * s['mu_squeeze']['mean_abs'],
                  s['mu_squeeze']['n_within_1pct'], 100 * s['N_total']['max_abs'],
                  'n/a' if s['M']['max_abs'] is None else '%.2f %%' % (100 * s['M']['max_abs']),
                  s['mu_squeeze_abs_max'], s['net_push_abs_max_N']))
    for r in rows:
        if 'rel' not in r:
            print('no row: %s (%s; stop %s)' % (r['name'], r.get('reason'), r.get('stop')))
    print(p)


if __name__ == '__main__':
    main()
