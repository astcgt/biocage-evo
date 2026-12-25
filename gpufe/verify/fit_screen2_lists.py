"""Lane lists of the second screen check (no solve): which gpufe runs, under which names, with which options.
A design's windows are run when FEBio has a value for them at the registered kind of evaluation point
(fit_screen2_rule.run_windows): extension (name <prefix><design>_ext) on its whole deck with a snapshot at t 3.5,
flexion (name <prefix><design>_fle) resumed from that snapshot, or on its whole deck when the design has no extension
run. Options of every run: fit_screen2_rule.OPTIONS (the string of the tuning windows). Time limits: extension 2400 s,
flexion 3000 s. The line format is the one of the tuning-side runs of 2026-12-25 (checked by the mode 'check').
usage: python3 fit_screen2_lists.py order [prefix=scr2_] [group=test] [only=p026,p051]   prints the run order and the two lanes
       python3 fit_screen2_lists.py design <design> <list file> [prefix=..] [group=..]    the one or two runs of a design
       python3 fit_screen2_lists.py r2 <list file> [prefix=..] [group=..] [only=..]       one rerun (name + '_r2') of every
                                                                                         window whose first run was a machine stop
       python3 fit_screen2_lists.py check [prefix=..] [group=..] [only=..] [fresh=1]      before any run: every deck and every
              file of the FEBio window folder that the read-out needs exists; the two decks of a design are equal before the
              window step (a resumed flexion run is then the deck's own run); no counted design has a deck outside the scope
              of the guards (friction coefficient fit_screen2_rule.MU_SCOPE); the line format equals the stored tuning list;
              with fresh=1 no run report with the prefix exists yet. Exit 0 = all hold, 2 = not."""
# preflight-env: /opt/tljh/user/bin/python3
import os, re, sys, json
from prov import AL, OUT
import fit_screen2_rule as R
if __name__ != '__main__': raise SystemExit(0)
mode = sys.argv[1]; kw = dict(prefix='scr2_', group='test', only='', fresh='0'); pos = []
for a in sys.argv[2:]:
    k, _, v = a.partition('=')
    if k in kw and _: kw[k] = v
    else: pos.append(a)
pre, grp, only = kw['prefix'], kw['group'], [x for x in kw['only'].split(',') if x]
sp = json.load(open(os.path.join(OUT, 'fit_split.json'))); D = sp['designs']
deck = lambda p, w: os.path.join(AL, D[p]['windows'][w]['deck'])
snap = lambda name: os.path.join(OUT, 'runs', name, 'snap_t3.5.pt')
ext = lambda name, p: f"{name} {deck(p, 'extension')} 2400 {R.OPTIONS} snap=[3.5]"
fle = lambda name, p, src=None: f"{name} {deck(p, 'flexion')} 3000 {R.OPTIONS}" + (f' resume="{snap(src)}"' if src else '')


def lines(p, suffix=''):
    w = R.run_windows(D[p]); L = []
    if 'extension' in w: L.append(ext(f'{pre}{p}_ext{suffix}', p))
    if 'flexion' in w: L.append(fle(f'{pre}{p}_fle{suffix}', p, f'{pre}{p}_ext{suffix}' if 'extension' in w else None))
    return L


O = R.order(sp, grp, only or None)
if mode == 'order':
    print(json.dumps(dict(prefix=pre, group=grp, order=O, lane_a=O[0::2], lane_b=O[1::2], families={p: R.family(D[p]) for p in O}, runs=sum(len(lines(p)) for p in O))))
elif mode == 'design':
    p, out = pos[0], pos[1]; assert p in O, f'{p} is not in the run order of group {grp}'
    open(out, 'w').write(f'# second screen check, design {p}: written by fit_screen2_lists.py\n' + '\n'.join(lines(p)) + '\n')
elif mode == 'r2':
    out = pos[0]; jl = lambda f: json.load(open(f)) if os.path.exists(f) else None; L = ['# second screen check, reruns after a machine stop: written by fit_screen2_lists.py']
    st = lambda tag, w: R.run_state(jl(os.path.join(OUT, f'v20_window_{tag}.json')), jl(os.path.join(OUT, f'fit_read_{tag}.json')), R.KIND[w])[0]
    for p in O:
        w = R.run_windows(D[p]); e1 = st(f'{pre}{p}_ext', 'extension') if 'extension' in w else None; f1 = st(f'{pre}{p}_fle', 'flexion') if 'flexion' in w else None
        if e1 == 'machine stop':
            L.append(ext(f'{pre}{p}_ext_r2', p))
            if 'flexion' in w and f1 in ('machine stop', 'no snapshot', 'not started'): L.append(fle(f'{pre}{p}_fle_r2', p, f'{pre}{p}_ext_r2'))
        elif f1 == 'machine stop': L.append(fle(f'{pre}{p}_fle_r2', p, f'{pre}{p}_ext' if 'extension' in w else None))
    open(out, 'w').write('\n'.join(L) + '\n'); print('r2', len(L) - 1, 'runs ->', out)
elif mode == 'check':
    bad = []; NEED = ('case.feb', 'case.xplt', 'physio_schedule.json', 'C3pot.txt', 'cage_nodes.txt', 'C4_endplate_nodes.txt')
    for p in O:
        for w in R.run_windows(D[p]):
            cd = os.path.dirname(deck(p, w)); miss = [f for f in NEED if not os.path.exists(os.path.join(cd, f))]
            if miss: bad.append(f'{p} {w}: missing in the FEBio window folder: {miss}')
            if kw['fresh'] == '1' and any(os.path.exists(os.path.join(OUT, f'{k}_{pre}{p}_{R.SHORT[w]}.json')) for k in ('v20_window', 'fit_read')): bad.append(f'{p} {w}: a report with the name {pre}{p}_{R.SHORT[w]} exists already')
    # a flexion run resumed from the extension run of its design needs two decks that are equal before the window step
    def split(path):
        T = open(path).read().split('\n'); i = [k for k, l in enumerate(T) if '<Step name=' in l]
        return (T, []) if len(i) != 1 else (T[:i[0]] + T[i[0] + 1:], re.split(r'(?=<Step name=)', T[i[0]]))
    for p in O:
        if len(R.run_windows(D[p])) == 2:
            (a, sa), (b, sb) = split(deck(p, 'extension')), split(deck(p, 'flexion'))
            if a != b or len(sa) < 2 or len(sa) != len(sb) or sa[:-1] != sb[:-1]: bad.append(f'{p}: the extension deck and the flexion deck differ before the window step (a resumed flexion run would not be the deck\'s own run)')
    # a counted design must lie inside the scope of the guards (friction coefficient of its decks)
    for p in O:
        for w in R.run_windows(D[p]):
            mu = sorted(set(re.findall(r'<fric_coeff[^>]*>([^<]+)<', open(deck(p, w)).read())))
            if mu != [R.MU_SCOPE] and D[p]['verdict'] in ('pass', 'grey', 'fail'): bad.append(f'{p} {w}: friction coefficient {mu} is outside the scope and the design is counted')
            if mu != [R.MU_SCOPE]: print(f'outside the scope (listed, not tested, not counted): {p} {w}, friction coefficient {mu}')
    # the line format against the list that the tuning-side runs of 2026-12-25 were started from (same lambdas, other names)
    ref = os.path.join(OUT, 'logs/screen/tuning.txt')
    if os.path.exists(ref):
        old = [l for l in open(ref).read().splitlines() if l.startswith('dev_fit4_p039_')]; opre = pre; pre = 'dev_fit4_'
        if old != lines('p039'): bad.append('line format differs from the stored tuning list for p039: ' + repr(lines('p039')))
        pre = opre
    else: bad.append('stored tuning list not found: ' + ref)
    fams = {}
    for p in O: fams[R.family(D[p])] = fams.get(R.family(D[p]), 0) + 1
    print(f'check: {len(O)} designs, {sum(len(lines(p)) for p in O)} runs, families {fams}, first of lane a {O[0::2][:2]}, first of lane b {O[1::2][:2]}')
    for b in bad: print('NOT OK:', b)
    print('check holds' if not bad else f'check does NOT hold ({len(bad)})'); raise SystemExit(0 if not bad else 2)
else: raise SystemExit('mode: order, design, r2 or check')
