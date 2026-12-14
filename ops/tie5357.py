"""TIE5357 (pre-registration results/method/fric/TIE5357_PREREGISTRATION.md): platform pending items 53 (tie re-formed at a restart) and 57 (penalty x2),
tied configuration, FEBio against FEBio. The verdict chain does not read these sets.
  gate53 <design>   build gate of arm C: pilot_tie53c/<design>/case.feb against tied_cov_split/<design> (exit 1 when it fails)
  gate57            build gate of arm P: pilot_tie57/p000 against tied_cov_split/p000 with the penalty 20.0 written back to 10.0
  read              read-outs (methods/e04_dislocation.py main, as ops/tiedcov_read.py), gates 2 and 3, verdicts -> results/method/fric/tie5357_readout.json
usage: python ops/tie5357.py gate53 p000 | gate57 | read"""
import os, sys, re, json, glob, subprocess
E = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); R = os.path.join(os.path.dirname(E), 'biocage_simulation_test_oct2026', 'human_study', 'al_v2') + '/'
OUT = os.path.join(E, 'results/method/fric/tie5357'); TC = os.path.join(E, 'results/method/slipout/tiedcov')
DESIGNS = ('p000', 'p131'); CTRL = {'p000': 'tied_cov_split/p000_gpu5', 'p131': 'tied_cov_split/p131_gpu6'}
WIN = ('flexion', 'extension', 'LB_right', 'LB_left', 'AR_left', 'AR_right')
REL53 = 0.02; ABS57 = 0.005


def lc(txt, i):
    m = re.search(r'<loadcurve id="%d"[^>]*>(.*?)</loadcurve>' % i, txt)
    return [tuple(float(v) for v in p.split(',')) for p in re.findall(r'<point>([^<]*)</point>', m.group(1))] if m else None


def lc_same_3_to_4(a, b):
    f = lambda pts, t: next((y0 + (y1 - y0) * (t - x0) / (x1 - x0) for (x0, y0), (x1, y1) in zip(pts, pts[1:]) if x0 <= t <= x1 and x1 > x0), None)
    return all(abs(f(a, t) - f(b, t)) < 1e-12 for t in (3.0, 3.25, 3.5, 3.75, 4.0) if f(a, t) is not None and f(b, t) is not None) and all(f(a, t) is not None for t in (3.5, 4.0))


def gate53(p):
    a = open(R + f'pilot_tie53c/{p}/case.feb').read(); b = open(R + f'tied_cov_split/{p}/case.feb').read()
    errs = []
    ia, ib = a.find('<LoadData>'), b.find('<LoadData>')
    if a[:ia] != b[:ib]: errs.append('content before LoadData differs')
    strip = lambda s: s.replace('<plot_level>PLOT_STEP_FINAL</plot_level>', '').rstrip()
    sa = a[a.find('<Step name="distract"'):a.find('<Step name="physio_flexion"')]; sb = b[b.find('<Step name="distract"'):b.find('</febio_spec>')]
    if strip(sa) != strip(sb): errs.append('steps distract..physio_rot differ (after removing plot_level)')
    ids_a = set(int(x) for x in re.findall(r'<loadcurve id="(\d+)"', a)); ids_b = set(int(x) for x in re.findall(r'<loadcurve id="(\d+)"', b))
    if ids_b - ids_a != {23, 24, 25, 26, 27} or ids_a - ids_b: errs.append(f'load curve ids: only in arm C {sorted(ids_a - ids_b)}, only in control {sorted(ids_b - ids_a)}')
    for i in sorted(ids_a & ids_b):
        if i in (21, 22):
            if not lc_same_3_to_4(lc(a, i), lc(b, i)): errs.append(f'load curve {i} differs between t 3.0 and 4.0')
        elif lc(a, i) != lc(b, i): errs.append(f'load curve {i} differs')
    r = open(R + f'tied_cov_split/{p}/w_flexion/restart.feb').read()
    ga = re.search(r'<Step name="physio_flexion".*?prescribe_Ry lc="(\d+)">([^<]*)<', a); gr = re.search(r'<Step name="physio_flexion".*?prescribe_Ry lc="(\d+)">([^<]*)<', r)
    if not ga or not gr or float(ga.group(2)) != float(gr.group(2)): errs.append(f'flexion amplitude arm C {ga and ga.group(2)} vs restart {gr and gr.group(2)}')
    elif not lc_same_3_to_4(lc(a, int(ga.group(1))), lc(b, int(gr.group(1)))): errs.append('flexion drive curve differs between t 3.5 and 4.0')
    return errs


def gate57():
    errs = []
    back = lambda s: re.sub(r'(<penalty[^>]*>)20\.0(</penalty>)', r'\g<1>10.0\2', s)
    pairs = [('case.feb', 'case.feb')] + [(f'{w}/restart.feb', f'{w}/restart.feb') for w in sorted(os.path.basename(x) for x in glob.glob(R + 'tied_cov_split/p000/w_*'))]
    for fa, fb in pairs:
        a, b = R + 'pilot_tie57/p000/' + fa, R + 'tied_cov_split/p000/' + fb
        if not os.path.exists(a): errs.append(f'{fa} missing in arm P'); continue
        ta = open(a).read()
        if '>20.0</penalty>' not in ta and fa == 'case.feb': errs.append('no penalty 20.0 in arm P case.feb')
        if back(ta) != open(b).read(): errs.append(f'{fa} differs beyond the penalty')
    return errs


def e04(cd, tag):
    os.makedirs(OUT, exist_ok=True); o = os.path.join(OUT, tag + '.e04.json')
    if not os.path.exists(o):
        r = subprocess.run(['timeout', '1500', sys.executable, os.path.join(E, 'methods/e04_dislocation.py'), cd, o], capture_output=True, text=True, env=dict(os.environ, OMP_NUM_THREADS='2'))
        if r.returncode: open(os.path.join(OUT, tag + '.e04.err'), 'w').write(r.stderr[-3000:]); return None
    w = json.load(open(o)).get('windows') or {}
    return w if isinstance(w, dict) else {x['name']: x for x in w}


def pick(w, wn):
    x = (w or {}).get(wn)
    return dict(mu_squeeze=x.get('mu_squeeze'), N_total=x.get('N_total'), reached=bool(x.get('target_reached')), t=x.get('t'), posterior_rim_posterior_mm=x.get('posterior_rim_posterior_mm')) if isinstance(x, dict) else None


def c3rows(cd, tmax=3.5):
    rows = []; t = None
    for line in open(os.path.join(cd, 'C3pot.txt'), errors='ignore'):
        if line.startswith('*Time'): t = float(line.split('=')[1])
        elif t is not None and t <= tmax + 1e-9 and line[:1].isdigit(): rows.append((t, [float(v) for v in line.strip().split(',')[1:]]))
    return rows


def ended(cd):
    log = os.path.join(cd, 'case.log'); txt = open(log, errors='ignore').read()[-4000:] if os.path.exists(log) else ''
    return 'N O R M A L' in txt or 'E R R O R' in txt


def read():
    res = dict(preregistration='results/method/fric/TIE5357_PREREGISTRATION.md', gates={}, item53={}, item57={})
    # gate 2: the control read-outs are reproduced
    g2 = []
    for p in DESIGNS:
        w = e04(R + CTRL[p] + '/w_flexion', 'control_' + os.path.basename(CTRL[p]) + '__flexion')
        s = (json.load(open(os.path.join(TC, os.path.basename(CTRL[p]) + '__flexion.e04.json'))).get('windows') or {}).get('flexion', {})
        a, b = (pick(w, 'flexion') or {}).get('mu_squeeze'), s.get('mu_squeeze')
        g2.append(dict(design=p, stored=b, reread=a, ok=a is not None and b is not None and abs(a - b) < 1e-9))
    res['gates']['gate2_reread'] = g2; ok2 = all(x['ok'] for x in g2)
    # item 53
    verd = []
    for p in DESIGNS:
        cds = sorted(glob.glob(R + f'pilot_tie53c/{p}_gpu*')); row = dict(design=p, control=CTRL[p] + '/w_flexion')
        ctl = pick(e04(R + CTRL[p] + '/w_flexion', 'control_' + os.path.basename(CTRL[p]) + '__flexion'), 'flexion')
        arm = pick(e04(cds[0], 'armC_' + os.path.basename(cds[0])), 'flexion') if cds and ended(cds[0]) else None
        row.update(arm_dir=os.path.relpath(cds[0], R) if cds else None, control_read=ctl, arm_read=arm)
        if cds:
            a, b = c3rows(cds[0]), c3rows(R + CTRL[p]); n = min(len(a), len(b))
            dev = max((abs(x - y) / max(abs(y), 1e-12) for (ta, ra), (tb, rb) in zip(a[:n], b[:n]) for x, y in zip(ra, rb) if abs(y) > 1e-9), default=None)
            row['gate3_insertion_rows'] = dict(n_arm=len(a), n_control=len(b), max_rel_dev=dev, ok=len(a) == len(b) and dev is not None and dev <= 1e-6)
        if not ctl or not arm or ctl.get('mu_squeeze') is None or arm.get('mu_squeeze') is None: row['verdict'] = '算不出'
        else:
            r = (arm['mu_squeeze'] - ctl['mu_squeeze']) / ctl['mu_squeeze']; row['rel_diff'] = r; row['verdict'] = '維持' if abs(r) <= REL53 else '不通過'
        verd.append(row['verdict']); res['item53'][p] = row
    res['item53']['verdict'] = '無法判定' if not ok2 else next(v for v in ('不通過', '算不出', '維持') if v in verd)
    # item 57
    cds = sorted(glob.glob(R + 'pilot_tie57/p000_gpu*')); rows = {}
    for wn in WIN:
        ctl = pick(e04(R + CTRL['p000'] + f'/w_{wn}', f'control_p000_gpu5__{wn}'), wn)
        arm = pick(e04(cds[0] + f'/w_{wn}', f'armP_{os.path.basename(cds[0])}__{wn}'), wn) if cds and ended(cds[0] + f'/w_{wn}') else None
        x = dict(control_read=ctl, arm_read=arm)
        if ctl and arm and ctl['mu_squeeze'] is not None and arm['mu_squeeze'] is not None:
            x['abs_diff'] = arm['mu_squeeze'] - ctl['mu_squeeze']; x['rel_diff'] = x['abs_diff'] / ctl['mu_squeeze'] if ctl['mu_squeeze'] else None
            x['both_reached'] = ctl['reached'] and arm['reached']
        rows[wn] = x
    both = [w for w, x in rows.items() if x.get('both_reached')]
    term = max((abs(rows[w]['abs_diff']) for w in both), default=None)
    res['item57'] = dict(arm_dir=os.path.relpath(cds[0], R) if cds else None, windows=rows, both_reached=both, budget_term_abs=term,
                         budget_term_rel=max((abs(rows[w]['rel_diff']) for w in both if rows[w].get('rel_diff') is not None), default=None),
                         verdict='無法判定' if not ok2 else ('算不出' if len(both) < 3 else ('通過' if term <= ABS57 else '不通過')))
    json.dump(res, open(os.path.join(E, 'results/method/fric/tie5357_readout.json'), 'w'), indent=1, ensure_ascii=False)
    print(json.dumps(dict(gate2=ok2, item53=res['item53']['verdict'], item57=res['item57']['verdict'], term=term), ensure_ascii=False))


if __name__ == '__main__':
    c = sys.argv[1]
    if c == 'gate53': e = gate53(sys.argv[2]); print('GATE53', sys.argv[2], 'OK' if not e else 'FAIL', e); sys.exit(1 if e else 0)
    if c == 'gate57': e = gate57(); print('GATE57 OK' if not e else 'GATE57 FAIL', e); sys.exit(1 if e else 0)
    if c == 'read': read()
