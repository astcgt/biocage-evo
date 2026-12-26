"""ARVAR read-out and rules (pre-registration results/method/fric/ARVAR_PREREGISTRATION.md; platform pending item 94, option A-2).

Study: the friction ramp test of MURAMPG, run in the FACET VARIANT of ARDIAG trial C (facet cartilage E 30 MPa, facet contact pure penalty with
one-way search), for the three pass-list designs. Seven windows: the six axial-rotation windows, and ONE rerun of p094's flexion window (the motion
behind p094's lower bound in the official model) as the measure of how far the variant moves a slip reading.
The window read-out is read() of ops/muramp_read.py, unchanged.

Per window, one of five registered outcomes (window_outcome; four in the first text, the fifth by amendment 1 of 2026-12-26, before any run):
  'slip_reading'     x = friction coefficient at which the in-plane change since the hold start first reaches 0.10 mm (read status 'onset')
  'no_slip_down_to'  x = coefficient at the last logged state; kind 'ramp_end' (the window ended normally at the end of the ramp) or
                     'solver_stopped' (the solver's own error, or the watchdog's stall stop, after the hold). A statement "not yet slipping at x
                     in the variant". It is NOT a minimum and a stop of the solver is NOT a slip.
  'not_computable'   kind 'stalled_before_hold' (no hold, an end by the solver's own error or the watchdog's stall rule, no time cap) or
                     'insertion_failed' (the insertion in the variant ended by the solver's error or the watchdog's stop, short of its checkpoint)
  'posture_not_held' the window reached the hold in a valid window and the drive did NOT hold the posture (rotation drift in the hold above 1 % of
                     the target; gate 4 of MURAMPG). Its own outcome (amendment 1): no reading is taken from it, it is never a failure, and it
                     does NOT count towards 通過.
  'no_answer'        a step cut by a time cap or from outside (before or after the hold), interrupted, never started, skipped by the study's
                     GPU-hour budget, an invalid window (dropped stiffness entries, no stick-memory evidence line), no node log, a drift that
                     could not be checked (kind 'drift_not_checkable'), an insertion stopped at its cap, a window whose logs the unchanged
                     read program could not read (kind 'read_error', listed in read_errors). Never counted as a failure, never counted towards 通過.
Study verdict (study_verdict), over the six rotation windows, on the question "does the variant carry the rotation window past the place where it
stood still in MURAMPG (t 3.82 to 3.83), in three designs and both directions":
  不通過   at least one rotation window is 'not_computable' (one counter-example is enough)
  通過     all six rotation windows have an answer in the hold: outcome 'slip_reading' or 'no_slip_down_to' (amendment 1, the cautious reading:
           a window cut after the hold and a window whose posture was not held reached the hold and still do NOT count)
  無法判定  anything else
"No slip reading in any window" is a registered outcome (field no_slip_reading_in_any_window), not a failure of the study.
Inside the variant, p094 only (order_vs_flexion, calibration): the reading band of an onset = the coefficients at which the change reaches
0.10 - 0.031 mm and 0.10 + 0.031 mm (0.031 mm = the read uncertainty). Two onsets are told apart only when their bands do not overlap.
The read is refused until the lane log ends with ARVAR ALL DONE, and when the study file or the read marker exists (ONE read, no partial read).
usage: python3 ops/arvar_read.py            -> results/method/muramp/pilot_arvarr__<design>__<window>.json, results/method/fric/arvar.json
       python3 ops/arvar_read.py --test
"""
import os, sys, json, glob, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import muramp_read as M, murampg_read as MG, f13fric_read as F13
crossing = M.crossing
ISET, WSET, STORED_I, STORED_W, PRIOR_I, PRIOR_W = 'pilot_arvar', 'pilot_arvarr', 'pilot_murampG', 'pilot_murampGr', 'pilot_ardiagC', 'pilot_ardiagCr'
DESIGNS = ('p094', 'p110', 'p036'); ROT = ('AR_left', 'AR_right'); CAL_DESIGN, CAL_WINDOW = 'p094', 'flexion'
ROT6 = ('p094/AR_left', 'p094/AR_right', 'p110/AR_left', 'p110/AR_right', 'p036/AR_left', 'p036/AR_right')
ONSET_MM = 0.10
U_READ = 0.031
DRIFT = 0.01
ANSWERED = ('slip_reading', 'no_slip_down_to')          # the outcomes that count towards 通過 (amendment 1)
assert ONSET_MM == M.ONSET_MM and U_READ == M.U_READ and DRIFT == MG.DRIFT and ROT6 == tuple(f'{p}/{w}' for p in DESIGNS for w in ROT)


def insertion_state(f):
    """f: facts of the insertion (started = h18 wrote started_at; capped = the lane's marker TIME_CAP_insertion_<design>; end_record = h18 wrote
    resources.json; reached = the audited checkpoint test of ops/f13fric_read.py; error_end = the solver log ends with its error line or carries the
    watchdog's stop). -> None when the insertion went through to its checkpoint, else the state it fixes for every window of the design.
    Same rule as ops/ardiag_read.py (amendment 2 of ARDIAG): an insertion cut from outside is 'interrupted', never 'insertion_failed'."""
    if f.get('capped'): return 'insertion_capped'
    if not f.get('started'): return 'not_run'
    if f.get('reached'): return None
    if not f.get('end_record') or not f.get('error_end'): return 'interrupted'
    return 'insertion_failed'


def window_outcome(row, ins, win):
    """row: read-out of the window (dict without the curve) or None when the window folder has no node log; ins: facts of the design's insertion
    (insertion_state, plus budget_skip); win: facts of the window run (started = h47 wrote started_at_<window>; end_record = resources_<window>.json
    exists; time_cap, interrupted_mark, budget_skip = the lane's markers; drops = stiffness entries dropped outside the matrix profile, counted in the
    window's stderr log; stick_memory = the patch-7 evidence line of the window's solver log says stick_memory = 1).
    -> dict(outcome, kind, x, hold_reached_valid). x is a friction coefficient or None. hold_reached_valid is a description (True only for a valid
    window with a logged state at or after the hold start); it is NOT the test of the verdict: a window cut after the hold keeps it True and gives
    'no_answer' (its x is a side note), a window whose posture was not held keeps it True and gives 'posture_not_held'."""
    def out(o, k, x=None, hold=None): return dict(outcome=o, kind=k, x=x, hold_reached_valid=hold)
    s = insertion_state(ins)
    if s == 'insertion_failed': return out('not_computable', s)
    if s: return out('no_answer', 'budget_skip' if s == 'not_run' and ins.get('budget_skip') else s)
    if not win.get('started'): return out('no_answer', 'budget_skip' if win.get('budget_skip') else 'not_run')
    if win.get('interrupted_mark') or not (win.get('end_record') or win.get('time_cap')): return out('no_answer', 'interrupted')
    if row is None: return out('no_answer', 'no_output')
    if row.get('status') == 'running': return out('no_answer', 'interrupted')
    if win.get('drops') or not win.get('stick_memory'): return out('no_answer', 'invalid_window')
    stall = (row.get('ended') == 'ERROR' or bool(row.get('watchdog'))) and not win.get('time_cap')      # the evidence of a stop by the solver itself
    if not row.get('hold_reached'):
        return out('not_computable', 'stalled_before_hold', hold=False) if stall else out('no_answer', 'cut_before_hold')
    drift, tgt = row.get('theta_drift_rad'), row.get('theta_target_rad')
    if drift is None or not tgt: return out('no_answer', 'drift_not_checkable', hold=True)
    if abs(drift) > DRIFT * abs(tgt): return out('posture_not_held', 'drive_drift', hold=True)
    if row.get('status') == 'onset' and row.get('mu_onset') is not None: return out('slip_reading', 'onset', row.get('mu_onset'), True)
    if row.get('status') == 'no_onset_to_end': return out('no_slip_down_to', 'ramp_end', row.get('mu_end'), True)
    if stall: return out('no_slip_down_to', 'solver_stopped', row.get('mu_end'), True)
    return out('no_answer', 'cut_after_hold', row.get('mu_end'), True)


def study_verdict(outs):
    """outs: {'<design>/<window>': window_outcome dict} of the six rotation windows (a missing key = not run). Pure rule of the pre-registration."""
    o = [outs.get(k) or dict(outcome='no_answer', kind='not_run', x=None, hold_reached_valid=None) for k in ROT6]
    if any(x.get('outcome') == 'not_computable' for x in o): return '不通過'
    if all(x.get('outcome') in ANSWERED for x in o): return '通過'
    return '無法判定'


def tally(outs):
    """Counts over the six rotation windows, and the registered outcome 'no slip reading in any window'."""
    o = [outs.get(k) or dict(outcome='no_answer', kind='not_run') for k in ROT6]; n = {}
    for x in o: n[x.get('outcome')] = n.get(x.get('outcome'), 0) + 1
    return dict(counts=n, answered_in_hold=sum(1 for x in o if x.get('outcome') in ANSWERED), hold_reached_valid=sum(1 for x in o if x.get('hold_reached_valid') is True),
                no_slip_reading_in_any_window=not any(x.get('outcome') == 'slip_reading' for x in o))


def reading_band(curve):
    """curve: [dict(mu, d_mm)] from the hold start on (the 'curve' of the window read-out; mu falls along the run).
    -> dict(top, mid, bottom, mu_last): the coefficient at which d first reaches ONSET - U, ONSET, ONSET + U; None when the run ended before."""
    mus = [float(c['mu']) for c in curve or []]; d = [float(c['d_mm']) for c in curve or []]
    if not mus: return dict(top=None, mid=None, bottom=None, mu_last=None)
    return dict(top=crossing(mus, d, ONSET_MM - U_READ)[1], mid=crossing(mus, d, ONSET_MM)[1], bottom=crossing(mus, d, ONSET_MM + U_READ)[1], mu_last=mus[-1])


def bands_overlap(a, b):
    """Two reading bands [bottom, top]; a bottom of None (the run ended before d reached ONSET + U) is taken as open downward, so the answer errs
    toward 'overlap' (not told apart). None when a top is missing."""
    if a.get('top') is None or b.get('top') is None: return None
    return bool((a.get('bottom') is None or a['bottom'] <= b['top']) and (b.get('bottom') is None or b['bottom'] <= a['top']))


def order_vs_flexion(rot_out, rot_band, flex_out, flex_band):
    """p094 only, both windows in the variant. -> 'rotation_first' (the rotation band lies wholly above the flexion band), 'flexion_first' (wholly
    below; for a window without a slip reading: the top of what was seen lies below the flexion band), 'not_separable', or 'no_comparison'."""
    if not flex_out or flex_out.get('outcome') != 'slip_reading' or not flex_band or flex_band.get('top') is None: return 'no_comparison'
    o = (rot_out or {}).get('outcome'); rb = rot_band or {}
    if o == 'slip_reading':
        if rb.get('top') is None: return 'no_comparison'
        if rb.get('bottom') is not None and rb['bottom'] > flex_band['top']: return 'rotation_first'
        if flex_band.get('bottom') is not None and rb['top'] < flex_band['bottom']: return 'flexion_first'
        return 'not_separable'
    if o == 'no_slip_down_to':
        top = rb.get('top') if rb.get('top') is not None else rot_out.get('x')          # d reached ONSET - U at 'top'; else nothing was seen down to x
        if top is not None and flex_band.get('bottom') is not None and top < flex_band['bottom']: return 'flexion_first'
        return 'no_comparison'
    return 'no_comparison'


def calibration(flex_out, flex_band, stored_band):
    """The one number of the flexion rerun: shift = slip coefficient of p094's flexion window in the variant - the stored one of the official model.
    moved = the two reading bands do not overlap. One motion, one design, one run each: a number, no distribution."""
    if not flex_out or flex_out.get('outcome') != 'slip_reading' or not flex_band or flex_band.get('mid') is None or not stored_band or stored_band.get('mid') is None:
        return dict(available=False, shift=None, moved=None)
    ov = bands_overlap(flex_band, stored_band)
    return dict(available=True, shift=float(flex_band['mid'] - stored_band['mid']), moved=(None if ov is None else (not ov)))


def selftest():
    r = lambda reached, status, ended='ERROR', wd=False, mu_on=None, mu_end=0.2, drift=0.0: dict(hold_reached=reached, status=status, ended=ended, watchdog=wd, mu_onset=mu_on, mu_end=mu_end, theta_drift_rad=drift, theta_target_rad=0.09)
    I = dict(started=True, end_record=True, reached=True); W = dict(started=True, end_record=True, drops=0, stick_memory=True)
    wo = lambda *a: (lambda d: (d['outcome'], d['kind']))(window_outcome(*a)); ok = True
    ok &= wo(r(True, 'onset', mu_on=0.15), I, W) == ('slip_reading', 'onset') and wo(r(True, 'no_onset_to_end', 'NORMAL', mu_end=0.03), I, W) == ('no_slip_down_to', 'ramp_end')
    ok &= wo(r(True, 'stopped_unresolved'), I, W) == ('no_slip_down_to', 'solver_stopped') and wo(r(True, 'stopped_unresolved', 'STOPPED', True), I, W) == ('no_slip_down_to', 'solver_stopped')
    ok &= wo(r(True, 'stopped_unresolved', 'STOPPED'), I, dict(W, time_cap=True)) == ('no_answer', 'cut_after_hold') and wo(r(True, 'stopped_unresolved', 'STOPPED'), I, W) == ('no_answer', 'cut_after_hold')
    ok &= wo(r(True, 'onset', 'STOPPED', mu_on=0.2), I, dict(started=True, time_cap=True, drops=0, stick_memory=True)) == ('slip_reading', 'onset')      # a cap after the onset keeps the reading
    ok &= wo(r(False, 'not_computable_ramp'), I, W) == ('not_computable', 'stalled_before_hold') and wo(r(False, 'not_computable_ramp', 'STOPPED', True), I, W) == ('not_computable', 'stalled_before_hold')
    ok &= wo(r(False, 'not_computable_ramp', 'STOPPED'), I, W) == ('no_answer', 'cut_before_hold') and wo(r(False, 'not_computable_ramp'), I, dict(W, time_cap=True)) == ('no_answer', 'cut_before_hold')
    ok &= wo(r(True, 'onset', mu_on=0.1), I, dict(W, drops=2)) == ('no_answer', 'invalid_window') and wo(r(False, 'not_computable_ramp'), I, dict(W, stick_memory=False)) == ('no_answer', 'invalid_window')
    ok &= wo(r(True, 'onset', mu_on=0.1, drift=0.01), I, W) == ('posture_not_held', 'drive_drift') and wo(None, I, W) == ('no_answer', 'no_output')
    ok &= wo(r(True, 'onset', mu_on=0.1, drift=None), I, W) == ('no_answer', 'drift_not_checkable') and wo(r(False, 'not_computable_ramp', drift=0.01), I, W) == ('not_computable', 'stalled_before_hold')
    ok &= wo(r(False, 'running', 'running or not started'), I, W) == ('no_answer', 'interrupted') and wo(r(True, 'onset', mu_on=0.1), I, dict(W, interrupted_mark=True)) == ('no_answer', 'interrupted')
    ok &= wo(None, I, {}) == ('no_answer', 'not_run') and wo(None, I, dict(budget_skip=True)) == ('no_answer', 'budget_skip') and wo(None, dict(budget_skip=True), {}) == ('no_answer', 'budget_skip')
    ok &= wo(None, dict(started=True, capped=True), W) == ('no_answer', 'insertion_capped') and wo(None, dict(started=True, end_record=True, error_end=True), W) == ('not_computable', 'insertion_failed')
    ok &= wo(None, dict(started=True, end_record=False), W) == ('no_answer', 'interrupted') and wo(None, dict(started=True, end_record=True, error_end=False), W) == ('no_answer', 'interrupted')
    H = dict(outcome='no_slip_down_to', kind='solver_stopped', x=0.09, hold_reached_valid=True); S = dict(outcome='slip_reading', kind='onset', x=0.12, hold_reached_valid=True)
    NC = dict(outcome='not_computable', kind='stalled_before_hold', x=None, hold_reached_valid=False); NA = dict(outcome='no_answer', kind='cut_before_hold', x=None, hold_reached_valid=None)
    CA = dict(outcome='no_answer', kind='cut_after_hold', x=0.2, hold_reached_valid=True); six = lambda *v: dict(zip(ROT6, v))
    PN = dict(outcome='posture_not_held', kind='drive_drift', x=None, hold_reached_valid=True)
    ok &= study_verdict(six(H, H, H, H, H, H)) == '通過' and tally(six(H, H, H, H, H, H))['no_slip_reading_in_any_window'] is True          # no slip reading anywhere: a registered outcome, the verdict stands
    ok &= study_verdict(six(S, H, S, H, S, H)) == '通過' and study_verdict(six(S, H, NC, H, S, H)) == '不通過' and study_verdict(six(NA, NA, NC, NA, NA, NA)) == '不通過'
    ok &= study_verdict(six(S, H, CA, H, S, H)) == '無法判定' and study_verdict(six(S, H, PN, H, S, H)) == '無法判定' and study_verdict(six(PN, CA, NC, H, S, H)) == '不通過'      # amendment 1
    ok &= tally(six(S, H, CA, PN, S, H)) == dict(counts={'slip_reading': 2, 'no_slip_down_to': 2, 'no_answer': 1, 'posture_not_held': 1}, answered_in_hold=4, hold_reached_valid=6, no_slip_reading_in_any_window=False)
    ok &= order_vs_flexion(PN, dict(top=0.05), dict(outcome='slip_reading', kind='onset', x=0.2, hold_reached_valid=True), dict(top=0.22, mid=0.205, bottom=0.19)) == 'no_comparison'
    ok &= study_verdict(six(S, H, NA, H, S, H)) == '無法判定' and study_verdict({}) == '無法判定' and study_verdict(six(S, S, S, S, S)) == '無法判定'
    c = lambda pts: [dict(mu=m, d_mm=d) for m, d in pts]
    b = reading_band(c([(0.30, 0.0), (0.20, 0.069), (0.15, 0.10), (0.10, 0.131), (0.05, 0.3)]))
    ok &= abs(b['top'] - 0.20) < 1e-9 and abs(b['mid'] - 0.15) < 1e-9 and abs(b['bottom'] - 0.10) < 1e-9
    b2 = reading_band(c([(0.30, 0.0), (0.10, 0.08)])); ok &= b2['top'] is not None and b2['mid'] is None and b2['bottom'] is None and reading_band([])['top'] is None
    F = dict(top=0.22, mid=0.205, bottom=0.19); FO = dict(outcome='slip_reading', kind='onset', x=0.205, hold_reached_valid=True)
    ok &= order_vs_flexion(S, dict(top=0.13, mid=0.12, bottom=0.11), FO, F) == 'flexion_first' and order_vs_flexion(S, dict(top=0.27, mid=0.25, bottom=0.23), FO, F) == 'rotation_first'
    ok &= order_vs_flexion(S, dict(top=0.21, mid=0.20, bottom=0.18), FO, F) == 'not_separable' and order_vs_flexion(S, dict(top=0.27, mid=0.25, bottom=None), FO, F) == 'not_separable'
    ok &= order_vs_flexion(H, dict(top=0.099, mid=None, bottom=None), FO, F) == 'flexion_first' and order_vs_flexion(H, dict(top=None, mid=None, bottom=None), FO, F) == 'flexion_first'
    ok &= order_vs_flexion(dict(H, x=0.24), dict(top=None), FO, F) == 'no_comparison' and order_vs_flexion(H, dict(top=0.099), H, F) == 'no_comparison' and order_vs_flexion(NA, {}, FO, F) == 'no_comparison'
    ok &= order_vs_flexion(CA, dict(top=None), FO, F) == 'no_comparison'                                   # a cut window is never compared
    ok &= calibration(FO, F, dict(top=0.2206, mid=0.2055, bottom=0.1919))['moved'] is False and calibration(FO, dict(top=0.15, mid=0.14, bottom=0.13), dict(top=0.2206, mid=0.2055, bottom=0.1919))['moved'] is True
    ok &= calibration(H, F, F)['available'] is False and abs(calibration(FO, F, dict(top=0.2206, mid=0.2055, bottom=0.1919))['shift'] + 0.0005) < 1e-9
    print('arvar_read selftest', 'OK' if ok else 'FAIL'); return bool(ok)


def facts(R, p, w):
    """Facts of one window run and of its design's insertion, from the records the launchers and the lane leave (nothing is written)."""
    new = sorted(glob.glob(R + f'{ISET}/{p}_gpu*')); ins_ok = None
    ins = dict(started=False, capped=os.path.exists(R + f'{ISET}/TIME_CAP_insertion_{p}'), budget_skip=os.path.exists(R + f'{ISET}/BUDGET_SKIP_insertion_{p}'))
    if new and os.path.exists(new[0] + '/started_at'):      # started = h18 wrote started_at (a run folder without it is a refused start: QA D-20261223-70)
        ins_ok = bool(len(new) == 1 and F13.insertion_end(new[0])['reached'])
        tail = open(new[0] + '/case.log', errors='ignore').read()[-6000:] if os.path.exists(new[0] + '/case.log') else ''
        ins.update(started=True, end_record=os.path.exists(new[0] + '/resources.json'), reached=ins_ok, error_end=('E R R O R' in tail or 'watchdog' in tail))
    cd = R + f'{WSET}/{p}'; wd = cd + f'/w_{w}'; sfx = '' if w == 'extension' else '_' + w
    err = open(cd + f'/stderr{sfx}.log', errors='ignore').read() if os.path.exists(cd + f'/stderr{sfx}.log') else ''
    lg = open(wd + '/case.log', errors='ignore').read() if os.path.exists(wd + '/case.log') else ''
    win = dict(started=os.path.exists(cd + f'/started_at{sfx}'), end_record=os.path.exists(cd + f'/resources{sfx}.json'), time_cap=os.path.exists(cd + f'/TIME_CAP_{w}'),
               interrupted_mark=os.path.exists(cd + f'/INTERRUPTED_not_rerun_{w}'), budget_skip=os.path.exists(cd + f'/BUDGET_SKIP_{w}'),
               never_started=os.path.exists(cd + f'/NOT_STARTED_{w}'), drops=err.count('CRSSparseMatrix::add'),
               stick_memory=any('stick_memory = 1' in l for l in lg.splitlines() if 'BIOCAGE patch 7' in l))
    try: wall = json.load(open(cd + f'/resources{sfx}.json')).get('wall_s')
    except (OSError, ValueError): wall = None
    return new, ins, win, wd, wall


def stored(out_w, name):
    """A stored window read-out (with its curve) of an earlier study, or None. Read only."""
    f = os.path.join(out_w, name + '.json')
    try: return json.load(open(f))
    except (OSError, ValueError): return None


def read_study(root, out_w, out_f, stored_w=None):
    """root: folder that holds the sets and the lane log (with a slash at the end; production: M.R); out_w: folder of the window read-outs;
    out_f: the study file; stored_w: folder of the stored read-outs of MURAMPG and ARDIAG (default out_w). A check in a scratch folder calls it with
    stand-in sets."""
    R = root; log = R + 'pilot_arvar_lane.log'; mark = out_f + '.read_started'; stored_w = stored_w or out_w
    if not (os.path.exists(log) and 'ARVAR ALL DONE' in open(log).read()): sys.exit('read refused: the lane log has no ARVAR ALL DONE')
    if os.path.exists(out_f) or os.path.exists(mark): sys.exit(f'read refused: {os.path.basename(out_f)} or its read marker exists (the study is read once)')
    os.makedirs(os.path.dirname(out_f), exist_ok=True); open(mark, 'w').write(time.strftime('%Y-%m-%d %H:%M:%S') + '\n')
    res = dict(study='ARVAR', variant=dict(facet_E=30.0, facet_contact=dict(laugon=0, two_pass=0)), windows={}, insertions={}); outs = {}; bands = {}
    for p in DESIGNS:
        old = sorted(glob.glob(R + f'{STORED_I}/{p}_gpu*'))
        for w in ROT + ((CAL_WINDOW,) if p == CAL_DESIGN else ()):
            new, ins, win, wd, wall = facts(R, p, w); row = None; curve = None
            rerr = None
            if os.path.exists(wd + '/cage_nodes.txt'):
                try: r = M.read(wd)
                except Exception as ex: r = None; rerr = f'{type(ex).__name__}: {ex}'[:300]       # the unchanged read program could not read this window: no answer, listed, never a result
                if r is not None:
                    os.makedirs(out_w, exist_ok=True); json.dump(r, open(os.path.join(out_w, f'{WSET}__{p}__{w}.json'), 'w'), indent=1)
                    curve = r.get('curve'); row = {k: v for k, v in r.items() if k != 'curve'}
            o = window_outcome(row, ins, win); b = reading_band(curve) if o.get('outcome') in ANSWERED else dict(top=None, mid=None, bottom=None, mu_last=None)
            if rerr: o = dict(outcome='no_answer', kind='read_error', x=None, hold_reached_valid=None, read_error=rerr); res.setdefault('read_errors', []).append(f'{p}/{w}: {rerr}')
            outs[f'{p}/{w}'] = o; bands[f'{p}/{w}'] = b
            res['windows'][f'{p}/{w}'] = dict(o, reading_band=b, window_run=win, window=row, wall_s=wall)
            print(p, w, o['outcome'], o['kind'], 'x', o['x'], '| hold', o['hold_reached_valid'], '| t_end', (row or {}).get('t_end'), '| ended', (row or {}).get('ended'))
        g2 = None; g3 = None
        if ins.get('reached') and len(old) == 1 and os.path.exists(new[0] + '/cage_nodes.txt'): g2 = MG.gate2(*MG.end_state(new[0]), *MG.end_state(old[0]))
        pri = sorted(glob.glob(R + f'{PRIOR_I}/{p}_gpu*'))
        if ins.get('reached') and len(pri) == 1 and os.path.exists(pri[0] + '/cage_nodes.txt'): g3 = MG.gate2(*MG.end_state(new[0]), *MG.end_state(pri[0]))
        try: iw = json.load(open(new[0] + '/resources.json')).get('wall_s') if new else None
        except (OSError, ValueError): iw = None
        res['insertions'][p] = dict(facts=ins, state=insertion_state(ins) or 'reached', gate_vs_official_insertion=g2, gate_vs_ardiag_C_insertion=g3, wall_s=iw)
        print(p, 'insertion', res['insertions'][p]['state'], '| end state against the official insertion within 0.031 mm:', (g2 or {}).get('passed'))
    rot = {k: outs[k] for k in ROT6}; res['verdict'] = study_verdict(rot); res['tally'] = tally(rot)
    # p094 inside the variant: the flexion rerun against the stored official flexion window, and each rotation window against the variant's flexion
    kf = f'{CAL_DESIGN}/{CAL_WINDOW}'; st = stored(stored_w, f'{STORED_W}__{CAL_DESIGN}__{CAL_WINDOW}'); sb = reading_band((st or {}).get('curve'))
    res['p094_in_variant'] = dict(flexion=dict(outs[kf], reading_band=bands[kf]), stored_official_flexion=dict(mu_onset=(st or {}).get('mu_onset'), reading_band=sb),
                                  calibration=calibration(outs[kf], bands[kf], sb),
                                  order={w: order_vs_flexion(outs[f'{CAL_DESIGN}/{w}'], bands[f'{CAL_DESIGN}/{w}'], outs[kf], bands[kf]) for w in ROT})
    # side notes, never a conclusion: the repeat of ARDIAG trial C, and the stored lower bounds of the OFFICIAL model beside the variant's values
    pr = stored(stored_w, f'{PRIOR_W}__p094__AR_left') or {}
    res['repeat_of_ardiag_C'] = dict(stored={k: pr.get(k) for k in ('status', 't_end', 'mu_end', 'd_end_mm', 'ended')},
                                     now={k: (res['windows']['p094/AR_left']['window'] or {}).get(k) for k in ('status', 't_end', 'mu_end', 'd_end_mm', 'ended')})
    side = {}
    for p in DESIGNS:
        on = {}
        for w in MG.WINDOWS:
            s = stored(stored_w, f'{STORED_W}__{p}__{w}') or {}
            if s.get('status') == 'onset' and s.get('mu_onset') is not None: on[w] = s['mu_onset']
        side[p] = dict(official_lower_bound=(max(on.values()) if on else None), official_lower_bound_motion=(max(on, key=on.get) if on else None),
                       variant_rotation={w: dict(outcome=outs[f'{p}/{w}']['outcome'], kind=outs[f'{p}/{w}']['kind'], x=outs[f'{p}/{w}']['x']) for w in ROT})
    res['cross_model_side_table'] = dict(note='two different models side by side; the pre-registration allows no conclusion from this table', designs=side)
    res['gpu_seconds'] = sum(float(v.get('wall_s') or 0) for v in list(res['windows'].values()) + list(res['insertions'].values()))
    tmp = out_f + '.tmp'; json.dump(res, open(tmp, 'w'), indent=1, ensure_ascii=False); os.replace(tmp, out_f)
    print('study verdict:', res['verdict'], '| rotation windows with an answer in the hold:', res['tally']['answered_in_hold'], 'of 6 (reached the hold in a valid window:',
          str(res['tally']['hold_reached_valid']) + ') | no slip reading in any window:', res['tally']['no_slip_reading_in_any_window'])
    return res


if __name__ == '__main__':
    if sys.argv[1:] == ['--test']: sys.exit(0 if selftest() else 1)
    if sys.argv[1:]: sys.exit('arvar_read.py: unknown argument(s) %s; a call with no argument is the one read; allowed: --test' % sys.argv[1:])
    read_study(M.R, M.OUT, os.path.join(M.E, 'results/method/fric/arvar.json'))
