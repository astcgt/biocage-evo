"""Read-out of G56: process-G recompute of the 45 step-release designs (pre-registration results/method/fric/G56_PREREGISTRATION.md; PI pending
item 56, rule triggered by REL56). Platform sets: pilot_g56G/<design> (process-G parent, increment cap as pilot_mu03G), pilot_g56Gr/<design>
(full-Newton route-E windows), pilot_g56Grdt/<design> (one small-step window where the full-Newton window had no normal end); stage 1 also
pilot_g56Gd/<design> + pilot_g56Gdr/<design> (release_dtmax 0.025, physio_dt 0.0125). p014 reuses REL49 (pilot_rel49G, pilot_rel49Gr).

The verdict number per window is the one of ops/fric_compare.py, through the copy in ops/rel56_read.py (window(); REL56 gate 1 showed it reproduces
verdicts.json to 1e-9 mm). Gate 0 here repeats that check on every stored flexion / extension window of the 45 designs.
usage: python ops/g56_read.py gate0 | stage1 | stage2      -> results/method/fric/g56_readout.json (one key per part)"""
import os, sys, json, glob
from concurrent.futures import ThreadPoolExecutor
EV = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(EV, 'ops'))
import rel56_read as R
OUT = os.path.join(EV, 'results/method/fric'); R.E04 = os.path.join(OUT, 'g56_e04'); A = R.A
U = R.U; WINS = ('extension', 'flexion'); ORDER = {'fail': 0, 'grey': 1, 'pass': 2}
GATE = ('p077', 'p105', 'p062')
P1 = 'p139 p122 p112 p086 p148 p100 p142 p102 p117 p092 p026 p143 p014 p125 p135 p002 p076 p111 p063 p060 p113 p072 p081 p133 p065 p079'.split()
P2 = 'p132 p038 p078 p131 p146 p094 p124 p110 p067 p066 p036'.split()
P3 = 'p114 p145 p093 p051 p075'.split()
DESIGNS = list(GATE) + P1 + P2 + P3
assert len(DESIGNS) == 45 == len(set(DESIGNS))
FILE = os.path.join(OUT, 'g56_readout.json')


def stored(V, p, w):
    s = V[p]['windows'].get(w)
    if not s or not s.get('eval_point'): return None
    return dict(set=s['set'], case_dir=s['case_dir'], eval_point=s['eval_point'],
                posterior_mm=s['post_at_1p5Nm'] if s['eval_point'] == '1.5Nm' else s['post_at_rom'],
                any_direction_mm=s['u_h_at_1p5Nm'] if s['eval_point'] == '1.5Nm' else s['u_h_at_rom'])


def gate0(V):
    jobs = [(p, w) for p in DESIGNS for w in WINS if stored(V, p, w)]
    def one(pw):
        p, w = pw; s = stored(V, p, w); r = R.window(os.path.join(A, s['set'], s['case_dir'], 'w_' + w), w)
        ok = r.get('eval_point') == s['eval_point'] and r.get('posterior_mm') is not None and abs(r['posterior_mm'] - s['posterior_mm']) <= 1e-9
        return f'{p} {w}', dict(stored=s, read_eval_point=r.get('eval_point'), read=r.get('posterior_mm'), ok=ok)
    with ThreadPoolExecutor(8) as ex: rows = dict(ex.map(one, jobs))
    return dict(ok=all(v['ok'] for v in rows.values()), n=len(rows), n_ok=sum(v['ok'] for v in rows.values()), rows=rows)


def gwin(p, w, arm='G'):
    """process-G window of a design: full-Newton window if it has an evaluation point, else the small-step window (arm G only)"""
    if arm == 'G' and p == 'p014': full = os.path.join(A, 'pilot_rel49Gr', p, 'w_' + w)
    else: full = os.path.join(A, f'pilot_g56{arm}r', p, 'w_' + w)
    r = R.window(full, w); r['source'] = os.path.relpath(os.path.dirname(full), A)
    if arm == 'G' and r.get('eval_point') is None:
        s = R.window(os.path.join(A, 'pilot_g56Grdt', p, 'w_' + w), w); s['source'] = f'pilot_g56Grdt/{p}'; s['full_newton'] = r
        return s
    return r


def stage1():
    out, labels = {}, []
    for p in GATE:
        for w in WINS:
            g, d = gwin(p, w, 'G'), gwin(p, w, 'Gd')
            if 'full_newton' in g: g = g['full_newton']          # the gate compares the full-Newton windows of both arms only
            if g.get('eval_point') is None or d.get('eval_point') is None: c = dict(label='算不出')
            else:
                dp, da = abs(g['posterior_mm'] - d['posterior_mm']), abs(g['any_direction_mm'] - d['any_direction_mm'])
                c = dict(d_posterior_mm=dp, d_any_direction_mm=da, eval_points=[g['eval_point'], d['eval_point']], label='穩定' if max(dp, da) <= U else '超過 U')
            c.update(G=g, Gd=d); out[f'{p} {w}'] = c; labels.append(c['label'])
    n = sum(l != '算不出' for l in labels)
    verdict = '算不出' if n < 4 else ('通過' if all(l in ('穩定', '算不出') for l in labels) else '不通過')
    return dict(verdict=verdict, n_computed=n, n_over_U=labels.count('超過 U'), rows=out)


def stage2(V):
    rows, trans = {}, {}
    def one(p):
        ws = {w: gwin(p, w) for w in WINS}
        prod = {w: stored(V, p, w) for w in WINS}
        cls = None if any(ws[w].get('window_class') is None for w in WINS) else min((ws[w]['window_class'] for w in WINS), key=ORDER.get)
        diff = {w: (None if ws[w].get('posterior_mm') is None or not prod[w] else dict(
            posterior_mm=ws[w]['posterior_mm'] - prod[w]['posterior_mm'], any_direction_mm=ws[w]['any_direction_mm'] - prod[w]['any_direction_mm'],
            eval_points=[prod[w]['eval_point'], ws[w]['eval_point']])) for w in WINS}
        return p, dict(production_class=V[p]['verdict'], G_class=cls if cls else '算不出', G_windows=ws, production_windows=prod, G_minus_production=diff,
                       other_windows_kept=sorted(set(V[p]['windows']) - set(WINS)))
    with ThreadPoolExecutor(8) as ex: rows = dict(ex.map(one, DESIGNS))
    for p, d in rows.items(): k = f"{d['production_class']} -> {d['G_class']}"; trans[k] = trans.get(k, 0) + 1
    return dict(n=len(rows), n_computed=sum(d['G_class'] != '算不出' for d in rows.values()), transitions=trans, rows=rows)


if __name__ == '__main__':
    V = {k: x for k, x in json.load(open(os.path.join(OUT, 'verdicts.json'))).items() if not k.startswith('_')}
    rep = json.load(open(FILE)) if os.path.exists(FILE) else {}
    part = sys.argv[1]
    rep[part] = gate0(V) if part == 'gate0' else stage1() if part == 'stage1' else stage2(V)
    json.dump(rep, open(FILE, 'w'), indent=1, ensure_ascii=False, default=float)
    x = rep[part]; print(part, {k: v for k, v in x.items() if k != 'rows'})
