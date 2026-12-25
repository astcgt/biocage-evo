"""Registered read of the screen check (no solve): can gpufe settle designs as 'pass' of the friction verdict without a
FEBio run, with no unsafe settle? Registration: results/gpufe_verify/v2/GPUFE_SCREEN_PREREGISTRATION.md.
Rule (written before any run of a test design):
  window answer  = the gpufe run has a read-out (fit_read.py) at the same kind of evaluation point as FEBio's adopted
                   window (extension: the intact rotation 'ROM'; flexion: the target moment '1.5Nm').
  machine stop   = the run report's stop text names a device allocation or CUDA error (and a flexion run that found no
                   snapshot because its extension run was a machine stop): void, one rerun under the name + '_r2';
                   a second machine stop, or a run that was never started, is 'not run'.
  no answer      = any other stop, a time limit, no read-out, or another kind of evaluation point.
  design settled = both windows have an answer, the larger posterior displacement is below 0.45 - G_POST mm and the
                   larger horizontal displacement is below 1.0 - G_U mm. Every other design goes to FEBio.
  counted designs = test designs whose FEBio verdict is pass, grey or fail (an 'open' design has no FEBio answer for one
                   window: listed, not counted).
  unsafe settle  = a settled design whose FEBio verdict is not pass.
Verdict: 不通過 when there is an unsafe settle; else 算不出 when a counted design has a window 'not run'; else 通過 when the
FEBio wall time of the settled designs (parent run + both windows, fit_cost.json) is more than NET_FACTOR times the
wall time of all gpufe runs of the test designs (void runs included), and 不通過 when it is not.
Reported beside it, per window in the quantity its limit uses (extension: posterior displacement; flexion: horizontal
displacement): signed difference gpufe - FEBio, the largest under-read, the classes of both codes.
usage: python3 fit_screen_read.py <name prefix> [group=test]     -> results/gpufe_verify/v2/fit_screen_read_<prefix>.json
       python3 fit_screen_read.py selftest                       (the rule on made-up rows: every outcome can be reached)"""
# preflight-env: /opt/tljh/user/bin/python3
import os, re, sys, json, numpy as np
from prov import OUT, save
if __name__ != '__main__': raise SystemExit(0)
import fit_screen_rule as R
from fit_screen_rule import G_POST, G_U, LIM_POST, LIM_U, NET_FACTOR, KIND, SHORT, run_state, window, settle, verdict
if sys.argv[1] == 'selftest': R.selftest(); print('selftest ok'); raise SystemExit(0)

pre = sys.argv[1]; grp = 'test'
for a in sys.argv[2:]:
    if a.startswith('group='): grp = a[6:]
sp = json.load(open(os.path.join(OUT, 'fit_split.json'))); cost = {r['design']: r for r in json.load(open(os.path.join(OUT, 'fit_cost.json')))['rows']}
jl = lambda f: json.load(open(f)) if os.path.exists(f) else None
rows = []; wins = []; gp_wall = 0.0
for p in sp['groups'][grp]:
    d = sp['designs'][p]; st = {}; ext_first = None
    for w in ('extension', 'flexion'):
        fw = d['windows'][w]; tag = f'{pre}{p}_{SHORT[w]}'
        if fw is None: st[w] = ('no FEBio window', None, None); continue
        pair = [(jl(os.path.join(OUT, f'v20_window_{t}.json')), jl(os.path.join(OUT, f'fit_read_{t}.json'))) for t in (tag, tag + '_r2')]
        gp_wall += sum(float((r or {}).get('total_wall_s') or 0) for r, _ in pair)
        first = run_state(pair[0][0], pair[0][1], KIND[w]); second = run_state(pair[1][0], pair[1][1], KIND[w])
        if w == 'extension': ext_first = first[0]
        st[w] = window(first, second, upstream_machine=(w == 'flexion' and ext_first == 'machine stop'))
        q = 'post_mm' if w == 'extension' else 'u_h_mm'; gv = st[w][1] if w == 'extension' else st[w][2]
        wins.append(dict(design=p, window=w, state=st[w][0], quantity=q, febio=fw[q], gpufe=gv, diff=None if gv is None or fw[q] is None else gv - fw[q], febio_point=fw['eval_point'], febio_verdict=d['verdict'],
                         stop=[str((r or {}).get('stop'))[:80] for r, _ in pair if r is not None]))
    e, f = st['extension'], st['flexion']
    rows.append(dict(design=p, febio_verdict=d['verdict'], ext_state=e[0], fle_state=f[0], gpufe_post_max=None if not settle(e, f) and (e[1] is None or f[1] is None) else max(e[1], f[1]),
                     gpufe_u_h_max=None if (e[2] is None or f[2] is None) else max(e[2], f[2]), settled=settle(e, f), febio_design_wall_s=(cost.get(p) or {}).get('febio_design_wall_s')))
cnt = [r for r in rows if r['febio_verdict'] in ('pass', 'grey', 'fail')]; S = [r for r in cnt if r['settled']]
fw_settled = float(sum(r['febio_design_wall_s'] or 0 for r in S)); fw_all = float(sum(r['febio_design_wall_s'] or 0 for r in cnt))
v, why = verdict(rows, fw_settled, gp_wall)
def stats(sel):
    x = np.array([w['diff'] for w in wins if sel(w) and w['diff'] is not None])
    return None if not len(x) else dict(n=int(len(x)), median=float(np.median(x)), median_abs=float(np.median(abs(x))), min=float(x.min()), max=float(x.max()), largest_under_read=float(max(0.0, -x.min())))
summ = dict(counted=len(cnt), settled=len(S), settled_share=len(S) / max(len(cnt), 1), settled_by_febio_verdict={k: sum(1 for r in S if r['febio_verdict'] == k) for k in ('pass', 'grey', 'fail')},
            febio_pass_counted=sum(1 for r in cnt if r['febio_verdict'] == 'pass'), unsafe=[r['design'] for r in S if r['febio_verdict'] != 'pass'],
            both_windows_answered=sum(1 for r in cnt if r['ext_state'] == 'answer' and r['fle_state'] == 'answer'), window_states={k: sum(1 for w in wins if w['state'] == k) for k in sorted({w['state'] for w in wins})},
            febio_wall_settled_s=fw_settled, febio_wall_counted_s=fw_all, gpufe_wall_all_runs_s=gp_wall, net_wall_saved_s=fw_settled - gp_wall,
            diff_extension_post=stats(lambda w: w['window'] == 'extension'), diff_flexion_u_h=stats(lambda w: w['window'] == 'flexion'),
            not_counted=[r['design'] for r in rows if r['febio_verdict'] not in ('pass', 'grey', 'fail')])
for r in rows: print(f"{r['design']} FEBio {r['febio_verdict']:5s} ext {r['ext_state']:10s} fle {r['fle_state']:10s} post_max {r['gpufe_post_max']} u_h_max {r['gpufe_u_h_max']} -> {'SETTLED' if r['settled'] else 'to FEBio'}")
print(json.dumps(summ, indent=1)); print('verdict', v, '|', why)
save(f'fit_screen_read_{pre}', dict(prefix=pre, group=grp, constants=dict(G_POST=G_POST, G_U=G_U, LIM_POST=LIM_POST, LIM_U=LIM_U, NET_FACTOR=NET_FACTOR), verdict=v, why=why, summary=summ, designs=rows, windows=wins))
