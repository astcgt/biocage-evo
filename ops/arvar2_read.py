"""ARVAR2 read-out and rules (pre-registration results/method/fric/ARVAR2_PREREGISTRATION.md; platform pending item 107, option A).

Study: two more windows of the friction ramp test in the FACET VARIANT of ARVAR (facet cartilage E 30 MPa, facet contact pure penalty with one-way
search): p110 flexion and p036 LB_left. Each is the motion behind the design's lower bound in the OFFICIAL model (MURAMPG: 0.2082 and 0.1672).
With them the sentence that ARVAR could say for p094 only can be said, or not, for the other two pass-list designs:
"in the variant, the rotation and the motion behind the lower bound: which slips first (or not told apart)".
The window read-out is read() of ops/muramp_read.py, unchanged. The window rules (five outcomes), the reading band, the overlap rule, the order rule
and the calibration are the functions of ops/arvar_read.py, unchanged (imported, not copied). The rotation windows are NOT run again: their
outcomes and bands are taken from the stored study file of ARVAR, results/method/fric/arvar.json (read 2026-12-27, one read).

Study verdict (study_verdict), over the TWO new windows, on the question "does each of the two reference windows give a slip reading in the variant,
so that the order sentence and the calibration exist for p110 and p036":
  不通過   at least one of the two windows is 'not_computable' (the variant does not carry a motion that the official model computes)
  通過     both windows are 'slip_reading' (valid window, hold reached, posture held, onset read)
  無法判定  anything else ('no_slip_down_to', 'posture_not_held', 'no_answer' in at least one window, and no 'not_computable')
The order values (reference first, rotation first, not separable, no comparison) and the calibrations are RESULTS of the study, whatever they are;
they are not part of the verdict. A value of the variant is never a design value.
The read is refused until the lane log ends with ARVAR2 ALL DONE, and when the study file, its read marker or one of the two window read-outs
exists (ONE read, no partial read). It writes only: the two window read-outs, the study file and its read marker.
usage: python3 ops/arvar2_read.py            -> results/method/muramp/pilot_arvarr__p110__flexion.json, pilot_arvarr__p036__LB_left.json,
                                               results/method/fric/arvar2.json
       python3 ops/arvar2_read.py --test
"""
import os, sys, json, time, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import arvar_read as AR
M, MG = AR.M, AR.MG
WSET, STORED_W = AR.WSET, AR.STORED_W
REF = (('p110', 'flexion'), ('p036', 'LB_left'))          # the motion behind the lower bound of the design in the official model (MURAMPG)
REF2 = tuple(f'{p}/{w}' for p, w in REF)
ROT = AR.ROT
PRIOR = dict(design='p094', window='flexion')              # ARVAR's own reference window, stored
ORDER_NAME = dict(rotation_first='rotation_first', flexion_first='reference_first', not_separable='not_separable', no_comparison='no_comparison')
assert REF2 == ('p110/flexion', 'p036/LB_left') and all(w in MG.WINDOWS and w not in ROT for _, w in REF)


def study_verdict(outs):
    """outs: {'<design>/<window>': window_outcome dict} of the two reference windows (a missing key = not run). Pure rule of the pre-registration."""
    o = [outs.get(k) or dict(outcome='no_answer', kind='not_run') for k in REF2]
    if any(x.get('outcome') == 'not_computable' for x in o): return '不通過'
    if all(x.get('outcome') == 'slip_reading' for x in o): return '通過'
    return '無法判定'


def order_vs_reference(rot_out, rot_band, ref_out, ref_band):
    """The order rule of ARVAR (order_vs_flexion, unchanged), with the reference window of the design in the place of p094's flexion window."""
    return ORDER_NAME[AR.order_vs_flexion(rot_out, rot_band, ref_out, ref_band)]


def order_count(orders):
    """orders: {'<design>/<rotation window>': order name}. -> counts by name (a summary of results, not a verdict)."""
    n = {}
    for v in orders.values(): n[v] = n.get(v, 0) + 1
    return n


def selftest():
    ok = AR.selftest()
    S = dict(outcome='slip_reading', kind='onset', x=0.2, hold_reached_valid=True); H = dict(outcome='no_slip_down_to', kind='ramp_end', x=0.03, hold_reached_valid=True)
    NC = dict(outcome='not_computable', kind='stalled_before_hold', x=None, hold_reached_valid=False); NA = dict(outcome='no_answer', kind='cut_after_hold', x=0.2, hold_reached_valid=True)
    PN = dict(outcome='posture_not_held', kind='drive_drift', x=None, hold_reached_valid=True); two = lambda a, b: dict(zip(REF2, (a, b)))
    ok &= study_verdict(two(S, S)) == '通過' and study_verdict(two(S, NC)) == '不通過' and study_verdict(two(NC, NA)) == '不通過'
    ok &= all(study_verdict(two(S, x)) == '無法判定' for x in (H, NA, PN)) and study_verdict({}) == '無法判定' and study_verdict({REF2[0]: S}) == '無法判定'
    ok &= study_verdict(two(H, H)) == '無法判定'                                  # no slip reading down to the end of the ramp is not a pass and not a failure
    F = dict(top=0.22, mid=0.205, bottom=0.19); FO = dict(outcome='slip_reading', kind='onset', x=0.205, hold_reached_valid=True)
    ok &= order_vs_reference(S, dict(top=0.13, mid=0.12, bottom=0.11), FO, F) == 'reference_first' and order_vs_reference(S, dict(top=0.27, mid=0.25, bottom=0.23), FO, F) == 'rotation_first'
    ok &= order_vs_reference(S, dict(top=0.21, mid=0.20, bottom=0.18), FO, F) == 'not_separable' and order_vs_reference(S, dict(top=0.13, mid=0.07, bottom=0.03), H, F) == 'no_comparison'
    ok &= order_vs_reference(dict(H, x=0.03), dict(top=0.0775, mid=None, bottom=None), FO, F) == 'reference_first' and order_vs_reference(NA, dict(top=None), FO, F) == 'no_comparison'
    ok &= order_count({'a': 'reference_first', 'b': 'reference_first', 'c': 'not_separable'}) == dict(reference_first=2, not_separable=1)
    print('arvar2_read selftest', 'OK' if ok else 'FAIL'); return bool(ok)


def sha(f):
    h = hashlib.sha256()
    with open(f, 'rb') as i:
        for b in iter(lambda: i.read(1 << 20), b''): h.update(b)
    return h.hexdigest()


def same_solver(R, p, w):
    """True when the launch record of the new window names the same solver program and library (sha256) as the launch records of the design's two
    rotation windows of ARVAR; None when a record or a field is missing. A description for the conclusion audit, not a gate."""
    def rec(x):
        try: d = json.load(open(R + f'{WSET}/{p}/launch_{x}.json'))
        except (OSError, ValueError): return None
        return (d.get('febio_sha256'), d.get('lib_sha256'))
    new = rec(w); old = [rec(x) for x in ROT]
    if new is None or None in new or any(o is None or None in o for o in old): return None
    return all(o == new for o in old)


def read_study(root, out_w, out_f, prior_f, stored_w=None):
    """root: folder that holds the sets and the lane log (with a slash at the end; production: M.R); out_w: folder of the window read-outs;
    out_f: the study file; prior_f: the stored study file of ARVAR; stored_w: folder of the stored read-outs of MURAMPG (default out_w).
    A check in a scratch folder calls it with stand-in sets."""
    R = root; log = R + 'pilot_arvar2_lane.log'; mark = out_f + '.read_started'; stored_w = stored_w or out_w
    new_w = {k: os.path.join(out_w, f'{WSET}__{k.replace("/", "__")}.json') for k in REF2}
    if not (os.path.exists(log) and 'ARVAR2 ALL DONE' in open(log).read()): sys.exit('read refused: the lane log has no ARVAR2 ALL DONE')
    if os.path.exists(out_f) or os.path.exists(mark): sys.exit(f'read refused: {os.path.basename(out_f)} or its read marker exists (the study is read once)')
    there = [f for f in new_w.values() if os.path.exists(f)]
    if there: sys.exit(f'read refused: a window read-out of this study exists already ({os.path.basename(there[0])})')
    try: prior = json.load(open(prior_f))
    except (OSError, ValueError) as ex: sys.exit(f'read refused: the stored study file of ARVAR cannot be read ({type(ex).__name__})')
    if prior.get('study') != 'ARVAR' or any(f'{p}/{w}' not in prior.get('windows', {}) for p, _ in REF for w in ROT): sys.exit('read refused: the stored study file of ARVAR does not hold the four rotation windows')
    os.makedirs(os.path.dirname(out_f), exist_ok=True); open(mark, 'w').write(time.strftime('%Y-%m-%d %H:%M:%S') + '\n')
    res = dict(study='ARVAR2', variant=dict(facet_E=30.0, facet_contact=dict(laugon=0, two_pass=0)), prior_study_file=dict(name='results/method/fric/arvar.json', sha256=sha(prior_f)),
               windows={}, designs={}); outs = {}; bands = {}
    for p, w in REF:
        k = f'{p}/{w}'; new, ins, win, wd, wall = AR.facts(R, p, w); row = None; curve = None; rerr = None
        if os.path.exists(wd + '/cage_nodes.txt'):
            try: r = M.read(wd)
            except Exception as ex: r = None; rerr = f'{type(ex).__name__}: {ex}'[:300]        # the unchanged read program could not read this window: no answer, listed, never a result
            if r is not None:
                os.makedirs(out_w, exist_ok=True); json.dump(r, open(new_w[k], 'w'), indent=1)
                curve = r.get('curve'); row = {a: v for a, v in r.items() if a != 'curve'}
        o = AR.window_outcome(row, ins, win); b = AR.reading_band(curve) if o.get('outcome') in AR.ANSWERED else dict(top=None, mid=None, bottom=None, mu_last=None)
        if rerr: o = dict(outcome='no_answer', kind='read_error', x=None, hold_reached_valid=None, read_error=rerr); res.setdefault('read_errors', []).append(f'{k}: {rerr}')
        outs[k] = o; bands[k] = b
        res['windows'][k] = dict(o, reading_band=b, window_run=win, insertion=dict(facts=ins, state=AR.insertion_state(ins) or 'reached'), window=row, wall_s=wall)
        print(p, w, o['outcome'], o['kind'], 'x', o['x'], '| hold', o['hold_reached_valid'], '| t_end', (row or {}).get('t_end'), '| ended', (row or {}).get('ended'))
    res['verdict'] = study_verdict(outs); orders = {}
    for p, w in REF:
        k = f'{p}/{w}'; st = AR.stored(stored_w, f'{STORED_W}__{p}__{w}'); sb = AR.reading_band((st or {}).get('curve')); od = {}
        for rw in ROT:
            pw = prior['windows'][f'{p}/{rw}']; po = {a: pw.get(a) for a in ('outcome', 'kind', 'x', 'hold_reached_valid')}
            od[rw] = dict(order=order_vs_reference(po, pw.get('reading_band') or {}, outs[k], bands[k]), rotation=dict(po, reading_band=pw.get('reading_band')))
            orders[f'{p}/{rw}'] = od[rw]['order']
        res['designs'][p] = dict(reference_window=w, reference=dict(outs[k], reading_band=bands[k]), stored_official_reference=dict(mu_onset=(st or {}).get('mu_onset'), reading_band=sb),
                                 calibration=AR.calibration(outs[k], bands[k], sb), order=od, same_solver_as_rotation_windows=same_solver(R, p, w))
    # side note, never a conclusion of THIS study: the stored order values of p094 from ARVAR beside the four new ones
    pv = prior.get('p094_in_variant', {})
    res['three_designs_side_table'] = dict(note='p094 from the stored study file of ARVAR (its reference window is flexion), p110 and p036 from this study; values of the variant only, no design value',
                                           orders=dict({f'p094/{rw}': ORDER_NAME.get(v, v) for rw, v in (pv.get('order') or {}).items()}, **orders),
                                           calibration=dict(p094=pv.get('calibration'), **{p: res['designs'][p]['calibration'] for p, _ in REF}))
    res['order_counts_new'] = order_count(orders); res['gpu_seconds'] = sum(float(v.get('wall_s') or 0) for v in res['windows'].values())
    tmp = out_f + '.tmp'; json.dump(res, open(tmp, 'w'), indent=1, ensure_ascii=False); os.replace(tmp, out_f)
    print('study verdict:', res['verdict'], '| orders of the four rotation windows:', res['order_counts_new'],
          '| calibration:', {p: (res['designs'][p]['calibration'].get('shift'), res['designs'][p]['calibration'].get('moved')) for p, _ in REF})
    return res


if __name__ == '__main__':
    if sys.argv[1:] == ['--test']: sys.exit(0 if selftest() else 1)
    if sys.argv[1:]: sys.exit('arvar2_read.py: unknown argument(s) %s; a call with no argument is the one read; allowed: --test' % sys.argv[1:])
    read_study(M.R, M.OUT, os.path.join(M.E, 'results/method/fric/arvar2.json'), os.path.join(M.E, 'results/method/fric/arvar.json'))
