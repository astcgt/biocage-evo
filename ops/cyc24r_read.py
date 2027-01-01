"""CYC24R read-out, start conditions and leg checks (pre-registration results/method/e10/CYC24R_PREREGISTRATION.md; PI pending item 112 A, option 甲).
One second computation of cycles 17 .. 24 of p110 (segment 3, t 35.5 -> 51.5), from the hand-over file of segment 2 of the 24-cycle study CYC24.
Case: platform human_study/al_v2/pilot_cyc24G/p110r (ops/cyc24r_build.py), legs S3, S3b, S3c ... (a further start only after a recorded stop from outside: ops/cyc24_outside.py),
run by ops/cyc24r_lane.sh. The read functions are those of ops/cyc24_read.py, imported and not changed; methods/e10_cycles.py is not changed.

START CONDITIONS 1 to 4 (the others - machine, card memory, disk, hold file - are for the start program and a person):
  1 CYC24 was read (cyc24.json) and its conclusion audit passes `postflight --check`                       no -> "wait" (nothing is written)
  2 the verdict of p110 in cyc24.json is 沒有答案                                                           no -> not computed
  3 segment 1 of p110 reproduced run A there (field reproduction)      no -> not computed, 不重現; field not readable -> not computed, 沒有答案
  4 segments 1 and 2 of p110 have gated ends and were read (32 peaks)                                       no -> not computed, 沒有答案

VERDICT (in this order; "peak" and the numbers as in CYC24: any-direction translation at the logged state nearest a peak time, mm)
  1 the read gate fails (run A read again does not give its stored record)                                  -> 作廢
  2 a counted peak is over 1.05 mm -> 超過位移限值 (the leg here is complete) / 超過位移限值（下界） (it is not). Counted: the 48 of segments 1, 2 and the
    leg here, those of a start here that was stopped from outside, and those of the aborted leg S3 of CYC24 (mechanism checks must hold)
  3 not complete, or a leg that cannot be read                                                              -> 沒有答案 (never a pass)
  4 overlap = cycles 17 and 18, computed by the aborted leg and by the leg here: fewer than 4 common peaks, or the aborted leg does not count
    or cannot be read -> 沒有答案; a difference over U = 0.031 mm (any-direction, or posterior at the extension peak) -> 不重現
  5 every counted peak under 0.95 mm                                                 -> 24 圈內通過（第 17 到 24 圈為第二次計算）
  6 otherwise                                                                                                 -> 未定
Read once: results/method/e10/cyc24r.json refuses a second read; a marker is written first; after the marker an error becomes 沒有答案.
When a start condition says "not computed", the same call writes the record of that (computed: false) and reads no log.
No file of the folder p110 is written: the read folders are made in p110r.

usage: python3 ops/cyc24r_read.py                         THE one read, or the record that nothing was computed -> results/method/e10/cyc24r.json
       python3 ops/cyc24r_read.py --conditions            start conditions 1 to 4; exit 0 = met, 3 = wait, 4 = not to be computed; writes nothing
       python3 ops/cyc24r_read.py --prestart <leg> [root] checks before a leg is started (lane); writes prestart_<leg>.json; exit 0 / 1
       python3 ops/cyc24r_read.py --gate <leg> [root]     mechanism gate of an ended leg (lane): gate_leg of ops/cyc24_read.py; exit 0 / 1
       python3 ops/cyc24r_read.py --dry <folder>          the read path on stand-ins made from the stored run A of p110 (thinned logs); NOT a result (--dry-cut: the leg here is cut)
[root] = another tree that holds human_study/al_v2/... (walk on stand-ins)."""
import os, re, sys, json, time, shutil, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cyc24_read as C
E, P = C.E, C.P; BASE = 'p110'; CASE = 'p110r'; LEGS = C.OUT.names(3); BUILT = ('S3', 'S3b'); ABORTED = 'S3'; K = 3
HANDOVER_SHA = '70bb5b4fa1b04861e0112e4320533a008bd210165aef0a2769b74ddaebb435ed'; HANDOVER_BYTES = 308624159
PASS_R = '24 圈內通過（第 17 到 24 圈為第二次計算）'; OVERLAP = tuple((c, w) for c in (17, 18) for w in ('flexion', 'extension'))
WINDOWS = ('flexion', 'extension'); FULL = {(c, w) for c in range(1, C.N + 1) for w in WINDOWS}
C.DESIGNS[CASE] = dict(C.DESIGNS[BASE])         # in this process only: the folder p110r has the run A of p110 (paths, gate_leg and leg_mechanism look it up here); CYC24's own one read is never called from here
RES = os.path.join(E, 'results/method/e10'); J24 = os.path.join(RES, 'cyc24.json'); AUDIT24 = os.path.join(RES, 'CYC24_CONCLUSION_AUDIT.md'); OUT = os.path.join(RES, 'cyc24r.json')
NOTE = ('no class change by this program. Registered proposal (for sign-off; applied only with the read, under audit): the CYC24 verdict of p110 stays in its own field; this result is a second, dated field; '
        '超過位移限值 / （下界） takes p110 off the pass list; 不重現 -> [數值]/pass-not-reproduced; the others change no class')


def audit_passes(f=AUDIT24):
    if not os.path.isfile(f): return False
    return subprocess.run(['postflight', '--check', f], capture_output=True, text=True).returncode == 0


def conditions(d24, audit_ok):
    """start conditions 1 to 4. d24 = the content of cyc24.json or None. Returns dict(go, state, verdict, why): state 'met' | 'wait' | 'not computed';
    verdict = what this study records when nothing is computed (None: the question has its answer in CYC24, or the same read method is void there)."""
    out = lambda state, why, verdict=None: dict(go=state == 'met', state=state, verdict=verdict, why=why)
    if d24 is None: return out('wait', 'condition 1: CYC24 was not read (no cyc24.json)')
    if not audit_ok: return out('wait', 'condition 1: the conclusion audit of CYC24 is absent or does not pass postflight --check')
    d = (d24.get('designs') or {}).get(BASE) or {}; v = d.get('verdict')
    if v != C.NOANS: return out('not computed', 'condition 2: the verdict of p110 in CYC24 is %s, not %s' % (v, C.NOANS))
    rep = (d.get('reproduction') or {}).get('reproduced') if isinstance(d.get('reproduction'), dict) else None
    if rep is False and (d.get('reproduction') or {}).get('against_run_A') is not None: return out('not computed', 'condition 3: segment 1 did not reproduce run A in CYC24', C.NOREP)
    if rep is not True: return out('not computed', 'condition 3: the reproduction of segment 1 cannot be read from cyc24.json', C.NOANS)
    got = {(q.get('cycle'), w) for q in d.get('cycles') or [] for w in WINDOWS if q.get(w + '_peak_mm') is not None}; used = d.get('used_legs') or {}
    if not {1, 2} <= set(d.get('segments_with_gated_end') or []) or d.get('gated_segments_read_error') or not {q for q in FULL if q[0] <= 16} <= got or not (used.get('1') and used.get('2')):
        return out('not computed', 'condition 4: segments 1 and 2 of p110 are not both gated and read in CYC24', C.NOANS)
    return out('met', 'conditions 1 to 4 are met')


def case_dir(p, root=None): return C.paths(p, root)[0]


def prestart(leg, root=None, cond=None):
    """before a leg of p110r is started"""
    cd = case_dir(CASE, root); base = case_dir(BASE, root); src = C.paths(CASE, root)[1]; rec = C.jload(os.path.join(cd, 'relay_legs.json')) or {}; L = (rec.get('legs') or {}).get(leg) or {}; c = {}
    want = rec.get('handover_sha256') if root else HANDOVER_SHA          # a stand-in tree has its own start file
    if cond is None and not root: cond = conditions(C.jload(J24), audit_passes())
    c['start conditions 1 to 4 are met'] = bool(cond and cond['go']) if not root else (cond is None or cond['go'])
    c['not read yet'] = bool(root) or not os.path.exists(OUT)
    c['build gates all hold'] = rec.get('study') == 'CYC24R' and bool(rec.get('gates')) and all(rec['gates'].values())
    f = os.path.join(cd, 'w_' + leg, 'restart.feb'); b = os.path.join(base, 'w_S3', 'restart.feb')
    c['leg input is the one the build recorded and the one of CYC24 segment 3'] = os.path.isfile(f) and os.path.isfile(b) and C.sha(f) == L.get('restart_sha256') == C.sha(b)
    c['leg not started before'] = not os.path.exists(os.path.join(cd, 'started_at_' + leg))
    if leg != 'S3': c['further start only after every earlier start has a valid record of a stop from outside (amendment 1)'] = all(C.OUT.valid(cd, l)[0] for l in LEGS[:LEGS.index(leg)])
    h = os.path.join(cd, 'handover_S2.dmp')
    c['start file is the registered hand-over file of segment 2 (a copy, not a link)'] = os.path.isfile(h) and not os.path.islink(h) and os.stat(h).st_nlink == 1 and bool(want) and C.sha(h) == want
    try:
        sys.path.insert(0, os.path.join(P, 'scripts/5_compute')); import h24_preflight as h24, h47_restart_pilot as h47
        now = dict(febio_sha256=h24.sha(h47.FEBIO_FRIC), lib_sha256=h24.sha(os.path.join(P, 'third_party/FEBio/cbuild_fric/lib/libfebiomech.so')), solver_plugin=h24.solver_plugin(h47.CNF))
    except Exception as ex: now = None; c['binary record readable (%s)' % type(ex).__name__] = False
    c['binary, library and solver plug-in on disk are those of run A'] = C.same_binary(C.jload(os.path.join(src, 'launch.json')), now)
    res = dict(leg=leg, ok=all(c.values()), checks=c); json.dump(res, open(os.path.join(cd, 'prestart_%s.json' % leg), 'w'), indent=1, ensure_ascii=False)
    return res


def overlap(new, old, new_post, old_post):
    """the 4 peaks of cycles 17 and 18, second computation minus aborted leg. new / old: {(cycle, window): mm}; *_post: posterior at the extension
    peak by cycle. Returns (state, rows): 'reproduced' | 'not reproduced' | 'not readable'. Differences are compared after rounding to 1e-6 mm (the
    stored values have 4 decimals: 0.631 - 0.600 must not count as over 0.031)."""
    rows = []; ok = True; over = False
    for c, w in OVERLAP:
        a, b = new.get((c, w)), old.get((c, w)); r = dict(cycle=c, window=w, second_mm=a, aborted_mm=b, diff_mm=None if a is None or b is None else round(a - b, 6))
        if w == 'extension':
            x, y = new_post.get(c), old_post.get(c); r.update(second_posterior_mm=x, aborted_posterior_mm=y, diff_posterior_mm=None if x is None or y is None else round(x - y, 6))
            ok &= r['diff_posterior_mm'] is not None; over |= abs(r['diff_posterior_mm'] or 0) > C.U
        ok &= r['diff_mm'] is not None; over |= abs(r['diff_mm'] or 0) > C.U; rows.append(r)
    return ('not readable' if not ok else 'not reproduced' if over else 'reproduced'), rows


def verdict_r(pk, extra, complete, lap, read_gate=True, unread=0):
    """pk: {(cycle, window): mm} of segments 1, 2 and the leg here; extra: counted peaks of the other starts (aborted leg of CYC24, start here stopped
    from outside or cut); complete: gated end here and segments 1, 2 gated; lap: state of overlap(); unread: legs that could not be read"""
    if not read_gate: return C.VOID, 'the read gate failed: no verdict'
    allv = list(pk.values()) + list(extra); full = bool(complete) and set(pk) == FULL
    if any(v > C.HI for v in allv): return (C.FAIL if full else C.FAIL_LB), 'a computed peak is over %.2f mm (largest %.4f)' % (C.HI, max(allv))
    if unread: return C.NOANS, '%d leg(s) could not be read' % unread
    if not full: return C.NOANS, 'the second computation is not complete (%d of %d peak read-outs)' % (len(pk), 2 * C.N)
    if lap == 'not readable': return C.NOANS, 'the peaks of cycles 17 and 18 cannot be compared with the aborted leg'
    if lap != 'reproduced': return C.NOREP, 'a peak of cycles 17 and 18 differs from the aborted leg by more than %.3f mm' % C.U
    if max(allv) < C.LO: return PASS_R, 'largest peak %.4f mm is under %.2f mm through cycle %d' % (max(allv), C.LO, C.N)
    return C.OPEN, 'largest computed peak %.4f mm lies in the band %.2f .. %.2f mm' % (max(allv), C.LO, C.HI)


def leg_files(cd, leg):
    """what a started leg without a gated end must have left (the rule of pending item 109 for CYC24, applied here from the start)"""
    L = ((C.jload(os.path.join(cd, 'relay_legs.json')) or {}).get('legs') or {}).get(leg) or {}; wd = os.path.join(cd, 'w_' + leg)
    return [os.path.join(cd, 'launch_%s.json' % leg), os.path.join(cd, 'stderr_%s.log' % leg), os.path.join(wd, 'case.log'),
            os.path.normpath(os.path.join(wd, L.get('archive') or 'no archive recorded'))] + [os.path.join(wd, g) for g in C.LOGS]


def read_gate(src_a, stored_a, rt):
    """as in read_design of ops/cyc24_read.py: run A read again must give its stored CYC8G record"""
    import e10_cycles as e10
    a = C.series(e10.main(os.path.join(src_a, 'w_flexion'), os.path.join(rt, 'runA_reread.json')), C.NCYC); s = C.series(json.load(open(stored_a)), C.NCYC)
    dv = [abs(x - y) for x, y in zip(a['post'], s['post'])]; r = dict(posterior_dev_mm=max(dv) if dv else None, max_inplane_dev_mm=abs((a['max_inplane'] or 0) - (s['max_inplane'] or 0)))
    return bool(len(a['post']) == len(s['post']) == C.NCYC and dv and r['posterior_dev_mm'] <= 5e-5 and r['max_inplane_dev_mm'] <= 1e-6 and a['state'] == s['state']), r


def partial(p, leg, parts, cj, sch, rt, dst, root=None):
    """a started leg without a gated end: its mechanism checks and the peaks it computed, read as CYC24 reads such a leg (the last state is
    left out unless it ended normally). Raises when it cannot be read."""
    import e10_cycles as e10
    cd = case_dir(p, root); wd = os.path.join(cd, 'w_' + leg); o = dict(case=p, leg=leg, counted=False, peaks_mm=[]); gone = [os.path.relpath(f, cd) for f in leg_files(cd, leg) if not os.path.isfile(f)]
    if gone: raise IOError('files of a started leg are absent: %s' % ', '.join(gone))
    m = C.leg_mechanism(p, leg, root); o.update(mechanism_ok=m['ok'], mechanism_checks=m['checks'], rotation=m['rotation'], counted=bool(m['ok']))
    have = [g for g in C.LOGS if os.path.getsize(os.path.join(wd, g)) > 0]
    if not have: o['note'] = 'the leg left no logged state: it computed nothing'; return o, {}, {}
    if len(have) < len(C.LOGS): raise IOError('the leg left %d of its %d logs' % (len(have), len(C.LOGS)))
    r = C.jload(os.path.join(cd, 'resources_%s.json' % leg)) or {}; C.folder(dst, parts + [wd], cj, sch, C.N, C.seg_limits(K)[1], drop_last=() if r.get('normal') else (wd,))
    s = C.series(e10.main(dst, os.path.join(rt, os.path.basename(dst) + '.json')), C.N); pk = {q: v for q, v in s['pk'].items() if q[0] > 16}
    o['peaks_mm'] = [dict(cycle=c, window=w, mm=v) for (c, w), v in sorted(pk.items())]
    return o, pk, {c: v for c, v in enumerate(s['post'], 1) if c > 16}


def read_case(d110, stored_a, rt, root=None):
    """the read of the computed study. d110 = the record of p110 in cyc24.json"""
    import e10_cycles as e10
    os.makedirs(rt, exist_ok=True); cd = case_dir(CASE, root); base = case_dir(BASE, root); src = C.paths(CASE, root)[1]; errors = []; body = {}; say = lambda what, e: errors.append('%s: %s: %s' % (what, type(e).__name__, str(e)[:300]))
    try: gate, body['read_gate'] = read_gate(src, stored_a, rt)
    except Exception as e: gate = False; body['read_gate'] = {}; say('read gate', e)
    body['read_gate']['ok'] = gate; used = [d110['used_legs'][k] for k in ('1', '2')]; gates = {}; ok = {}
    here = C.used_leg(cd, K)
    for l in LEGS:
        if os.path.exists(os.path.join(cd, 'OUTSIDE_%s.json' % l)) and not C.OUT.valid(cd, l)[0]: errors.append('%s: the record of the stop from outside does not hold: %s' % (l, C.OUT.valid(cd, l)[1]))
    for name, p, l in (('segment 1', BASE, used[0]), ('segment 2', BASE, used[1]), ('segment 3, second computation', CASE, here)):
        try: gates[name] = C.gate_leg(p, l, root, write=False) if l else None
        except Exception as e: gates[name] = dict(leg=l, ok=False, error=str(e)[:300])
        ok[name] = bool(gates[name] and gates[name]['ok'])
    complete = all(ok.values()); parts = [os.path.join(base, 'w_' + l) for l in used]; cj = os.path.join(parts[0], 'case.json'); sch = os.path.join(base, 'w_flexion/physio_schedule.json')
    pk = {}; post = []; first = {(q['cycle'], w): q[w + '_peak_mm'] for q in d110['cycles'] for w in WINDOWS if q['cycle'] <= 16}
    try:
        C.folder(os.path.join(cd, 'read_24r'), parts + ([os.path.join(cd, 'w_' + here)] if complete else []), cj, sch, C.N, C.seg_limits(K)[1])
        s = C.series(e10.main(os.path.join(cd, 'read_24r'), os.path.join(rt, 'read_24r.json')), C.N); pk, post = dict(s['pk']), list(s['post']); body.update(state_e10_24_cycles=s['state'], t_end=s['t_end'])
        if {q: v for q, v in pk.items() if q[0] <= 16} != first: raise ValueError('the 32 peaks of cycles 1 to 16 are not those of cyc24.json')
    except Exception as e: say('segments 1, 2 and the second computation', e)
    others = {}; extra = []; old = {}; old_post = {}; lap_ok = False
    todo = [(BASE, ABORTED, 'aborted leg of CYC24')] + [(CASE, l, 'start here without a gated end') for l in LEGS if os.path.exists(os.path.join(cd, 'started_at_' + l)) and not (l == here and ok['segment 3, second computation'])]
    for p, l, what in todo:
        try:
            o, q, t = partial(p, l, parts, cj, sch, rt, os.path.join(cd, 'read_partial_%s_%s' % (p, l)), root); others['%s/%s' % (p, l)] = dict(o, what=what)
            if o['counted']: extra += list(q.values())
            if p == BASE: old, old_post, lap_ok = q, t, o['counted']
        except Exception as e: others['%s/%s' % (p, l)] = dict(what=what, counted=False, read_error=str(e)[:300]); say('%s/%s' % (p, l), e)
    lap, rows = overlap(pk, old, dict(enumerate(post, 1)), old_post)
    if not lap_ok: lap = 'not readable'           # a leg whose mechanism check fails does not count: nothing to compare with
    v, why = verdict_r(pk, extra, complete, lap, gate, unread=len(errors))
    body.update(computed=True, verdict=v, verdict_reason=why, complete=complete, used_leg_here=here, used_legs_of_cyc24=used, gates=gates, overlap=dict(state=lap, rows=rows), other_started_legs=others, read_errors=errors,
                peak_read_outs=len(pk), max_peak_mm=max(pk.values()) if pk else None, counted_peaks_of_other_starts_mm=extra, segment_drift=C.moving(post),
                cycles=[dict(cycle=c, flexion_peak_mm=pk.get((c, 'flexion')), extension_peak_mm=pk.get((c, 'extension')), extension_peak_posterior_mm=post[c - 1] if c <= len(post) else None) for c in range(1, C.N + 1)],
                hand_over_steps_mm=[round(post[8 * k] - post[8 * k - 1], 4) if len(post) > 8 * k else None for k in (1, 2)])
    return body


def read_one(d110, stored_a, rt, root=None):
    """read_case that never raises: after the marker an error is 沒有答案, and the result file is written"""
    try: return read_case(d110, stored_a, rt, root)
    except Exception as e:
        import traceback
        return dict(computed=True, verdict=C.NOANS, verdict_reason='the read stopped on an error (%s: %s): no answer' % (type(e).__name__, str(e)[:300]), read_errors=[str(e)[:300]], traceback=traceback.format_exc()[-2000:])


def main():
    rt = os.path.join(RES, 'cyc24r'); mark = os.path.join(rt, 'read_started')
    if os.path.exists(OUT): sys.exit('results/method/e10/cyc24r.json exists: the study is read once')
    d24 = C.jload(J24); cond = conditions(d24, audit_passes())
    if cond['state'] == 'wait': sys.exit('not read: ' + cond['why'])
    cd = case_dir(CASE)
    if cond['go']:
        lane = os.path.join(P, C.A, 'gap_1208/lane_cyc24r_p110.log')
        if not (os.path.isfile(lane) and 'CYC24R LANE DONE' in open(lane, errors='ignore').read()): sys.exit('the lane has not printed CYC24R LANE DONE: not read')
        src = C.paths(CASE)[1]; need = [os.path.join(cd, 'relay_legs.json'), C.stored_records(BASE)[0]] + [os.path.join(src, 'w_flexion', g) for g in C.LOGS]
        miss = [f for f in need if not os.path.exists(f)]
        if miss: sys.exit('an input is absent (%s): not read, the marker is not written' % ', '.join(miss))
    elif any(os.path.exists(os.path.join(cd, 'started_at_' + l)) for l in LEGS): sys.exit('a leg of p110r has started, but the start conditions do not hold (%s): a person is needed; nothing written' % cond['why'])
    os.makedirs(rt, exist_ok=True)
    try: fd = os.open(mark, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError: sys.exit('a read was started before and left no result: not read again without a registered decision')
    os.write(fd, time.strftime('%Y-%m-%d %H:%M:%S\n').encode()); os.close(fd)
    r = read_one(d24['designs'][BASE], C.stored_records(BASE)[0], rt) if cond['go'] else dict(computed=False, verdict=cond['verdict'], verdict_reason='照規則沒有補算: ' + cond['why'])
    res = dict(pre_registration='results/method/e10/CYC24R_PREREGISTRATION.md', study='CYC24R', design=BASE, start_conditions=cond, cyc24_verdict_of_p110=d24['designs'][BASE]['verdict'], U_mm=C.U, fail_over_mm=C.HI, pass_under_mm=C.LO, class_table=NOTE, **r)
    json.dump(res, open(OUT + '.tmp', 'w'), indent=1, ensure_ascii=False, default=str); os.replace(OUT + '.tmp', OUT)
    print(json.dumps(dict(computed=res['computed'], verdict=res['verdict'], reason=res['verdict_reason'], read_errors=res.get('read_errors')), ensure_ascii=False))


def dry(out, cut_here=False):
    """the real read path on stand-ins (NOT a result): segments 1, 2, the aborted leg and the leg here are thinned copies of the stored logs of run A of
    p110, moved in time. The aborted leg is cut in the middle of a state after t 39.8. The verdict of the plain case must be the pass wording with an overlap
    difference of 0. Nothing of pilot_cyc24G is opened. Writes only under <out>."""
    import relayt_build as RB
    root = os.path.abspath(out); a = C.paths(BASE)[1]; sa = C.paths(BASE, root)[1]; b = case_dir(BASE, root); r = case_dir(CASE, root); os.makedirs(os.path.join(sa, 'w_flexion')); os.makedirs(os.path.join(b, 'w_flexion')); os.makedirs(r)
    for f in ('launch.json',) + C.LOGS: shutil.copy(os.path.join(a, f), sa)
    for g in C.LOGS: C.copy_states(os.path.join(a, 'w_flexion', g), os.path.join(sa, 'w_flexion', g), every=20)
    for f in ('physio_schedule.json', 'case.json'): shutil.copy(os.path.join(a, 'w_flexion', f), os.path.join(sa, 'w_flexion'))
    shutil.copy(os.path.join(a, 'w_flexion/physio_schedule.json'), os.path.join(b, 'w_flexion')); pts = RB.curve_points(open(os.path.join(a, 'case.feb')).read())
    for cd in (b, r): open(os.path.join(cd, 'handover_S2.dmp'), 'w').write('stand-in')
    def leg(cd, l, k, upto=None):
        wd = os.path.join(cd, 'w_' + l); os.makedirs(wd); sh = 16.0 * (k - 1); t0, t1 = C.seg_limits(k)
        for g in C.LOGS:
            f = os.path.join(wd, g); C.copy_states(os.path.join(a, 'w_flexion', g), f, shift=sh, every=20)
            if upto:
                t = open(f).read(); i = next(m.start() for m in re.finditer(r'^\*Time\s*=\s*(\S+)', t, flags=re.M) if float(m.group(1)) > upto); open(f, 'w').write(t[:t.index('\n', t.index('*Data', i)) + 6])
        c = json.load(open(os.path.join(a, 'w_flexion/case.json'))); c.setdefault('params', {})['restart_source'] = os.path.join(C.A, C.SRC_CLS, C.DESIGNS[BASE]['A']); json.dump(c, open(os.path.join(wd, 'case.json'), 'w'))
        json.dump(dict(json.load(open(os.path.join(a, 'launch.json'))), archive_sha256=C.sha(os.path.join(cd, 'handover_S2.dmp'))), open(os.path.join(cd, 'launch_%s.json' % l), 'w')); open(os.path.join(cd, 'started_at_' + l), 'w').write('0')
        open(os.path.join(cd, 'stderr_%s.log' % l), 'w').close(); open(os.path.join(wd, 'case.log'), 'w').write(' BIOCAGE patch 7: stick_memory = 1 (stand-in line)\n'); n = not upto
        if n: open(os.path.join(wd, 'leg_end.dmp'), 'w').write(l)
        json.dump(dict(exit=0 if n else 1, normal=n, valid=True, dump_ok=n, archive_unchanged=True, stick_memory_logged=True, t_last=t1 if n else upto), open(os.path.join(cd, 'resources_%s.json' % l), 'w'))
        return dict(segment=k, t0=t0, t1=t1, archive='../handover_S2.dmp', curve_points=['%r,%s' % (q[0] + sh, q[2].split(',')[1]) for q in pts])
    json.dump(dict(gates={'stand-in': True}, legs={'S1': leg(b, 'S1', 1), 'S2': leg(b, 'S2', 2), 'S3': leg(b, 'S3', 3, upto=39.8)}), open(os.path.join(b, 'relay_legs.json'), 'w'))
    json.dump(dict(study='CYC24R', gates={'stand-in': True}, legs={'S3': leg(r, 'S3', 3, upto=45.0 if cut_here else None)}), open(os.path.join(r, 'relay_legs.json'), 'w'))
    rt = os.path.join(root, 'rt'); os.makedirs(rt); import e10_cycles as e10
    st = os.path.join(rt, 'stored_A.json'); json.dump(e10.main(os.path.join(sa, 'w_flexion'), os.path.join(rt, 'thin_A.json')), open(st, 'w'))
    d = C.read_one(BASE, b, sa, st, C.stored_records(BASE)[1], rt, root); d24 = json.loads(json.dumps(dict(designs={BASE: d}), default=str)); cond = conditions(d24, True)       # what CYC24's own read gives on the same stand-ins
    res = read_one(d24['designs'][BASE], st, rt, root); json.dump(res, open(os.path.join(root, 'dry_result.json'), 'w'), indent=1, ensure_ascii=False, default=str)
    print(json.dumps(dict(NOT_A_RESULT=True, cyc24_on_stand_ins=d['verdict'], conditions=cond, verdict=res['verdict'], reason=res['verdict_reason'], read_errors=res.get('read_errors'), overlap=res.get('overlap'), gates={k: (g or {}).get('ok') for k, g in (res.get('gates') or {}).items()},
                          others={k: dict(counted=o['counted'], peaks=len(o.get('peaks_mm', []))) for k, o in (res.get('other_started_legs') or {}).items()}), ensure_ascii=False, indent=1))
    return res, cond


if __name__ == '__main__':
    a = sys.argv[1:]        # a bare call is THE one read: a mistyped argument must not fall through to it
    if not a: main()
    elif a == ['--conditions']:
        c = conditions(C.jload(J24), audit_passes()); print('%s: %s%s' % (c['state'], c['why'], '; recorded verdict: %s' % c['verdict'] if c['verdict'] else '')); sys.exit({'met': 0, 'wait': 3, 'not computed': 4}[c['state']])
    elif len(a) == 2 and a[0] in ('--dry', '--dry-cut'): dry(a[1], cut_here=a[0] == '--dry-cut')
    elif len(a) in (2, 3) and a[0] in ('--gate', '--prestart') and a[1] in LEGS:
        root = os.path.abspath(a[2]) if len(a) == 3 else None
        if root and os.path.realpath(root) == os.path.realpath(P): root = None
        r = C.gate_leg(CASE, a[1], root) if a[0] == '--gate' else prestart(a[1], root)
        for k, v in r['checks'].items(): print('%s %-4s %-84s %s' % (a[0][2:], a[1], k, 'ok' if v else 'FAIL'))
        sys.exit(0 if r['ok'] else 1)
    else: sys.exit('cyc24r_read.py: unknown argument(s) %s; a call with no argument is the one read' % a)
