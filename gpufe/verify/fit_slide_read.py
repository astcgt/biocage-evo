"""Read-out of the look at the running slide (item 103 option A of the platform's pending decisions).
Question: in the extension window of one design whose cage slides out (FEBio), gpufe reads the posterior displacement at
the range-of-motion point far too low. Does a smaller increment in the slide, or another friction anchor, remove this
under-read? All runs start from the stored solver state of the registered full run at t = 3.5 (runner option resume).
Runs read (reports fit_read_<prefix><design>_<variant>.json of fit_read.py):
  main design:    base (no other option), g0010 / g0005 / g00025 (must points every 0.001 / 0.0005 / 0.00025 from t 3.60),
                  law (friction_anchor return_map_law), law_g0010 (both)
  control design: base, g0010 (a design without a slide-out: the setting must not move its read-out)
Quantity: posterior displacement post (mm) at the range-of-motion point, both codes read by fit_read.py.
Under-read = FEBio - gpufe. Verdict words, in this order, the first that holds:
  not computable  the base run of the main design has no answer, or fewer than two of the three increment runs have one
  void            the base run differs from the registered full run by more than TOL_BASE (resume does not reproduce it)
  passed          the smallest under-read of the variants is at most U_OK, it comes from an increment run, and the
                  control moved at most TOL_CTRL (control g0010 against control base). When it comes from a run with a
                  changed anchor the word is 'cannot be judged': no control run exists for a changed anchor
  not passed      the smallest under-read of the variants is at least U_HALF (less than half of the registered under-read
                  removed by any tested setting)
  cannot be judged  everything else
'passed' means 'a setting that removes the under-read in this window was found'; it is no verdict on the screen and on
no design. Registered use: results/gpufe_verify/v2/GPUFE_SLIDE_PREREGISTRATION.md (prefix slide_).
usage: python fit_slide_read.py prefix=slide_ main=p003 control=p038 regbase=scr2_p003_ext | selftest=1"""
# preflight-env: /opt/tljh/user/bin/python3
import os, sys, json
from prov import provenance, save, OUT
if __name__ != '__main__': raise SystemExit(0)
A = dict(a.split('=', 1) for a in sys.argv[1:])
U_OK, U_HALF, TOL_BASE, TOL_CTRL = 0.06, 0.222, 0.005, 0.01
GRIDS = ('g0010', 'g0005', 'g00025'); OTHER = ('law', 'law_g0010')
WORD = {'not computable': '算不出', 'void': '作廢', 'passed': '通過', 'not passed': '不通過', 'cannot be judged': '無法判定'}


def verdict(base, regpost, under, ctrl_move):
    """base: post of the base run or None; under: {variant: under-read or None}; ctrl_move: |control g0010 - control base| or None"""
    if base is None or sum(under.get(g) is not None for g in GRIDS) < 2: return 'not computable', 'the base run or two of the three increment runs have no answer'
    if abs(base - regpost) > TOL_BASE: return 'void', f'base run {base:.4f} mm against the registered full run {regpost:.4f} mm'
    got = {k: v for k, v in under.items() if v is not None}; best = min(got, key=got.get); u = got[best]
    if u <= U_OK:
        if best in OTHER: return 'cannot be judged', f'{best} gives under-read {u:.4f} mm, and no control run exists for a changed anchor'
        if ctrl_move is None: return 'cannot be judged', f'{best} gives under-read {u:.4f} mm, the control has no answer'
        if ctrl_move > TOL_CTRL: return 'cannot be judged', f'{best} gives under-read {u:.4f} mm, but the control moved {ctrl_move:.4f} mm'
        return 'passed', f'{best} gives under-read {u:.4f} mm (at most {U_OK}); control moved {ctrl_move:.4f} mm'
    if u >= U_HALF: return 'not passed', f'smallest under-read {u:.4f} mm ({best}); at least {U_HALF}'
    return 'cannot be judged', f'smallest under-read {u:.4f} mm ({best}); between {U_OK} and {U_HALF}'


if A.get('selftest'):
    T = [((None, 0.368, dict(g0010=0.1, g0005=0.1), 0.0), 'not computable'), ((0.368, 0.368, dict(g0010=0.1), 0.0), 'not computable'),
         ((0.38, 0.368, dict(g0010=0.1, g0005=0.1), 0.0), 'void'), ((0.368, 0.368, dict(g0010=0.3, g0005=0.05), 0.004), 'passed'),
         ((0.368, 0.368, dict(g0010=0.3, g0005=0.05), 0.02), 'cannot be judged'), ((0.368, 0.368, dict(g0010=0.3, g0005=0.05), None), 'cannot be judged'),
         ((0.368, 0.368, dict(g0010=0.3, g0005=0.3, law=0.01), 0.0), 'cannot be judged'), ((0.368, 0.368, dict(g0010=0.44, g0005=0.4, law=0.3), 0.0), 'not passed'),
         ((0.368, 0.368, dict(g0010=0.3, g0005=0.15, g00025=0.1), 0.0), 'cannot be judged'), ((0.368, 0.368, dict(g0010=0.3, g0005=0.2, law_g0010=0.03), 0.001), 'cannot be judged')]
    bad = [(a, w, verdict(*a)[0]) for a, w in T if verdict(*a)[0] != w]
    print('selftest', 'ok' if not bad else bad, sorted({w for _, w in T})); raise SystemExit(1 if bad else 0)

PRE, MAIN, CTRL, REG = A['prefix'], A['main'], A.get('control', ''), A['regbase']


def one(tag):
    p = os.path.join(OUT, f'fit_read_{tag}.json')
    if not os.path.exists(p): return dict(tag=tag, state='no report')
    d = json.load(open(p)); g, f = d.get('gpufe') or {}, d.get('febio') or {}; run = d.get('gpufe_run') or {}
    r = dict(tag=tag, febio=f.get('post_mm'), gpufe=g.get('post_mm'), eval_point=g.get('eval_point'), t_eval=g.get('t_eval'), stop=run.get('stop'),
             wall_s=run.get('total_wall_s'), counts=run.get('counts'), resumed_from=run.get('resumed_from'))
    ok = g.get('eval_point') == 'ROM' and f.get('eval_point') == 'ROM' and g.get('post_mm') is not None and f.get('post_mm') is not None
    r['state'] = 'answer' if ok else 'no answer'; r['under_read'] = (f['post_mm'] - g['post_mm']) if ok else None
    return r


reg = one(REG); base = one(f'{PRE}{MAIN}_base'); var = {v: one(f'{PRE}{MAIN}_{v}') for v in GRIDS + OTHER}
ctrl = {v: one(f'{PRE}{CTRL}_{v}') for v in ('base', 'g0010')} if CTRL else {}
cm = abs(ctrl['g0010']['gpufe'] - ctrl['base']['gpufe']) if CTRL and all(ctrl[v]['state'] == 'answer' for v in ctrl) else None
if reg['state'] != 'answer': raise SystemExit(f'the registered full run {REG} has no answer in its report')
w, why = verdict(base['gpufe'] if base['state'] == 'answer' else None, reg['gpufe'], {v: var[v].get('under_read') for v in var}, cm)
series = [var[g].get('gpufe') for g in GRIDS]
rep = dict(prov=provenance(), prefix=PRE, main=MAIN, control=CTRL, constants=dict(U_OK=U_OK, U_HALF=U_HALF, TOL_BASE=TOL_BASE, TOL_CTRL=TOL_CTRL),
           registered=reg, base=base, variants=var, control_runs=ctrl, control_move_mm=cm, verdict=WORD[w], verdict_en=w, why=why,
           increment_series_post_mm=dict(base=base.get('gpufe'), **{g: var[g].get('gpufe') for g in GRIDS}),
           increment_series_rising=(all(x is not None for x in series) and base.get('gpufe') is not None and base['gpufe'] <= series[0] <= series[1] <= series[2]),
           wall_s_all=sum((r.get('wall_s') or 0) for r in [base, *var.values(), *ctrl.values()]))
for r in [reg, base, *var.values(), *ctrl.values()]:
    print(f"{r['tag']:28s} {r['state']:10s} FEBio {r.get('febio')} gpufe {r.get('gpufe')} under-read {r.get('under_read')} stop {r.get('stop')} wall {r.get('wall_s')}")
print(f'control moved {cm}'); print(f'verdict {WORD[w]} | {why}'); print(save(f'fit_slide_read_{PRE}', rep))
