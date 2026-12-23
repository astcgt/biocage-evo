"""ARDIAG read-out and rule (pre-registration results/method/fric/ARDIAG_PREREGISTRATION.md): bounded diagnosis of the axial-rotation ramp window.

Question: does ONE registered change of the facet-joint model let the window AR_left of p094 reach its hold (t 3.9) and give a ramp read-out?
The window read-out is read() of ops/muramp_read.py, unchanged. Per trial (A, B, C):
  state  'resolved'                 the hold was reached and the read-out is 'onset' or 'no_onset_to_end'
         'hold_reached_unresolved'  the hold was reached, the run stopped before an answer
         'stalled_before_hold'      the window ran and did not reach the hold (the MURAMPG result for this window)
         'stalled_before_hold' needs the evidence of a stall: an end by the solver's own error or by the watchdog's stall rule, and no time cap
         'cut_before_hold'          the window was cut by the 2.2-hour cap or from outside before the hold: no answer about the change
         'interrupted'              a step was started and has no end record, or was cut from outside: no answer (never rerun)
         'invalid_window'           the window dropped stiffness entries or has no stick-memory evidence line: no answer in either direction
         'no_output'                the window was started and ended and left no node log: no answer
         'insertion_failed'         the insertion with the change ended by the solver's error or the watchdog's stall stop, short of its checkpoint
         'insertion_capped'         the insertion was stopped at its registered time cap (marker TIME_CAP_insertion): no answer about the change
         'not_run'                  no window folder (trial C when A or B ended normally; a refused start: a run folder without started_at is not a start)
  insertion gate (not a verdict gate; it says what the result may be used for): end state of the new insertion against the stored MURAMPG insertion of
         p094, every component within 0.031 mm (gate2 of ops/murampg_read.py). Not passed -> the facet change moved the insertion end state, so a value of
         this window cannot be combined with the four motions measured in MURAMPG.
  study verdict: 通過 = at least one trial 'resolved'; 不通過 = trials A, B and C all ran and each is 'stalled_before_hold' or 'insertion_failed';
         無法判定 = anything else.
The read is refused until the driver log ends with ARDIAG ALL DONE, and when results/method/fric/ardiag.json exists (one read, no partial read).
usage: python3 ops/ardiag_read.py            -> results/method/muramp/pilot_ardiag<T>r__p094__AR_left.json, results/method/fric/ardiag.json
       python3 ops/ardiag_read.py --test
"""
import os, sys, json, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import muramp_read as M, murampg_read as MG, f13fric_read as F13
TRIALS = ('A', 'B', 'C'); DESIGN = 'p094'; WINDOW = 'AR_left'; STORED = 'pilot_murampG'


def insertion_state(f):
    """f: facts of the insertion (started = h18 wrote started_at; capped = the lane's marker TIME_CAP_insertion; end_record = h18 wrote resources.json;
    reached = the audited checkpoint test; error_end = the solver log ends with its error line or carries the watchdog's stop).
    -> None when the insertion went through to its checkpoint, else the state it fixes for the trial.
    Amendment 2 before any run (QA D-20261224-30): an insertion that was cut from outside (no end record, or an end record with neither an error end
    of the solver nor a watchdog stop) is 'interrupted', not 'insertion_failed': it says nothing about the change."""
    if f.get('capped'): return 'insertion_capped'
    if not f.get('started'): return 'not_run'
    if f.get('reached'): return None
    if not f.get('end_record') or not f.get('error_end'): return 'interrupted'
    return 'insertion_failed'


def trial_state(row, ins, win):
    """row: read-out of the window (dict) or None when the window folder has no node log; ins: facts of the insertion (insertion_state); win: facts of
    the window run (started = h47 wrote started_at_<window>; end_record = resources_<window>.json exists; time_cap, interrupted_mark = the lane's
    markers; drops = stiffness entries dropped outside the matrix profile, counted in the window's stderr log; stick_memory = the patch-7 evidence
    line of the window's solver log says stick_memory = 1).
    'resolved' follows the status of the unchanged read program, and (amendment 2, QA D-20261224-34 point 1) needs a valid window: no dropped
    stiffness entry and the stick-memory evidence line. A window that stopped early with mu_limit 'above 0.3' and no onset is
    'hold_reached_unresolved'; its limit state is reported, it is not counted as resolved.
    'stalled_before_hold' (the only window state that counts towards 不通過) needs the evidence of a stall: no hold, an end by the solver's own error
    or by the watchdog's stall rule, and no time cap. A window cut by the 2.2-hour cap or from outside before the hold is 'cut_before_hold'
    (amendment 2, QA D-20261224-31); a window with a start and no end record, or read as 'running', is 'interrupted' (QA D-20261224-30)."""
    s = insertion_state(ins)
    if s: return s
    if not win.get('started'): return 'not_run'
    if win.get('interrupted_mark') or not (win.get('end_record') or win.get('time_cap')): return 'interrupted'
    if row is None: return 'no_output'
    if row.get('status') == 'running': return 'interrupted'
    if win.get('drops') or not win.get('stick_memory'): return 'invalid_window'
    if not row.get('hold_reached'):
        if win.get('time_cap') or not (row.get('ended') == 'ERROR' or row.get('watchdog')): return 'cut_before_hold'
        return 'stalled_before_hold'
    return 'resolved' if row.get('status') in ('onset', 'no_onset_to_end') else 'hold_reached_unresolved'


def study_verdict(states):
    """states: {trial: state}. Pure rule of the pre-registration."""
    s = [states.get(t, 'not_run') for t in TRIALS]
    if any(x == 'resolved' for x in s): return '通過'
    if all(x in ('stalled_before_hold', 'insertion_failed') for x in s): return '不通過'
    return '無法判定'


def selftest():
    r = lambda reached, status, ended='ERROR', wd=False: dict(hold_reached=reached, status=status, ended=ended, watchdog=wd)
    I = dict(started=True, end_record=True, reached=True); W = dict(started=True, end_record=True, drops=0, stick_memory=True)
    ts = trial_state; ok = ts(r(True, 'onset'), I, W) == 'resolved' and ts(r(True, 'no_onset_to_end', 'NORMAL'), I, W) == 'resolved'
    ok &= ts(r(True, 'stopped_unresolved'), I, W) == 'hold_reached_unresolved' and ts(r(False, 'not_computable_ramp'), I, W) == 'stalled_before_hold'
    ok &= ts(r(False, 'not_computable_ramp', 'STOPPED', True), I, W) == 'stalled_before_hold'                 # the watchdog's stall stop is a stall
    ok &= ts(r(False, 'onset'), I, W) == 'stalled_before_hold'                                                # no hold, no answer, whatever the status field says
    ok &= ts(dict(hold_reached=True, status='stopped_unresolved', mu_limit='above 0.3', ended='ERROR'), I, W) == 'hold_reached_unresolved'
    # cut from outside or by the cap before the hold: no answer, never a failure
    ok &= ts(r(False, 'not_computable_ramp', 'STOPPED'), I, W) == 'cut_before_hold' and ts(r(False, 'not_computable_ramp'), I, dict(W, time_cap=True)) == 'cut_before_hold'
    ok &= ts(r(False, 'not_computable_ramp', 'STOPPED'), I, dict(started=True, time_cap=True, drops=0, stick_memory=True)) == 'cut_before_hold'
    ok &= ts(r(False, 'running', 'running or not started'), I, dict(W, end_record=False)) == 'interrupted' and ts(r(True, 'onset'), I, dict(W, interrupted_mark=True)) == 'interrupted'
    ok &= ts(r(False, 'running', 'running or not started'), I, W) == 'interrupted' and ts(None, I, W) == 'no_output' and ts(None, I, dict(started=False)) == 'not_run' and ts(None, I, {}) == 'not_run'
    # a window that is not valid gives no answer in either direction
    ok &= ts(r(True, 'onset'), I, dict(W, drops=3)) == 'invalid_window' and ts(r(True, 'onset'), I, dict(W, stick_memory=False)) == 'invalid_window' and ts(r(False, 'not_computable_ramp'), I, dict(W, drops=1)) == 'invalid_window'
    # a capped onset (time cap after the onset) stays resolved, as registered
    ok &= ts(r(True, 'onset', 'STOPPED'), I, dict(started=True, time_cap=True, drops=0, stick_memory=True)) == 'resolved'
    # insertion
    ok &= ts(None, dict(started=False), {}) == 'not_run' and ts(None, {}, {}) == 'not_run' and ts(r(True, 'onset'), dict(started=True, capped=True), W) == 'insertion_capped'
    ok &= ts(r(True, 'onset'), dict(started=True, end_record=True, reached=False, error_end=True), W) == 'insertion_failed'
    ok &= ts(None, dict(started=True, end_record=False, reached=False), {}) == 'interrupted' and ts(None, dict(started=True, end_record=True, reached=False, error_end=False), {}) == 'interrupted'
    v = study_verdict
    ok &= v(dict(A='resolved', B='stalled_before_hold', C='not_run')) == '通過' and v(dict(A='stalled_before_hold', B='stalled_before_hold', C='resolved')) == '通過'
    ok &= v(dict(A='stalled_before_hold', B='stalled_before_hold', C='stalled_before_hold')) == '不通過' and v(dict(A='insertion_failed', B='stalled_before_hold', C='insertion_failed')) == '不通過'
    ok &= v(dict(A='stalled_before_hold', B='stalled_before_hold', C='not_run')) == '無法判定' and v(dict(A='stalled_before_hold', B='stalled_before_hold')) == '無法判定'
    ok &= v(dict(A='hold_reached_unresolved', B='stalled_before_hold', C='stalled_before_hold')) == '無法判定' and v({}) == '無法判定'
    for x in ('insertion_capped', 'interrupted', 'cut_before_hold', 'invalid_window', 'no_output'): ok &= v(dict(A=x, B='stalled_before_hold', C='stalled_before_hold')) == '無法判定'
    print('ardiag_read selftest', 'OK' if ok else 'FAIL'); return bool(ok)


def read_study(root, out_w, out_f):
    """root: folder that holds the sets and the driver log (with a slash at the end; production: M.R); out_w: folder of the window read-outs;
    out_f: the study file. A check in a scratch folder calls it with stand-in sets."""
    R = root; log = R + 'pilot_ardiag_lane.log'
    if not (os.path.exists(log) and 'ARDIAG ALL DONE' in open(log).read()): sys.exit('read refused: the driver log has no ARDIAG ALL DONE')
    if os.path.exists(out_f): sys.exit(f'read refused: {os.path.basename(out_f)} exists (the study is read once)')
    old = sorted(glob.glob(R + f'{STORED}/{DESIGN}_gpu*')); res = dict(design=DESIGN, window=WINDOW, trials={})
    for T in TRIALS:
        new = sorted(glob.glob(R + f'pilot_ardiag{T}/{DESIGN}_gpu*')); ins_ok = None; g2 = None
        ins = dict(started=False, capped=os.path.exists(R + f'pilot_ardiag{T}/TIME_CAP_insertion'))
        # started = h18 wrote started_at; a run folder without it is a refused start (QA D-20261223-70): no insertion, state not_run, never 'failed'.
        # ended at its checkpoint = the audited test of ops/f13fric_read.py (QA D-20261223-71: normal end line, last converged time 3.5, checkpoint file).
        if new and os.path.exists(new[0] + '/started_at'):
            ins_ok = bool(len(new) == 1 and F13.insertion_end(new[0])['reached'])
            tail = open(new[0] + '/case.log', errors='ignore').read()[-6000:] if os.path.exists(new[0] + '/case.log') else ''
            ins.update(started=True, end_record=os.path.exists(new[0] + '/resources.json'), reached=ins_ok, error_end=('E R R O R' in tail or 'watchdog' in tail))
            if ins_ok and len(old) == 1 and os.path.exists(new[0] + '/cage_nodes.txt'): g2 = MG.gate2(*MG.end_state(new[0]), *MG.end_state(old[0]))
        wd = R + f'pilot_ardiag{T}r/{DESIGN}/w_{WINDOW}'; row = None
        if os.path.exists(wd + '/cage_nodes.txt'):
            r = M.read(wd); os.makedirs(out_w, exist_ok=True); json.dump(r, open(os.path.join(out_w, f'pilot_ardiag{T}r__{DESIGN}__{WINDOW}.json'), 'w'), indent=1)
            row = {k: v for k, v in r.items() if k != 'curve'}
        cd = R + f'pilot_ardiag{T}r/{DESIGN}'
        try: wall = json.load(open(cd + f'/resources_{WINDOW}.json')).get('wall_s')
        except (OSError, ValueError): wall = None
        # validity of the window, by the two tests of the launcher's end record (h47), made here on the window's own logs so that a run cut at the cap
        # (no end record) is tested too: dropped stiffness entries in the stderr log, patch-7 evidence line of the stick memory in the solver log
        err = open(cd + f'/stderr_{WINDOW}.log', errors='ignore').read() if os.path.exists(cd + f'/stderr_{WINDOW}.log') else ''
        lg = open(wd + '/case.log', errors='ignore').read() if os.path.exists(wd + '/case.log') else ''
        win = dict(started=os.path.exists(cd + f'/started_at_{WINDOW}'), end_record=os.path.exists(cd + f'/resources_{WINDOW}.json'), time_cap=os.path.exists(cd + f'/TIME_CAP_{WINDOW}'),
                   interrupted_mark=os.path.exists(cd + f'/INTERRUPTED_not_rerun_{WINDOW}'), drops=err.count('CRSSparseMatrix::add'),
                   stick_memory=any('stick_memory = 1' in l for l in lg.splitlines() if 'BIOCAGE patch 7' in l))
        st = trial_state(row, ins, win)
        res['trials'][T] = dict(state=st, insertion=ins, insertion_gate=g2, window_run=win, window=row, wall_s=wall, never_started=os.path.exists(cd + f'/NOT_STARTED_{WINDOW}'))
        print(T, st, '| insertion normal', ins_ok, '| insertion gate', (g2 or {}).get('passed'), '| window', (row or {}).get('status'), 'hold reached', (row or {}).get('hold_reached'), 't_end', (row or {}).get('t_end'))
    res['verdict'] = study_verdict({T: d['state'] for T, d in res['trials'].items()})
    json.dump(res, open(out_f, 'w'), indent=1, ensure_ascii=False); print('study verdict:', res['verdict'])
    return res


if __name__ == '__main__':
    if sys.argv[1:] == ['--test']: sys.exit(0 if selftest() else 1)
    if sys.argv[1:]: sys.exit('ardiag_read.py: unknown argument(s) %s; a call with no argument is the one read; allowed: --test' % sys.argv[1:])
    read_study(M.R, M.OUT, os.path.join(M.E, 'results/method/fric/ardiag.json'))
