"""MURAMPG read-out and rule (pre-registration results/method/fric/MURAMPG_PREREGISTRATION.md): friction ramp test of the pass list, process-G insertion.

The window read-out is read() of ops/muramp_read.py, unchanged (same quantities and states as MURAMP). This program adds two gates and the design rule.
  gate 2 (the new insertion reproduces the stored one): cage-minus-C4 translation at the last logged state of the new process-G insertion
          (pilot_murampG/<p>_gpu*) against the stored one (pilot_g56G/<p>_gpu*); every component within U_READ = 0.031 mm, both insertions ended NORMAL.
          A design that fails gets no design value (its windows are listed).
  gate 4 (posture, as MURAMP): a resolved window whose drive angle changes during the hold by more than 1 % of its target is not counted.
  design value: six windows resolved and counted -> minimum friction coefficient of the ramp test = largest mu_onset (a window with no onset down to
          the last coefficient counts as below that coefficient); governing motion and onset axis from that window.
          Fewer than six -> a lower bound from the counted windows (or none) and the list of the windows without a value.
  study verdict (does the ramp test give a direct value for the pass-list designs?): designs with a value 2 or 3 of 3 -> 維持; 0 -> 撤回; 1 -> 無法判定.
  gate 3 (the curve acts): all 18 windows 'no onset down to the last coefficient' -> the curve had no effect or the read-out is wrong: the study is
          void (作廢) and the count above is not a verdict.
  side report (not a verdict): margin to the adopted coefficient (0.3 - value; 0.3 - lower bound is 'at most'); posterior translation at the start of
          the hold minus the stored mu 0.3 read at the full range of motion (results/method/fric/verdicts.json, post_at_rom; only motions stored there);
          end kind and run time of every window; number of rotation windows with a value.
The read is refused until every lane log ends with MURAMPG LANE DONE, and when results/method/muramp/murampg.json exists (one read, no partial read).
Completed 2026-12-23 08:36 (layer-B audit D-20261223-30, -31), after the start of the first lane (07:40) and before any window had ended and before any
read: gate 3, the one-read guard and the side report are in the pre-registration of 04:34 and were missing here. No rule was changed.
usage: python3 ops/murampg_read.py            -> results/method/muramp/pilot_murampGr__<design>__<window>.json, results/method/muramp/murampg.json
       python3 ops/murampg_read.py --test
"""
import os, sys, json, glob
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import muramp_read as M
DESIGNS = ('p036', 'p094', 'p110'); WINDOWS = ('flexion', 'extension', 'LB_left', 'LB_right', 'AR_left', 'AR_right'); DRIFT = 0.01; MU_ADOPTED = 0.3
ISET, WSET, SSET = 'pilot_murampG', 'pilot_murampGr', 'pilot_g56G'


def end_state(d):
    """Cage-minus-C4 translation (mm, 3 components) at the last logged state of an insertion run folder, its time, and the end line of its log."""
    cn = M.read_log(os.path.join(d, 'cage_nodes.txt')); c4 = M.read_log(os.path.join(d, 'C4_endplate_nodes.txt')); t = max(x for x in cn if x in c4)
    log = open(os.path.join(d, 'case.log'), errors='ignore').read()[-6000:]
    return (np.array(list(cn[t].values())).mean(0) - np.array(list(c4[t].values())).mean(0))[:3], float(t), 'N O R M A L' in log


def gate2(u_new, t_new, ok_new, u_old, t_old, ok_old, tol=M.U_READ):
    diff = [float(a - b) for a, b in zip(u_new, u_old)]
    return dict(passed=bool(ok_new and ok_old and abs(t_new - t_old) < 1e-6 and max(abs(x) for x in diff) <= tol), diff_mm=diff, t_new=t_new, t_stored=t_old,
                normal_new=bool(ok_new), normal_stored=bool(ok_old), tol_mm=tol)


def design_value(rows, gate2_passed, mu_end_nominal):
    """rows: {window: read-out row or None}. Pure rule of the pre-registration."""
    counted, out = {}, dict(windows={}, excluded_gate4=[], without_value=[])
    for w in WINDOWS:
        r = rows.get(w)
        if not r: out['windows'][w] = dict(status='not_run'); out['without_value'].append(w); continue
        out['windows'][w] = {k: r.get(k) for k in ('status', 'mu_onset', 'onset_axis', 'mu_limit', 'limit_kind', 'mu_end', 't_end', 'ended', 'posterior_mm_at_hold', 'inplane_mm_at_hold', 'd_max_mm')}
        drift, tgt = r.get('theta_drift_rad'), r.get('theta_target_rad')
        if r.get('resolved') and drift is not None and tgt and abs(drift) > DRIFT * abs(tgt): out['excluded_gate4'].append(w); out['without_value'].append(w); continue
        if r.get('resolved'): counted[w] = r['mu_onset'] if r['status'] == 'onset' else None      # None = no onset down to the last coefficient
        else: out['without_value'].append(w)
    on = {w: v for w, v in counted.items() if v is not None}
    out['all_six'] = bool(gate2_passed and len(counted) == len(WINDOWS))
    if out['all_six']:
        if on: g = max(on, key=on.get); out.update(mu_min_ramp=on[g], governing_motion=g, onset_axis=rows[g].get('onset_axis'))
        else: out.update(mu_min_ramp=None, below=mu_end_nominal, governing_motion=None)
    else:
        out['lower_bound'] = (max(on.values()) if on else None); out['lower_bound_motion'] = (max(on, key=on.get) if on else None); out['motions_counted'] = len(counted)
    return out


def verdict(n_with_value): return '維持' if n_with_value >= 2 else ('撤回' if n_with_value == 0 else '無法判定')


def gate3_void(designs):
    """designs: {design: result of design_value}. True when every one of the 18 windows has the status 'no onset down to the last coefficient'."""
    st = [((designs.get(p) or {}).get('windows') or {}).get(w, {}).get('status') for p in DESIGNS for w in WINDOWS]
    return len(st) == len(DESIGNS) * len(WINDOWS) and all(x == 'no_onset_to_end' for x in st)


def study_verdict(designs):
    """(verdict, number of designs with a value, gate 3 void). Gate 3 comes first: a void study gets no count verdict."""
    n = sum(1 for d in designs.values() if d['all_six']); void = gate3_void(designs)
    return ('作廢' if void else verdict(n)), n, void


def side_report(d, stored, wall):
    """Not a verdict. d: result of design_value; stored: {window: stored posterior translation at the full range of motion, mu 0.3} (may lack windows);
    wall: {window: run time in s or None}."""
    if d['all_six'] and d.get('mu_min_ramp') is not None: m = dict(margin=MU_ADOPTED - d['mu_min_ramp'], kind='0.3 - design value')
    elif d['all_six']: m = dict(margin=MU_ADOPTED - d['below'], kind='at least (no onset down to the last coefficient in all six windows)')
    elif d.get('lower_bound') is not None: m = dict(margin=MU_ADOPTED - d['lower_bound'], kind='at most (0.3 - lower bound)')
    else: m = dict(margin=None, kind='no counted window with an onset')
    win = {}
    for w in WINDOWS:
        x = d['windows'][w]; a, b = x.get('posterior_mm_at_hold'), stored.get(w)
        win[w] = dict(ended=x.get('ended'), status=x.get('status'), wall_s=wall.get(w), posterior_mm_at_hold=a, stored_posterior_mm_full_motion=b,
                      hold_minus_stored_mm=(a - b) if (a is not None and b is not None) else None)
    return dict(margin_to_adopted=m, windows=win)


def selftest():
    r = lambda s, mu=None, drift=0.0: dict(status=s, resolved=s in ('onset', 'no_onset_to_end'), mu_onset=mu, theta_drift_rad=drift, theta_target_rad=0.1, onset_axis='posterior')
    six = {w: r('onset', 0.10 + 0.02 * i) for i, w in enumerate(WINDOWS)}
    a = design_value(six, True, 0.03); ok = a['all_six'] and abs(a['mu_min_ramp'] - 0.20) < 1e-12 and a['governing_motion'] == 'AR_right'
    ok &= not design_value(six, False, 0.03)['all_six']                                              # gate 2 failed -> no design value
    b = design_value(dict(six, AR_left=r('stopped_unresolved')), True, 0.03); ok &= (not b['all_six']) and b['lower_bound'] == 0.20 and b['without_value'] == ['AR_left']
    c = design_value(dict(six, AR_right=r('onset', 0.29, drift=0.002)), True, 0.03); ok &= (not c['all_six']) and c['excluded_gate4'] == ['AR_right'] and abs(c['lower_bound'] - 0.18) < 1e-12
    d = design_value({w: r('no_onset_to_end') for w in WINDOWS}, True, 0.03); ok &= d['all_six'] and d['mu_min_ramp'] is None and d['below'] == 0.03
    e = design_value(dict(six, flexion=None), True, 0.03); ok &= (not e['all_six']) and e['windows']['flexion']['status'] == 'not_run'
    g = gate2([0.1, 0.0, 0.0], 3.5, True, [0.12, 0.0, 0.0], 3.5, True); ok &= g['passed'] and not gate2([0.1, 0, 0], 3.5, True, [0.14, 0, 0], 3.5, True)['passed']
    ok &= not gate2([0.1, 0, 0], 3.5, False, [0.1, 0, 0], 3.5, True)['passed'] and not gate2([0.1, 0, 0], 3.4, True, [0.1, 0, 0], 3.5, True)['passed']
    ok &= [verdict(n) for n in (0, 1, 2, 3)] == ['撤回', '無法判定', '維持', '維持']
    three = lambda x: {p: x for p in DESIGNS}
    ok &= study_verdict(three(d)) == ('作廢', 3, True)                                               # gate 3: 18 windows without an onset -> void, not 維持
    ok &= study_verdict(dict(three(d), p036=a)) == ('維持', 3, False) and study_verdict(three(a)) == ('維持', 3, False)
    d1 = design_value(dict({w: r('no_onset_to_end') for w in WINDOWS}, AR_left=r('onset', 0.05)), True, 0.03); ok &= study_verdict(dict(three(d), p110=d1))[2] is False
    ok &= study_verdict(dict(three(d), p110=b)) == ('維持', 2, False) and study_verdict(three(b)) == ('撤回', 0, False) and study_verdict(dict(three(b), p094=a)) == ('無法判定', 1, False)
    s1 = side_report(a, dict(extension=0.30, flexion=0.05), dict(extension=1200.0)); ok &= abs(s1['margin_to_adopted']['margin'] - 0.10) < 1e-12 and s1['windows']['LB_left']['hold_minus_stored_mm'] is None
    ok &= side_report(b, {}, {})['margin_to_adopted']['kind'].startswith('at most') and abs(side_report(d, {}, {})['margin_to_adopted']['margin'] - 0.27) < 1e-12
    print('murampg_read selftest', 'OK' if ok else 'FAIL'); return bool(ok)


def read_study(root, out, verdicts_file):
    """The read. root: folder that holds the three sets and the lane logs (with a slash at the end; production: M.R); out: output folder;
    verdicts_file: the stored mu 0.3 verdicts (side report only). The main block calls it with the real folders; a check in a scratch folder
    calls it with stand-in sets. (2026-12-23 10:06: the body of the main block moved here unchanged so that the whole path can be run once
    before the real read; no rule changed.)"""
    R = root; logs = {p: R + f'{WSET}_lane_{p}.log' for p in DESIGNS}
    open_ = [p for p, f in logs.items() if not (os.path.exists(f) and f'MURAMPG LANE DONE {p}' in open(f).read())]
    if open_: sys.exit(f'read refused: lanes not finished for {open_}')
    if os.path.exists(os.path.join(out, 'murampg.json')): sys.exit('read refused: results/method/muramp/murampg.json exists (the study is read once)')
    try: VD = json.load(open(verdicts_file))
    except (OSError, ValueError): VD = {}
    os.makedirs(out, exist_ok=True); res = dict(designs={})
    for p in DESIGNS:
        new = sorted(glob.glob(R + f'{ISET}/{p}_gpu*')); old = sorted(glob.glob(R + f'{SSET}/{p}_gpu*')); g2 = dict(passed=False, reason='no finished insertion')
        if len(new) == 1 and len(old) == 1 and os.path.exists(new[0] + '/cage_nodes.txt'): g2 = gate2(*end_state(new[0]), *end_state(old[0]))
        rows = {}; mu_end = None
        for w in WINDOWS:
            wd = R + f'{WSET}/{p}/w_{w}'
            if not os.path.exists(wd + '/cage_nodes.txt'): rows[w] = None; continue
            r = M.read(wd); json.dump(r, open(os.path.join(out, f'{WSET}__{p}__{w}.json'), 'w'), indent=1); rows[w] = {k: v for k, v in r.items() if k != 'curve'}
            mu_end = r['mu0'] * r['mu_tail'][-1][1]
        d = design_value(rows, g2['passed'], mu_end); d['gate2'] = g2
        stored = {w: x.get('post_at_rom') for w, x in ((VD.get(p) or {}).get('windows') or {}).items() if x.get('eval_point') == 'ROM' and x.get('post_at_rom') is not None}
        wall = {}
        for w in WINDOWS:
            try: wall[w] = json.load(open(R + f'{WSET}/{p}/resources' + ('' if w == 'extension' else '_' + w) + '.json')).get('wall_s')
            except (OSError, ValueError): wall[w] = None
        d['side_report'] = side_report(d, stored, wall); d['side_report']['stored_read_source'] = 'results/method/fric/verdicts.json (post_at_rom, eval_point ROM)'
        d['time_cap'] = [w for w in WINDOWS if os.path.exists(R + f'{WSET}/{p}/TIME_CAP_{w}')]; d['never_started'] = [w for w in WINDOWS if os.path.exists(R + f'{WSET}/{p}/NOT_STARTED_{w}')]
        res['designs'][p] = d
        print(p, 'gate 2', g2['passed'], '| all six', d['all_six'], '| value', d.get('mu_min_ramp'), d.get('governing_motion'), '| lower bound', d.get('lower_bound'), d.get('lower_bound_motion'), '| without value', d['without_value'])
    v, n, void = study_verdict(res['designs']); res.update(n_designs_with_value=n, verdict=v, gate3_void=void, count_verdict_if_not_void=verdict(n), ar_resolved=sum(1 for d in res['designs'].values() for w in ('AR_left', 'AR_right') if w not in d['without_value']))
    json.dump(res, open(os.path.join(out, 'murampg.json'), 'w'), indent=1, ensure_ascii=False); print('gate 3 (all 18 windows without an onset -> void):', 'VOID' if void else 'not void', '| designs with a value', n, 'of', len(DESIGNS), '->', res['verdict'])
    return res


if __name__ == '__main__':
    if sys.argv[1:2] == ['--test']: sys.exit(0 if selftest() else 1)
    read_study(M.R, M.OUT, os.path.join(M.E, 'results/method/fric/verdicts.json'))
