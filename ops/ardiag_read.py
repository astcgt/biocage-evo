"""ARDIAG read-out and rule (pre-registration results/method/fric/ARDIAG_PREREGISTRATION.md): bounded diagnosis of the axial-rotation ramp window.

Question: does ONE registered change of the facet-joint model let the window AR_left of p094 reach its hold (t 3.9) and give a ramp read-out?
The window read-out is read() of ops/muramp_read.py, unchanged. Per trial (A, B, C):
  state  'resolved'                 the hold was reached and the read-out is 'onset' or 'no_onset_to_end'
         'hold_reached_unresolved'  the hold was reached, the run stopped before an answer
         'stalled_before_hold'      the window ran and did not reach the hold (the MURAMPG result for this window)
         'insertion_failed'         the insertion with the change did not end normally with a checkpoint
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


def trial_state(row, insertion_ok, insertion_capped=False):
    """row: read-out of the window (dict) or None when the window folder has no node log; insertion_ok: the insertion ended normally with a checkpoint
    (None = no insertion folder); insertion_capped: the lane stopped the insertion at its time cap.
    'resolved' follows the status of the unchanged read program only: a window that stopped early with mu_limit 'above 0.3' (a limit already exceeded at
    the start of the hold) and no onset is 'hold_reached_unresolved'; its limit state is reported, it is not counted as resolved."""
    if insertion_capped: return 'insertion_capped'
    if insertion_ok is False: return 'insertion_failed'
    if row is None: return 'not_run'
    if not row.get('hold_reached'): return 'stalled_before_hold'
    return 'resolved' if row.get('status') in ('onset', 'no_onset_to_end') else 'hold_reached_unresolved'


def study_verdict(states):
    """states: {trial: state}. Pure rule of the pre-registration."""
    s = [states.get(t, 'not_run') for t in TRIALS]
    if any(x == 'resolved' for x in s): return '通過'
    if all(x in ('stalled_before_hold', 'insertion_failed') for x in s): return '不通過'
    return '無法判定'


def selftest():
    r = lambda reached, status: dict(hold_reached=reached, status=status)
    ok = trial_state(r(True, 'onset'), True) == 'resolved' and trial_state(r(True, 'no_onset_to_end'), True) == 'resolved'
    ok &= trial_state(r(True, 'stopped_unresolved'), True) == 'hold_reached_unresolved' and trial_state(r(False, 'not_computable_ramp'), True) == 'stalled_before_hold'
    ok &= trial_state(None, True) == 'not_run' and trial_state(None, None) == 'not_run' and trial_state(r(True, 'onset'), False) == 'insertion_failed'
    ok &= trial_state(r(False, 'onset'), True) == 'stalled_before_hold'                         # no hold, no answer, whatever the status field says
    ok &= trial_state(None, False, True) == 'insertion_capped' and trial_state(dict(hold_reached=True, status='stopped_unresolved', mu_limit='above 0.3'), True) == 'hold_reached_unresolved'
    ok &= study_verdict(dict(A='insertion_capped', B='stalled_before_hold', C='stalled_before_hold')) == '無法判定'
    v = study_verdict
    ok &= v(dict(A='resolved', B='stalled_before_hold', C='not_run')) == '通過' and v(dict(A='stalled_before_hold', B='stalled_before_hold', C='resolved')) == '通過'
    ok &= v(dict(A='stalled_before_hold', B='stalled_before_hold', C='stalled_before_hold')) == '不通過' and v(dict(A='insertion_failed', B='stalled_before_hold', C='insertion_failed')) == '不通過'
    ok &= v(dict(A='stalled_before_hold', B='stalled_before_hold', C='not_run')) == '無法判定' and v(dict(A='stalled_before_hold', B='stalled_before_hold')) == '無法判定'
    ok &= v(dict(A='hold_reached_unresolved', B='stalled_before_hold', C='stalled_before_hold')) == '無法判定' and v({}) == '無法判定'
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
        # started = h18 wrote started_at; a run folder without it is a refused start (QA D-20261223-70): no insertion, state not_run, never 'failed'.
        # ended at its checkpoint = the audited test of ops/f13fric_read.py (QA D-20261223-71: normal end line, last converged time 3.5, checkpoint file).
        if new and os.path.exists(new[0] + '/started_at'):
            ins_ok = bool(len(new) == 1 and F13.insertion_end(new[0])['reached'])
            if ins_ok and len(old) == 1 and os.path.exists(new[0] + '/cage_nodes.txt'): g2 = MG.gate2(*MG.end_state(new[0]), *MG.end_state(old[0]))
        wd = R + f'pilot_ardiag{T}r/{DESIGN}/w_{WINDOW}'; row = None
        if os.path.exists(wd + '/cage_nodes.txt'):
            r = M.read(wd); os.makedirs(out_w, exist_ok=True); json.dump(r, open(os.path.join(out_w, f'pilot_ardiag{T}r__{DESIGN}__{WINDOW}.json'), 'w'), indent=1)
            row = {k: v for k, v in r.items() if k != 'curve'}
        cd = R + f'pilot_ardiag{T}r/{DESIGN}'
        try: wall = json.load(open(cd + f'/resources_{WINDOW}.json')).get('wall_s')
        except (OSError, ValueError): wall = None
        capped = os.path.exists(R + f'pilot_ardiag{T}/TIME_CAP_insertion')
        st = trial_state(row, ins_ok, capped)
        res['trials'][T] = dict(state=st, insertion_ended_normally=ins_ok, insertion_time_cap=capped, insertion_gate=g2, window=row, wall_s=wall, time_cap=os.path.exists(cd + f'/TIME_CAP_{WINDOW}'),
                                never_started=os.path.exists(cd + f'/NOT_STARTED_{WINDOW}'), interrupted=os.path.exists(cd + f'/INTERRUPTED_not_rerun_{WINDOW}'))
        print(T, st, '| insertion normal', ins_ok, '| insertion gate', (g2 or {}).get('passed'), '| window', (row or {}).get('status'), 'hold reached', (row or {}).get('hold_reached'), 't_end', (row or {}).get('t_end'))
    res['verdict'] = study_verdict({T: d['state'] for T, d in res['trials'].items()})
    json.dump(res, open(out_f, 'w'), indent=1, ensure_ascii=False); print('study verdict:', res['verdict'])
    return res


if __name__ == '__main__':
    if sys.argv[1:] == ['--test']: sys.exit(0 if selftest() else 1)
    if sys.argv[1:]: sys.exit('ardiag_read.py: unknown argument(s) %s; a call with no argument is the one read; allowed: --test' % sys.argv[1:])
    read_study(M.R, M.OUT, os.path.join(M.E, 'results/method/fric/ardiag.json'))
