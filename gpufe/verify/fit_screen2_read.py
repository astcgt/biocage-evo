"""Registered read of the second screen check (no solve): can gpufe settle designs as 'pass' of the friction verdict
without a FEBio run, with no unsafe settle, and do its under-reads stay inside the guards on designs that did not set
them? Registration: results/gpufe_verify/v2/GPUFE_SCREEN2_PREREGISTRATION.md. Constants and rule: fit_screen2_rule.py.
Rule (written before any run of a test design):
  window answer  = the gpufe run has a read-out (fit_read.py) at the same kind of evaluation point as FEBio's adopted
                   window (extension: the intact rotation 'ROM'; flexion: the target moment '1.5Nm').
  machine stop   = the run report's stop text names a device allocation, a CUDA error or a stop of the file system (and
                   a flexion run that found no snapshot because its extension run was a machine stop): void, one rerun
                   under the name + '_r2'; a second machine stop, or a run that was never started, is 'not run'.
  no answer      = any other stop, a time limit, no read-out, or another kind of evaluation point.
  design settled = both windows have an answer, the larger posterior displacement is below 0.45 - G_POST mm and the
                   larger horizontal displacement is below 1.0 - G_U mm. Every other design goes to FEBio.
  counted designs = test designs whose FEBio verdict is pass, grey or fail (an 'open' design has no FEBio answer for
                   one window: its other window is run and counts in the guard test; the design is not counted).
  unsafe settle  = a settled design whose FEBio verdict is not pass.
  under-read     = FEBio value - gpufe value of the window's own quantity (extension: posterior displacement; flexion:
                   horizontal displacement), each code at its own evaluation point; for every test window with a FEBio
                   value, a gpufe answer and a deck inside the scope (friction coefficient MU_SCOPE, read from the deck;
                   a window of another value is run and listed, not tested and not counted). Guard exceeded = an under-read above the
                   room of the window: the guard of its quantity (extension G_POST, flexion G_U) plus the distance of the
                   FEBio value above the limit, zero below the limit (amendment 1 of the registration: the guard is the
                   bound of the under-read at the limit). An over-read (gpufe above FEBio) never exceeds a guard.
Verdict, in this order: 不通過 when there is an unsafe settle; 不通過 when a guard is exceeded; 算不出 when a counted design
has a window 'not run'; 無法判定 when fewer than MIN_ANSWERED windows of one kind were tested against their guard; 通過
when the FEBio wall time of the settled designs (parent run + both windows, fit_cost.json) is more than NET_FACTOR times
the wall time of all gpufe runs of the group (void runs included; a run that left no report counts with its hard
time limit); 不通過 when it is not.
usage: python3 fit_screen2_read.py <name prefix> [group=test] [only=p026] [lane=<lane folder>]   -> fit_screen2_read_<prefix>.json
       python3 fit_screen2_read.py states <a|b|all> <lane folder> [prefix=scr2_] [group=test] [only=..]
              the states of the started windows in run order, WITHOUT values; exit 7 when the last BREAKER windows of a lane
              all ended without an answer for a cause other than the machine (the autopilot then starts no new run).
              A name listed in <lane folder>/HOLD_ACK.txt (one per line; written by hand after a HOLD, with the recorded
              note of the cause) is shown as 'acknowledged' and ends a row of windows without an answer.
       python3 fit_screen2_read.py selftest          (the rule on made-up rows: every outcome can be reached)"""
# preflight-env: /opt/tljh/user/bin/python3
import os, re, sys, json, numpy as np
from prov import AL, OUT, save
if __name__ != '__main__': raise SystemExit(0)
import fit_screen2_rule as R
from fit_screen2_rule import G_POST, G_U, LIM_POST, LIM_U, NET_FACTOR, MIN_ANSWERED, KIND, SHORT, QUANTITY, GUARD, run_state, window, settle, verdict, under_read
if sys.argv[1] == 'selftest': R.selftest(); print('selftest ok'); raise SystemExit(0)
kw = dict(prefix='scr2_', group='test', only='', lane=os.path.join(OUT, 'logs/screen2')); pos = []
for a in sys.argv[1:]:
    k, _, v = a.partition('=')
    if k in kw and _: kw[k] = v
    else: pos.append(a)
sp = json.load(open(os.path.join(OUT, 'fit_split.json'))); D = sp['designs']
jl = lambda f: json.load(open(f)) if os.path.exists(f) else None
rep_of = lambda t: (jl(os.path.join(OUT, f'v20_window_{t}.json')), jl(os.path.join(OUT, f'fit_read_{t}.json')))

if pos[0] == 'states':
    which, S = pos[1], pos[2]; pre = kw['prefix']; O = R.order(sp, kw['group'], [x for x in kw['only'].split(',') if x] or None); trip = False
    ackf = os.path.join(S, 'HOLD_ACK.txt'); ack = set(open(ackf).read().split()) if os.path.exists(ackf) else set()
    for nm, lane in (('a', O[0::2]), ('b', O[1::2])):
        if which not in (nm, 'all'): continue
        seq = []
        for p in lane:
            for w in R.run_windows(D[p]):
                t = f'{pre}{p}_{SHORT[w]}'; run, rd = rep_of(t)
                if run is None and not os.path.exists(os.path.join(S, t + '.done')): continue          # not started yet
                st = 'acknowledged' if t in ack else run_state(run, rd, KIND[w])[0]; seq.append(st); print(f'lane {nm} {t} {st} | stop: {str((run or {}).get("stop"))[:100]}')
        if R.breaker(seq): trip = True; print(f'lane {nm}: BREAKER, the last {R.BREAKER} windows ended without an answer')
    raise SystemExit(7 if trip else 0)

pre = pos[0]; grp = kw['group']; O = R.order(sp, grp, [x for x in kw['only'].split(',') if x] or None)
cost = {r['design']: r for r in json.load(open(os.path.join(OUT, 'fit_cost.json')))['rows']}; HARD = dict(extension=2700.0, flexion=3300.0)
rows = []; wins = []; gp_wall = 0.0; n_runs = 0
for p in O:
    d = D[p]; st = {}; ext_first = None; rw = R.run_windows(d)
    for w in ('extension', 'flexion'):
        fw = d['windows'][w]; tag = f'{pre}{p}_{SHORT[w]}'
        if w not in rw: st[w] = ('no reference', None, None); continue
        pair = [rep_of(t) for t in (tag, tag + '_r2')]
        for t, (run, _) in zip((tag, tag + '_r2'), pair):
            if run is not None: gp_wall += float(run.get('total_wall_s') or 0); n_runs += 1
            elif os.path.exists(os.path.join(kw['lane'], t + '.done')): gp_wall += HARD[w]; n_runs += 1
        first = run_state(pair[0][0], pair[0][1], KIND[w]); second = run_state(pair[1][0], pair[1][1], KIND[w])
        if w == 'extension': ext_first = first[0]
        st[w] = window(first, second, upstream_machine=(w == 'flexion' and ext_first == 'machine stop'))
        q = QUANTITY[w]; gv = st[w][1] if w == 'extension' else st[w][2]
        mu = sorted(set(re.findall(r'<fric_coeff[^>]*>([^<]+)<', open(os.path.join(AL, fw['deck'])).read())))
        wn = dict(design=p, window=w, state=st[w][0], quantity=q, febio=fw[q], gpufe=gv, febio_point=fw['eval_point'], febio_verdict=d['verdict'], deck_set=fw['set'], friction_coefficient=mu, in_scope=(mu == [R.MU_SCOPE]),
                  stop=[str(run.get('stop'))[:80] for run, _ in pair if run is not None])
        wn['under_read'] = under_read(wn); wn['guard'] = GUARD[w]; wn['room'] = None if wn['febio'] is None else R.room(wn); wins.append(wn)
    e, f = st['extension'], st['flexion']; both = e[1] is not None and f[1] is not None
    rows.append(dict(design=p, family=R.family(d), febio_verdict=d['verdict'], ext_state=e[0], fle_state=f[0], gpufe_post_max=max(e[1], f[1]) if both else None,
                     gpufe_u_h_max=max(e[2], f[2]) if both else None, settled=settle(e, f), febio_design_wall_s=(cost.get(p) or {}).get('febio_design_wall_s'),
                     febio_design_core_h=(cost.get(p) or {}).get('febio_design_core_h')))
cnt = [r for r in rows if r['febio_verdict'] in ('pass', 'grey', 'fail')]; S = [r for r in cnt if r['settled']]
fw_settled = float(sum(r['febio_design_wall_s'] or 0 for r in S)); fw_all = float(sum(r['febio_design_wall_s'] or 0 for r in cnt))
v, why = verdict(rows, wins, fw_settled, gp_wall); over, ntest = R.guard_test(wins)


def stats(w):
    T = [x for x in wins if x['window'] == w and x['under_read'] is not None]
    if not T: return None
    u = np.array([x['under_read'] for x in T]); k = int(u.argmax()); lim = LIM_POST if w == 'extension' else LIM_U
    m = np.array([x['room'] - x['under_read'] for x in T]); j = int(m.argmin())
    return dict(n=len(T), guard=GUARD[w], largest_under_read=float(u.max()), largest_under_read_design=T[k]['design'], largest_under_read_febio=T[k]['febio'],
                smallest_margin=float(m.min()), smallest_margin_design=T[j]['design'], smallest_margin_febio=T[j]['febio'], n_febio_above_limit=sum(1 for x in T if x['febio'] > lim),
                largest_under_read_below_limit=(lambda L: float(max(L)) if L else None)([x['under_read'] for x in T if x['febio'] <= lim]), median=float(np.median(u)), largest_over_read=float(max(0.0, -u.min())),
                n_febio_within_0p15_of_limit=sum(1 for x in T if abs(x['febio'] - lim) <= 0.15), by_family={k2: sum(1 for x in T if D[x['design']] and R.family(D[x['design']]) == k2) for k2 in ('g56', 'mu03', 'mu03N', 'physio', 'other')})


summ = dict(counted=len(cnt), settled=len(S), settled_share=len(S) / max(len(cnt), 1), settled_by_febio_verdict={k: sum(1 for r in S if r['febio_verdict'] == k) for k in ('pass', 'grey', 'fail')},
            settled_by_family={k: sum(1 for r in S if r['family'] == k) for k in ('g56', 'mu03', 'mu03N', 'physio', 'other')},
            febio_pass_counted=sum(1 for r in cnt if r['febio_verdict'] == 'pass'), unsafe=[r['design'] for r in S if r['febio_verdict'] != 'pass'], guard_exceeded=over, guard_tested=ntest,
            both_windows_answered=sum(1 for r in cnt if r['ext_state'] == 'answer' and r['fle_state'] == 'answer'), window_states={k: sum(1 for w in wins if w['state'] == k) for k in sorted({w['state'] for w in wins})},
            febio_wall_settled_s=fw_settled, febio_wall_counted_s=fw_all, gpufe_wall_all_runs_s=gp_wall, gpufe_runs=n_runs, net_wall_saved_s=fw_settled - gp_wall,
            febio_core_h_settled=float(sum(r['febio_design_core_h'] or 0 for r in S)), gpufe_core_h_all_runs=gp_wall / 3600.0,
            under_read_extension_post=stats('extension'), under_read_flexion_u_h=stats('flexion'), not_counted=[r['design'] for r in rows if r['febio_verdict'] not in ('pass', 'grey', 'fail')],
            out_of_scope=[f"{w['design']} {w['window']} (friction coefficient {w['friction_coefficient']})" for w in wins if not w['in_scope']])
assert not any(r['febio_verdict'] in ('pass', 'grey', 'fail') for r in rows for w in wins if w['design'] == r['design'] and not w['in_scope']), 'a counted design has a window outside the scope: the rule has no reading for it'
for r in rows: print(f"{r['design']} {r['family']:6s} FEBio {r['febio_verdict']:5s} ext {r['ext_state']:12s} fle {r['fle_state']:12s} post_max {r['gpufe_post_max']} u_h_max {r['gpufe_u_h_max']} -> {'SETTLED' if r['settled'] else 'to FEBio'}")
print(json.dumps(summ, indent=1)); print('verdict', v, '|', why)
print(save(f'fit_screen2_read_{pre}', dict(prefix=pre, group=grp, constants=dict(G_POST=G_POST, G_U=G_U, LIM_POST=LIM_POST, LIM_U=LIM_U, NET_FACTOR=NET_FACTOR, MIN_ANSWERED=MIN_ANSWERED, MU_SCOPE=R.MU_SCOPE),
                                              verdict=v, why=why, summary=summ, designs=rows, windows=wins)))
