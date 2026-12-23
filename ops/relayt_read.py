"""RELAYT read-out (pre-registration results/method/e10/RELAYT_PREREGISTRATION.md; PI pending item 82, option A): does a relay of legs give the
result of one continuous run?  Trial case: platform human_study/al_v2/pilot_relayT/p094 (legs T1, T2 / T2b; ops/relayt_build.py, ops/relayt_lane.sh).
Reference: the stored run A of p094 (CYC8G), a continuous 8-cycle run from the SAME insertion checkpoint, same binary, 6 threads.
Read with methods/e10_cycles.py, unchanged, on two 3-cycle folders made here: read_trial (the logs of T1 and of the T2 leg, one after the other)
and read_ref (the logs of run A up to t 9.75). Number per cycle k = 1..3: d_k = | posterior translation at the extension peak (extreme within
0.25 of the peak time), trial - run A |, mm.
  mechanism gates: T1 normal end, checkpoint written, its source checkpoint unchanged, stick-memory line in the log; the T2 leg the same and
                   computed to t 9.75; the C3 rotation follows the cycle curve in T1 and the REDEFINED curve in the second leg: at EVERY logged
                   state, rotation = neutral + 0.126 x curve(t) within 1e-6 rad (in the hold, t 9.5 -> 9.75, the redefined curve is 0 and the
                   original curve would add up to 0.0504 rad; the hold must hold at least one logged state); the stored run A checkpoint unchanged.
                   (Amendment 1, 2026-12-23, before the start of T1: the first text compared the rotation at the states nearest t 6.0, 9.5 and
                   9.75 and required a logged state within 1e-6 of those times. The stepping is adaptive - run A has no state within 1e-6 of
                   6.0, 9.5 or 9.75 - so that gate would have failed for a reason that is not the mechanism. Tolerance unchanged.)
  comparison gates: the legs ran with the binary, library and solver plug-in of run A (sha256 in the launch records); read_ref reproduces the
                   stored CYC8G record of run A (extension-peak posteriors of cycles 1..3 to 5e-5 mm); both read folders use the insertion
                   log of run A as baseline.
  verdict: a mechanism gate fails                     -> 不通過 (mechanism)
           a comparison gate fails                    -> 無法判定 (the comparison is void)
           d_1, d_2, d_3 all <= TOL = 0.007 mm        -> 通過
           d_1 <= REP = 0.0035 mm and max(d_2, d_3) > TOL -> 不通過 (the hand-over moves the result)
           otherwise                                  -> 無法判定 (a repeat from the same checkpoint already differs too much to isolate the hand-over)
  TOL = half of the smallest cycle-to-cycle change of p094 in its last four cycles (0.015 mm, both runs of CYC8G).
No class, list or label is changed by this program.
usage: python3 ops/relayt_read.py            read once, after the lane printed RELAYT LANE DONE -> results/method/e10/relayt.json
       python3 ops/relayt_read.py --test     self-test of the verdict rule and of the log functions (writes nothing in the repositories)"""
import os, sys, json, glob, shutil, tempfile
E = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); P = os.path.join(os.path.dirname(E), 'biocage_simulation_test_oct2026')
sys.path.insert(0, os.path.join(E, 'methods')); sys.path.insert(0, os.path.join(E, 'ops'))
SRC = 'human_study/al_v2/pilot_cyc8g56GNdt/p094_gpu3'; CD = 'human_study/al_v2/pilot_relayT/p094'
TOL = 0.007; REP = 0.0035; T_END = 9.75; NCYC = 3; LOGS = ('cage_nodes.txt', 'C4_endplate_nodes.txt', 'C3pot.txt')
ROT = 0.126; ROT_ORIG_HOLD = 0.4 * 0.126; ROT_TOL = 1e-6


def verdict(mech_ok, d, valid_ok=True):
    if not mech_ok: return '不通過', 'a mechanism gate failed'
    if not valid_ok: return '無法判定', 'a comparison gate failed: the comparison with run A is void'
    if any(x is None for x in d): return '無法判定', 'a peak of the trial or of the reference was not read'
    if max(d) <= TOL: return '通過', 'every difference is within TOL'
    if d[0] <= REP and max(d[1:]) > TOL: return '不通過', 'the cycle before the hand-over repeats within REP, a cycle after it differs by more than TOL'
    return '無法判定', 'a repeat from the same checkpoint differs too much to isolate the hand-over'


def copy_until(src, dst, t_max, mode='w'):
    """copy the states of a FEBio log with *Time <= t_max (+1e-9); a state = the lines from one *Step line to the next"""
    keep = True; buf = []
    with open(src) as f, open(dst, mode) as g:
        for line in f:
            if line.startswith('*Step'):
                if keep: g.writelines(buf)
                buf = [line]; keep = True
            else:
                buf.append(line)
                if line.startswith('*Time') and float(line.split('=')[1]) > t_max + 1e-9: keep = False
        if keep: g.writelines(buf)


def folder(dst, parts, case_json, schedule):
    """a 3-cycle read folder: logs of the parts one after the other (states up to T_END), case.json (baseline source), schedule with cycles = 3"""
    os.makedirs(dst)
    for lg in LOGS:
        for i, p in enumerate(parts): copy_until(os.path.join(p, lg), os.path.join(dst, lg), T_END, 'w' if i == 0 else 'a')
    shutil.copy(case_json, os.path.join(dst, 'case.json'))
    s = json.load(open(schedule)); s['windows'][0]['cycles'] = NCYC; s['windows'][0]['t1'] = T_END; s['window_cycles'] = dict(s.get('window_cycles') or {}, n=NCYC)
    json.dump(s, open(os.path.join(dst, 'physio_schedule.json'), 'w'), indent=1)


def rot_law(c3pot, neutral, pts, t_from, t_to):
    """largest | C3 rotation about y - (neutral + ROT x curve(t)) | over the logged states with t_from < t <= t_to (+1e-9), and their number.
    curve = linear through pts [(t, value), ...], constant = its last value after the last point (the FEBio default)."""
    import numpy as np, e04_dislocation as e4
    d = e4.read_log(c3pot); ts = np.array(sorted(t for t in d if t_from + 1e-9 < t <= t_to + 1e-9))
    if not len(ts): return None, 0
    th = np.array([float(list(d[t].values())[0][4]) for t in ts]); ct = np.array([p[0] for p in pts]); cv = np.array([p[1] for p in pts])
    return float(np.abs(th - (neutral + ROT * np.interp(ts, ct, cv))).max()), int(len(ts))


def series(wd, u0):
    """posterior translation (mm) at every logged state of a read folder, relative to the baseline vector u0"""
    import numpy as np, e04_dislocation as e4
    cn = e4.read_log(os.path.join(wd, 'cage_nodes.txt')); c4 = e4.read_log(os.path.join(wd, 'C4_endplate_nodes.txt'))
    ts = sorted(t for t in cn if t in c4)
    return np.array(ts), np.array([-(np.array(list(cn[t].values())).mean(0) - np.array(list(c4[t].values())).mean(0) - u0)[0] for t in ts])


def compare(ref_dir, trial_dir, out_dir):
    """e10 on both folders -> per-cycle numbers and differences; the state-by-state difference of the posterior translation per leg (reported only)"""
    import numpy as np, e10_cycles as e10
    R = e10.main(ref_dir, os.path.join(out_dir, 'e10_ref.json')); T = e10.main(trial_dir, os.path.join(out_dir, 'e10_trial.json'))
    ext = lambda r, k: ((r['peaks'][k].get('extension') or {}).get('extreme') or {}).get('posterior_mm')
    flx = lambda r, k: ((r['peaks'][k].get('flexion') or {}).get('extreme') or {}).get('posterior_mm')
    neu = lambda r, k: (r['neutral'][k + 1] or {}).get('posterior_mm')
    ipl = lambda r, k, w: ((r['peaks'][k].get(w) or {}).get('extreme') or {}).get('inplane_mm')
    diff = lambda a, b: None if a is None or b is None else abs(a - b)
    cyc = [dict(cycle=k + 1, extension_peak_posterior_mm=dict(ref=ext(R, k), trial=ext(T, k), diff=diff(ext(R, k), ext(T, k))),
                flexion_peak_posterior_mm=dict(ref=flx(R, k), trial=flx(T, k), diff=diff(flx(R, k), flx(T, k))),
                neutral_posterior_mm=dict(ref=neu(R, k), trial=neu(T, k), diff=diff(neu(R, k), neu(T, k))),
                extension_peak_inplane_mm=dict(ref=ipl(R, k, 'extension'), trial=ipl(T, k, 'extension')),
                flexion_peak_inplane_mm=dict(ref=ipl(R, k, 'flexion'), trial=ipl(T, k, 'flexion'))) for k in range(NCYC)]
    # baseline vector: e10 states its source; the same insertion log for both folders, so the vector cancels in every difference
    tr, pr = series(ref_dir, 0.0); tt, pt = series(trial_dir, 0.0); dd = np.abs(pt - np.interp(tt, tr, pr))
    seg = lambda a, b: float(dd[(tt > a) & (tt <= b)].max()) if ((tt > a) & (tt <= b)).any() else None
    ser = dict(note='|trial - run A| of the posterior translation at every trial state, run A linearly interpolated to the trial times; reported, not a gate',
               n_states=dict(ref=int(len(tr)), trial=int(len(tt))), max_T1_mm=seg(3.5, 5.5), max_T2_cycle2_mm=seg(5.5, 7.5), max_T2_cycle3_mm=seg(7.5, 9.5),
               first_ten_states_after_handover_mm=[float(x) for x in dd[tt > 5.5][:10]])
    return cyc, ser, dict(ref=R['baseline'], trial=T['baseline'])


def selftest():
    assert verdict(False, [0, 0, 0], False)[0] == '不通過' and verdict(True, [0, 0, 0], False)[0] == '無法判定' and verdict(False, [0, 0, 0])[0] == '不通過' and verdict(True, [0.001, 0.007, 0.002])[0] == '通過'
    assert verdict(True, [0.0035, 0.0071, 0.0])[0] == '不通過' and verdict(True, [0.001, 0.0, 0.02])[0] == '不通過'
    assert verdict(True, [0.0036, 0.0071, 0.0])[0] == '無法判定' and verdict(True, [0.02, 0.001, 0.001])[0] == '無法判定'
    assert verdict(True, [0.001, None, 0.001])[0] == '無法判定' and verdict(True, [0.0071, 0.001, 0.001])[0] == '無法判定'
    td = tempfile.mkdtemp()
    try:
        a = os.path.join(td, 'a.txt'); open(a, 'w').write(''.join('*Step  = %d\n*Time  = %g\n*Data  = x\n1,%d\n' % (i, 3.5 + i, i) for i in range(1, 9)))
        copy_until(a, os.path.join(td, 'b.txt'), 5.5); copy_until(a, os.path.join(td, 'b.txt'), 9.75, 'a')
        b = open(os.path.join(td, 'b.txt')).read(); assert b.count('*Time') == 2 + 6 and '*Time  = 10.5' not in b and b.endswith('1,6\n')
    finally: shutil.rmtree(td)
    print('SELFTEST OK')


def dry(out):
    """code-path check with run B of p094 in the place of the trial (its log cut at t 5.5 into two parts); writes only under <out>. Not a result."""
    b = os.path.join(P, 'human_study/al_v2/pilot_cyc8g56GNdt/p094r1_gpu3/w_flexion'); a = os.path.join(P, SRC, 'w_flexion'); os.makedirs(out)
    for name, t in (('part1', 5.5), ('part2', T_END)):
        os.makedirs(os.path.join(out, name))
        for lg in LOGS: copy_until(os.path.join(b, lg), os.path.join(out, name, lg), t)
    cj = os.path.join(out, 'case.json'); c = json.load(open(os.path.join(a, 'case.json'))); c.setdefault('params', {})['restart_source'] = SRC; json.dump(c, open(cj, 'w'))
    folder(os.path.join(out, 'read_ref'), [a], cj, os.path.join(a, 'physio_schedule.json'))
    folder(os.path.join(out, 'read_trial'), [os.path.join(out, 'part1'), os.path.join(out, 'part2')], cj, os.path.join(a, 'physio_schedule.json'))
    cyc, ser, base = compare(os.path.join(out, 'read_ref'), os.path.join(out, 'read_trial'), out)
    print(json.dumps(dict(baseline=base, d=[c['extension_peak_posterior_mm'] for c in cyc], series=ser), indent=1))


def main():
    read(os.path.join(P, CD), os.path.join(P, SRC), os.path.join(P, 'human_study/al_v2/gap_1208/lane_relayt.log'),
         os.path.join(E, 'results/method/e10/relayt.json'), os.path.join(E, 'results/method/e10/relayt'))


def legok(r): return bool(r and r.get('normal') and r.get('valid') and r.get('archive_unchanged') and r.get('stick_memory_logged') and not r.get('time_cap'))


def leg_gates(res):
    """Mechanism gates read from the leg records. res: {'T1': record or None, 'T2': ..., 'T2b': ...} (resources_<leg>.json plus 'time_cap').
    Returns (gates, name of the second leg or None). The second leg must meet the same conditions as T1, its own checkpoint included
    (added 2026-12-23 08:35, before the start of leg T1; layer-B audit D-20261223-37: the registered gate says so and this line was missing)."""
    L2 = 'T2' if legok(res.get('T2')) else ('T2b' if legok(res.get('T2b')) else None)
    return {'T1: normal end, no dropped stiffness entry, source checkpoint unchanged, stick-memory line': legok(res.get('T1')),
            'T1: checkpoint written at the end of the leg': bool(res.get('T1') and res['T1'].get('dump_ok')),
            'second leg (T2 or T2b): normal end, no dropped stiffness entry, T1 checkpoint unchanged, stick-memory line': L2 is not None,
            'second leg: checkpoint written at the end of the leg': bool(L2 and res[L2].get('dump_ok')),
            'second leg computed to t 9.75': bool(L2 and res[L2].get('t_last') is not None and res[L2]['t_last'] >= T_END - 1e-4)}, L2


def read(cd, src, lane, out, rt):
    """the read-out; main() calls it with the real folders (a check in a scratch folder calls it with stand-in leg records)"""
    sys.path.insert(0, os.path.join(P, 'scripts/5_compute')); import h24_preflight as h24, e04_dislocation as e4, relayt_build as RB
    if os.path.exists(out): sys.exit('results/method/e10/relayt.json exists: the trial is read once')
    if not (os.path.isfile(lane) and 'RELAYT LANE DONE' in open(lane).read()): sys.exit('the lane has not printed RELAYT LANE DONE: not read')
    rec = json.load(open(os.path.join(cd, 'relay_legs.json'))); res = {}
    for l in ('T1', 'T2', 'T2b'):
        f = os.path.join(cd, 'resources_%s.json' % l); res[l] = json.load(open(f)) if os.path.isfile(f) else None
        if res[l] is not None: res[l]['time_cap'] = os.path.exists(os.path.join(cd, 'TIME_CAP_' + l))
    gates, L2 = leg_gates(res)
    gates['stored run A checkpoint unchanged'] = h24.sha(os.path.join(src, 'case.dmp')) == rec['source_checkpoint_sha256']
    la = json.load(open(os.path.join(src, 'launch.json'))); same = lambda l: all((json.load(open(os.path.join(cd, 'launch_%s.json' % l))).get(k) == la.get(k)) for k in ('febio_sha256', 'lib_sha256', 'solver_plugin'))
    relp = lambda p: os.path.relpath(p, P)
    vgates = {'legs ran with the binary, library and solver plug-in of run A': bool(legok(res['T1']) and L2 and same('T1') and same(L2))}
    body = dict(pre_registration='results/method/e10/RELAYT_PREREGISTRATION.md', study='RELAYT', design='p094', reference=relp(src), case=relp(cd), TOL_mm=TOL, REP_mm=REP,
                legs=res, second_leg=L2, plot_note=None)
    d = [None] * NCYC
    if legok(res['T1']) and L2:
        if L2 == 'T2b': body['plot_note'] = 'T2 (small insertion plot file) ended before its first converged step; T2b (plot file of T1) is the second leg: a leg must append to the plot file of the leg before it'
        for n in ('read_ref', 'read_trial'):
            if os.path.exists(os.path.join(cd, n)): shutil.rmtree(os.path.join(cd, n))
        cj = os.path.join(cd, 'w_T1/case.json'); sch = os.path.join(cd, 'w_flexion/physio_schedule.json')
        folder(os.path.join(cd, 'read_ref'), [os.path.join(src, 'w_flexion')], cj, sch)
        folder(os.path.join(cd, 'read_trial'), [os.path.join(cd, 'w_T1'), os.path.join(cd, 'w_' + L2)], cj, sch)
        os.makedirs(rt, exist_ok=True)
        cyc, ser, base = compare(os.path.join(cd, 'read_ref'), os.path.join(cd, 'read_trial'), rt)
        stored = json.load(open(os.path.join(E, 'results/method/e10/cyc8g/p094.json')))['steady_state']['at_extension_peak']['values'][:NCYC]
        refv = [c['extension_peak_posterior_mm']['ref'] for c in cyc]
        vgates['read_ref reproduces the stored CYC8G record of run A (5e-5 mm)'] = all(a is not None and abs(a - b) <= 5e-5 for a, b in zip(refv, stored))
        vgates['both read folders use the insertion log of run A as baseline'] = all(str(v).startswith('insertion log') and relp(src) in str(v) for v in base.values())
        ins = e4.read_log(os.path.join(src, 'C3pot.txt')); k0 = min(ins, key=lambda a: abs(a - 3.5)); neutral = float(list(ins[k0].values())[0][4])
        deck = [p[:2] for p in RB.curve_points(open(os.path.join(cd, 'case.feb')).read())]                       # the curve of the deck (T1 uses it)
        redef = [tuple(float(a) for a in p.split(',')) for p in rec['legs'][L2]['curve_points']]                 # the curve the second leg redefined
        c3 = os.path.join(cd, 'read_trial/C3pot.txt')
        e1, n1 = rot_law(c3, neutral, deck, 3.5, 5.5); e2, n2 = rot_law(c3, neutral, redef, 5.5, 9.5); e3, n3 = rot_law(c3, neutral, redef, 9.5, T_END)
        o3, _ = rot_law(c3, neutral, deck, 9.5, T_END)
        body['rotation'] = dict(neutral_rad=neutral, neutral_state_time=k0, law='rotation = neutral + 0.126 x curve(t)', tolerance_rad=ROT_TOL,
                                T1=dict(max_dev_rad=e1, n_states=n1), second_leg_cycles=dict(max_dev_rad=e2, n_states=n2),
                                hold=dict(max_dev_rad=e3, n_states=n3, max_dev_from_the_ORIGINAL_curve_rad=o3, original_curve_would_add_at_9_75_rad=ROT_ORIG_HOLD))
        gates['neutral rotation read at the end of the insertion (t 3.5)'] = abs(k0 - 3.5) <= 1e-6
        gates['T1: C3 rotation follows the cycle curve at every logged state (1e-6 rad)'] = n1 > 0 and e1 <= ROT_TOL
        gates['second leg: C3 rotation follows the REDEFINED curve at every logged state of cycles 2 and 3 (1e-6 rad)'] = n2 > 0 and e2 <= ROT_TOL
        gates['hold (t 9.5 -> 9.75): at least one logged state, rotation stays at neutral (1e-6 rad), so the redefined curve was in effect'] = n3 > 0 and e3 <= ROT_TOL
        d = [c['extension_peak_posterior_mm']['diff'] for c in cyc]; body.update(cycles=cyc, series=ser, baseline=base, stored_run_A_extension_peaks_mm=stored)
    v, why = verdict(all(gates.values()), d, all(vgates.values()))
    body.update(gates=gates, comparison_gates=vgates, d_mm=d, verdict=v, verdict_reason=why,
                rule='mechanism gate fails -> 不通過; comparison gate fails -> 無法判定; d1, d2, d3 <= TOL -> 通過; d1 <= REP and max(d2, d3) > TOL -> 不通過; otherwise 無法判定')
    json.dump(body, open(out, 'w'), indent=1, ensure_ascii=False)
    for k, g in list(gates.items()) + list(vgates.items()): print('gate %-100s %s' % (k, 'ok' if g else 'FAIL'))
    print('d (mm):', d, '| verdict:', v, '|', why)


if __name__ == '__main__':
    _a = sys.argv[1:]   # 2026-12-24: a bare call is THE one read, so a mistyped argument must not fall through to it
    if _a and not (_a == ['--test'] or (len(_a) == 2 and _a[0] == '--dry')): sys.exit('relayt_read.py: unknown argument(s) %s; a call with no argument is the one read; allowed: --test, --dry <folder>' % _a)
    if '--test' in sys.argv: selftest()
    elif '--dry' in sys.argv: dry(sys.argv[sys.argv.index('--dry') + 1])
    else: main()
