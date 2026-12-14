"""Read-out of REL56: increment cap of the C3 release step on three step-release designs (pre-registration results/method/fric/REL56_PREREGISTRATION.md;
PI pending item 56, option 甲). Arms per design: b (production cap 0.05, the production run again), d (cap 0.0125), e (cap 0.005); platform sets
human_study/al_v2/pilot_rel56<arm>/<design> (parent) and pilot_rel56<arm>r/<design> (windows, keys of the stored verdict set pilot_mu03r).

The verdict number is computed as ops/fric_compare.py computes it for results/method/fric/verdicts.json (same functions, copied, not imported, because
fric_compare.py is a script with module-level work): e04 (methods/e04_dislocation.py) gives target_reached and the cage translation at the 1.5 N m state;
posterior = -u[0], any-direction = hypot(u[0], u[1]); when the window does not transmit 1.5 N m the read-out is taken at the intact-ROM rotation of
the window (at_intact_rom below). Gate 1: the same code applied to the STORED windows (pilot_mu03r/<design>) must reproduce the stored verdict
numbers to 1e-9 mm, else the read-out is void.
Per parent also the slip at t 3.5 (cage minus C4 endplate mean displacement, node logs), as in ops/rel49_read.py.
usage: python ops/rel56_read.py [--gate]      -> results/method/fric/rel56_readout.json  (--gate: only gate 1, on the stored windows)"""
import os, sys, re, json, glob, subprocess, numpy as np
EV = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); PL = os.path.join(os.path.dirname(EV), 'biocage_simulation_test_oct2026'); A = os.path.join(PL, 'human_study/al_v2')
OUT = os.path.join(EV, 'results/method/fric'); E04 = os.path.join(OUT, 'rel56_e04')
DESIGNS = ('p077', 'p105', 'p062'); ARMS = ('b', 'd', 'e'); WINS = ('extension', 'flexion'); U, GREY_LO, GREY_HI, LIM_ANY = 0.031, 0.45, 0.55, 1.0
sys.path.insert(0, os.path.join(EV, 'methods')); import e03_mu_req as e3, e04_dislocation as e4
INTACT = dict(flexion=0.1009, extension=0.1286, LB_right=0.0713, LB_left=0.0717, AR_left=0.0905, AR_right=0.0907)   # ops/fric_compare.py


def at_intact_rom(cd, wn):                                   # copy of ops/fric_compare.py at_intact_rom (2026-12-14)
    sch = json.load(open(os.path.join(cd, 'physio_schedule.json'))); w = sch['windows'][0]
    br = e3.target_bracket(cd, sch)[wn]; c3 = e4.read_log(os.path.join(cd, 'C3pot.txt')); cn = e4.read_log(os.path.join(cd, 'cage_nodes.txt')); c4 = e4.read_log(os.path.join(cd, 'C4_endplate_nodes.txt'))
    pts = []
    for t in br['valid_times']:
        th = float(np.linalg.norm(e4.nearest(c3, t)[0][2][3:6])); u = np.array(list(e4.nearest(cn, t)[0].values())).mean(0) - np.array(list(e4.nearest(c4, t)[0].values())).mean(0)
        pts.append((th, t, float(np.hypot(u[0], u[1])), float(-u[0])))
    R0 = INTACT[wn]; k = next((i for i, p in enumerate(pts) if p[0] >= R0), None)
    if k is None: return dict(rom_reached=False, rot_max_deg=np.degrees(pts[-1][0]) if pts else None, u_h_at_rom=pts[-1][2] if pts else None, post_at_rom=pts[-1][3] if pts else None)
    a, b = (pts[k - 1], pts[k]) if k > 0 else (pts[k], pts[k]); fr = (R0 - a[0]) / (b[0] - a[0]) if b[0] > a[0] else 0
    return dict(rom_reached=True, rot_max_deg=np.degrees(pts[-1][0]), t_rom=a[1] + fr * (b[1] - a[1]), u_h_at_rom=a[2] + fr * (b[2] - a[2]), post_at_rom=a[3] + fr * (b[3] - a[3]))


def window(wd, wn):
    """verdict number of one window, by the rule of ops/fric_compare.py"""
    log = os.path.join(wd, 'case.log')
    if not os.path.exists(log): return dict(status='not run')
    txt = open(log, errors='ignore').read()[-4000:]
    end = 'normal' if 'N O R M A L' in txt else ('error' if 'E R R O R' in txt else 'unended')
    stop = [f for f in ('TIME_CAP_' + wn, 'INTERRUPTED_not_rerun_' + wn) if os.path.exists(os.path.join(os.path.dirname(wd), f))]
    # 2026-12-14 10:4x (audit D-20261214-4, before any arm was read): the registration counts a window stopped by the 6-hour cap, by the watchdog, or
    # interrupted as 'cannot be computed' (算不出), and fric_compare.py reads only windows with an end line. Such a window gets no read-out and no cache file.
    if end == 'unended' or stop or 'watchdog' in txt:
        return dict(status='算不出', end=end, stops=stop, watchdog='watchdog' in txt)
    o = os.path.join(E04, os.path.relpath(wd, A).replace('/', '__') + '.json'); os.makedirs(E04, exist_ok=True)
    if not os.path.exists(o):
        r = subprocess.run(['timeout', '1500', sys.executable, os.path.join(EV, 'methods/e04_dislocation.py'), wd, o], capture_output=True, text=True)
        if r.returncode or not os.path.exists(o): return dict(status='read error', end=end, stops=stop, err=(r.stderr or r.stdout)[-300:])
    x = json.load(open(o))['windows']; x = x.get(wn) if isinstance(x, dict) else None
    if not isinstance(x, dict): return dict(status='no state', end=end, stops=stop, note=str(x)[:80])
    u = x['cage_translation_tied_mm']; row = dict(end=end, stops=stop, fric_reached=bool(x['target_reached']), fric_posterior_mm=-u[0], fric_translation_mm=float(np.hypot(u[0], u[1])))
    try: row.update(at_intact_rom(wd, wn))
    except Exception as ex: row['rom_error'] = str(ex)[:120]
    ev = '1.5Nm' if row['fric_reached'] else ('ROM' if row.get('rom_reached') else None)
    post, uh = (row['fric_posterior_mm'], row['fric_translation_mm']) if ev == '1.5Nm' else ((row.get('post_at_rom'), row.get('u_h_at_rom')) if ev == 'ROM' else (None, None))
    cls = None if ev is None else ('fail' if (uh > LIM_ANY or post > GREY_HI) else ('grey' if post >= GREY_LO else 'pass'))
    row.update(status='read' if ev else 'no evaluation point', eval_point=ev, posterior_mm=post, any_direction_mm=uh, window_class=cls)
    return row


def parent_slip(d):
    def nl(p):
        out, t, acc = {}, None, []
        for line in open(p):
            if line.startswith('*Time'):
                if t is not None and acc: out[t] = np.mean(acc, 0)
                t = float(line.split('=')[1]); acc = []
            elif line[:1].isdigit(): acc.append([float(v) for v in line.split(',')[1:4]])
        if t is not None and acc: out[t] = np.mean(acc, 0)
        return out
    if not d or not os.path.exists(os.path.join(d, 'cage_nodes.txt')): return dict(missing=True)
    cg, c4 = nl(os.path.join(d, 'cage_nodes.txt')), nl(os.path.join(d, 'C4_endplate_nodes.txt')); ts = sorted(t for t in cg if t <= 3.5 + 1e-6); t = ts[-1]
    return dict(run_dir=os.path.relpath(d, os.path.dirname(PL)), t_last=t, reached=bool(abs(t - 3.5) < 1e-6), slip=[float(v) for v in cg[t] - c4[t]])


def gate1():
    V = json.load(open(os.path.join(OUT, 'verdicts.json'))); res = {}
    for p in DESIGNS:
        for w in WINS:
            s = V[p]['windows'][w]; assert s['set'] == 'pilot_mu03r', (p, w, s['set'])
            r = window(os.path.join(A, 'pilot_mu03r', s['case_dir'], 'w_' + w), w)
            want = s['post_at_1p5Nm'] if s['eval_point'] == '1.5Nm' else s['post_at_rom']
            res[f'{p} {w}'] = dict(stored_eval_point=s['eval_point'], stored=want, read_eval_point=r.get('eval_point'), read=r.get('posterior_mm'),
                                   ok=(r.get('eval_point') == s['eval_point'] and r.get('posterior_mm') is not None and abs(r['posterior_mm'] - want) <= 1e-9))
    return dict(ok=all(v['ok'] for v in res.values()), rows=res)


if __name__ == '__main__':
    g = gate1(); print('gate 1', 'PASS' if g['ok'] else 'FAIL', json.dumps(g['rows'])[:600])
    if '--gate' in sys.argv: sys.exit(0 if g['ok'] else 1)
    rep = dict(gate1=g, thresholds=dict(U_mm=U, grey=[GREY_LO, GREY_HI], any_direction_mm=LIM_ANY), designs={})
    for p in DESIGNS:
        d = dict(stored={w: g['rows'][f'{p} {w}'] for w in WINS}, arms={})
        for k in ARMS:
            pd = sorted(glob.glob(os.path.join(A, f'pilot_rel56{k}/{p}_gpu*')))
            d['arms'][k] = dict(parent=parent_slip(pd[0] if pd else None), windows={w: window(os.path.join(A, f'pilot_rel56{k}r', p, 'w_' + w), w) for w in WINS})
        # gate 2 (registration): the b deck must be byte-identical to the stored production parent, else the b arm is void and the design is 算不出
        sb = sorted(glob.glob(os.path.join(A, f'pilot_mu03/{p}_gpu*/case.feb'))); bb = os.path.join(A, f'pilot_rel56b/{p}/case.feb')
        d['gate2_b_deck_identical'] = bool(sb and os.path.exists(bb) and open(sb[0], 'rb').read() == open(bb, 'rb').read())
        if not d['gate2_b_deck_identical']:
            for w in WINS: d['arms']['b']['windows'][w] = dict(status='算不出', note='gate 2: b deck differs from the stored parent')
        P = lambda k, w: d['arms'][k]['windows'][w].get('posterior_mm')
        cmp = {}
        for w in WINS:
            b_, d_, e_ = P('b', w), P('d', w), P('e', w)
            diff = lambda x, y: None if x is None or y is None else abs(x - y)
            c = dict(b_minus_stored=diff(b_, g['rows'][f'{p} {w}']['stored']), d_minus_b=diff(d_, b_), e_minus_b=diff(e_, b_), e_minus_d=diff(e_, d_),
                     classes={k: d['arms'][k]['windows'][w].get('window_class') for k in ARMS})
            if None in (c['d_minus_b'], c['e_minus_b']): c['label'] = '算不出'
            elif max(c['d_minus_b'], c['e_minus_b']) <= U: c['label'] = '穩定'
            elif c['e_minus_d'] <= U: c['label'] = '收斂中'
            else: c['label'] = '持續累積'
            cmp[w] = c
        S = lambda k: np.array(d['arms'][k]['parent']['slip']) if d['arms'][k]['parent'].get('reached') else None
        d['slip_t3p5_differences_mm'] = {f'{x}-{y}': (None if S(x) is None or S(y) is None else float(np.linalg.norm(S(x) - S(y)))) for x, y in (('d', 'b'), ('e', 'b'), ('e', 'd'))}
        d['comparisons'] = cmp; rep['designs'][p] = d
    labels = [c['label'] for d in rep['designs'].values() for c in d['comparisons'].values()]
    order = ['持續累積', '收斂中', '穩定']
    rep['n_comparisons'] = len(labels); rep['n_computed'] = sum(l != '算不出' for l in labels); rep['n_over_U'] = sum(l in ('收斂中', '持續累積') for l in labels)
    rep['verdict'] = ('無法判定' if not g['ok'] else ('算不出' if rep['n_computed'] < 4 else next(l for l in order if l in labels)))
    json.dump(rep, open(os.path.join(OUT, 'rel56_readout.json'), 'w'), indent=1, ensure_ascii=False)
    for p, d in rep['designs'].items(): print(p, json.dumps(d['comparisons'], ensure_ascii=False), d['slip_t3p5_differences_mm'])
    print('verdict', rep['verdict'], 'computed', rep['n_computed'], 'of', rep['n_comparisons'], 'over U', rep['n_over_U'])
