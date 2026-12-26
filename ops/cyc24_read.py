"""CYC24 read-out and segment checks (pre-registration results/method/e10/CYC24_PREREGISTRATION.md; PI pending item 82, option 甲二).
24 cycles for p094 and p110 in three relay segments of 8 cycles (class pilot_cyc24G; built by ops/cyc24_build.py, run by ops/cyc24_lane.sh).
Segment k = cycles 8k-7 .. 8k, t 3.5 + 16 (k - 1) -> 3.5 + 16 k. Legs: S1, S2, S3; S1b, S2b, S3b = the one further start of a segment whose
first start was stopped from outside (same input, own folder). The used leg of a segment = the first of (Sk, Skb) that has an end record.

The verdict of THIS study (per design; values as the read-out stores them, rounded to 0.0001 mm; "peak" = any-direction translation of the cage
at the logged state nearest a flexion / extension peak time, within 0.05 of it, as in ops/cyc8g_read.py):
  1 read gate fails (methods/e10_cycles.py does not reproduce the stored CYC8G record of run A)        -> 作廢
  2 any computed peak of any leg, the stopped ones included, over 1.05 mm                               -> 超過位移限值 (24 cycles complete)
                                                                                                           超過位移限值（下界） (not complete)
  3 not complete (a segment not started, not ended, cut, or without a gated end; fewer than 48 peaks)   -> 沒有答案 (never a pass)
  4 segment 1 does not reproduce the stored run A (rule of ops/cyc8g_read.py for run B, U = 0.031 mm)   -> 不重現
  5 largest peak of cycles 1 .. 24 under 0.95 mm                                                        -> 24 圈內通過 (no word on cycle 25)
  6 otherwise (largest peak from 0.95 to 1.05 mm)                                                       -> 未定
The 8-cycle rule of the class table (ops/cyc8g_read.py: a computed peak strictly over 1.0 mm fails, no margin) is not changed by this study
and stays the rule for every other design and for the stored 8-cycle records. This program changes no class, list or label.
Reported, never a verdict: the net change of the extension-peak posterior translation inside each segment (flag "still moving" when it is
over U; a single cycle-to-cycle change under U carries no conclusion), the steps across the two hand-overs, the e10 state words.

usage: python3 ops/cyc24_read.py                         THE one read (after both lanes printed CYC24 LANE DONE) -> results/method/e10/cyc24.json
       python3 ops/cyc24_read.py --prestart <p> <leg> [root]   checks before a leg is started (lane); writes <case>/prestart_<leg>.json; exit 0 / 1
       python3 ops/cyc24_read.py --gate <p> <leg> [root]       mechanism gate of an ended leg (lane); reads the leg records and the C3 rotation
                                                               log only, never the cage translation; writes <case>/gate_<leg>.json; exit 0 / 1
       python3 ops/cyc24_read.py --test                        self-test of the rule functions (writes nothing in the repositories)
       python3 ops/cyc24_read.py --dry <folder>                the read path on stand-ins made from the stored runs of p094 (thinned logs); writes
                                                               only under <folder>; NOT a result
[root] = another tree that holds human_study/al_v2/... (walk of the lane on stand-ins); the one read always uses the platform repository."""
import os, sys, json, shutil, hashlib
E = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); P = os.path.join(os.path.dirname(E), 'biocage_simulation_test_oct2026')
sys.path.insert(0, os.path.join(E, 'methods')); sys.path.insert(0, os.path.join(E, 'ops'))
A = 'human_study/al_v2'; CLS = 'pilot_cyc24G'; SRC_CLS = 'pilot_cyc8g56GNdt'
DESIGNS = {'p094': dict(A='p094_gpu3', B='p094r1_gpu3', tagA='p094', tagB='p094r1'), 'p110': dict(A='p110_gpu5', B='p110r1_gpu5', tagA='p110', tagB='p110r1')}
U = 0.031; LIMIT = 1.0; BAND = 0.05; HI = 1.05; LO = 0.95; NSEG = 3; NCYC = 8; N = NSEG * NCYC; T0 = 3.5; SEG_T = 16.0; TOL_T = 0.05
ROT = 0.126; ROT_TOL = 1e-6; LOGS = ('cage_nodes.txt', 'C4_endplate_nodes.txt', 'C3pot.txt'); LEGS = ('S1', 'S1b', 'S2', 'S2b', 'S3', 'S3b')
PASS = '24 圈內通過'; OPEN = '未定'; NOANS = '沒有答案'; NOREP = '不重現'; FAIL = '超過位移限值'; FAIL_LB = '超過位移限值（下界）'; VOID = '作廢'
RULE = ('read gate fails -> 作廢; any computed peak over 1.05 mm -> 超過位移限值 (24 cycles complete) / 超過位移限值（下界） (not complete); not complete -> 沒有答案; '
        'segment 1 does not reproduce run A (U 0.031 mm) -> 不重現; largest peak under 0.95 mm -> 24 圈內通過; otherwise -> 未定')
CLASS_NOTE = ('no class change by this program. Registered proposal (授權自行決定, for sign-off; applied only with the read, under audit): the pass list stays defined by '
              '8 cycles; 超過位移限值 / 超過位移限值（下界） takes the design off it (DESIGN/cyclic-displacement-limit, -lowerbound); 不重現 -> [數值]/pass-not-reproduced '
              '(the existing class of that finding); 24 圈內通過, 未定 and 沒有答案 become a dated field and a note on the design, not a class change')


def seg_limits(k): return T0 + SEG_T * (k - 1), T0 + SEG_T * k
def seg_of(leg): return int(leg[1])
def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''): h.update(b)
    return h.hexdigest()


def verdict24(pk, extra, complete, reproduced, read_gate=True):
    """pk: {(cycle, window): mm} of the used legs; extra: peaks (mm) computed by a leg that was stopped from outside; complete: three gated
    segments and all 48 peak read-outs; reproduced: segment 1 against run A (True / False). Returns (verdict, reason)."""
    if not read_gate: return VOID, 'the read gate failed: no verdict'
    allv = list(pk.values()) + list(extra); full = bool(complete) and set(pk) == {(c, w) for c in range(1, N + 1) for w in ('flexion', 'extension')}
    if any(v > HI for v in allv): return (FAIL if full else FAIL_LB), 'a computed peak is over %.2f mm (largest %.4f)' % (HI, max(allv))
    if not full: return NOANS, 'the 24 cycles are not complete with gated segment ends (%d of %d peak read-outs)' % (len(pk), 2 * N)
    if not reproduced: return NOREP, 'segment 1 does not reproduce the stored run A within U'
    if max(pk.values()) < LO: return PASS, 'largest peak %.4f mm is under %.2f mm through cycle %d' % (max(pk.values()), LO, N)
    return OPEN, 'largest peak %.4f mm lies in the band %.2f .. %.2f mm' % (max(pk.values()), LO, HI)


def reproduction(sa, sc, n=NCYC):
    """the 'reproduced' rule of ops/cyc8g_read.py (written there for run B), applied to segment 1 against run A: complete, same state word,
    every common extension-peak posterior and every common peak any-direction difference <= U, the same 2n peak read-outs."""
    if sc is None or not sc.get('complete'): return False, ['segment 1 is not complete'], {}
    why = []; dp = [abs(x - y) for x, y in zip(sa['post'], sc['post'])]; ck = sorted(set(sa['pk']) & set(sc['pk'])); di = [abs(sa['pk'][q] - sc['pk'][q]) for q in ck]
    cmp = dict(common_posterior_peaks=len(dp), max_abs_diff_posterior_mm=round(max(dp), 4) if dp else None, common_inplane_peaks=len(ck), max_abs_diff_inplane_mm=round(max(di), 4) if di else None,
               state=dict(ref=sa['state'], segment_1=sc['state']))
    if sa['state'] != sc['state']: why.append('state %s (stored run) vs %s (segment 1)' % (sa['state'], sc['state']))
    if dp and max(dp) > U: why.append('extension-peak posterior difference %.4f mm > U' % max(dp))
    if di and max(di) > U: why.append('peak any-direction difference %.4f mm > U' % max(di))
    if set(sa['pk']) != set(sc['pk']) or len(ck) != 2 * n: why.append('peak read-outs: stored run %d, segment 1 %d, common %d of %d' % (len(sa['pk']), len(sc['pk']), len(ck), 2 * n))
    return not why, why, cmp


def moving(post):
    """descriptive only: net change of the extension-peak posterior translation inside each complete segment (last cycle minus first cycle of
    the segment, one run, no hand-over inside). Over U -> 'still moving'; under -U -> 'moving back'; else 'no conclusion'."""
    out = []
    for k in range(1, NSEG + 1):
        s = post[NCYC * (k - 1):NCYC * k]
        if len(s) < NCYC: continue
        net = s[-1] - s[0]
        out.append(dict(segment=k, cycles='%d..%d' % (NCYC * (k - 1) + 1, NCYC * k), net_change_mm=round(net, 4), flag='still moving' if net > U else ('moving back' if net < -U else 'no conclusion'),
                        per_cycle_change_mm=[round(b - a, 4) for a, b in zip(s[:-1], s[1:])]))
    return out


def first_over(pk, level):
    c = sorted(c for (c, w), v in pk.items() if v > level)
    return c[0] if c else None


def series(d, n):
    """as series() of ops/cyc8g_read.py, for n cycles"""
    from cyc8m03_summary import peaks_inplane
    ss = d.get('steady_state') or {}; x = ss.get('at_extension_peak') or {}; nn = (ss.get('at_neutral') or {}).get('values', [])
    pk = {(q['cycle'], q['window']): q['inplane_mm'] for q in peaks_inplane(d) if abs(q['t_state'] - q['t_nominal']) <= TOL_T}
    return dict(post=x.get('values', []), state=x.get('state'), complete=len(x.get('values', [])) == n and len(nn) == n, pk=pk, max_inplane=d.get('max_inplane_mm'), t_end=d.get('t_end'))


def copy_states(src, dst, mode='w', shift=0.0, every=1, drop_last=False):
    """copy the states of a FEBio log (a state = the lines from one *Step line to the next). shift: added to *Time (stand-ins only);
    every: keep one state in <every> (stand-ins only); drop_last: leave out the last state (a leg stopped from outside may have cut it)."""
    buf = []; i = 0
    def put(g, b, i, last=False):
        if b and (i % every == 0 or last):
            g.writelines(l if not (shift and l.startswith('*Time')) else '*Time  = %.9g\n' % (float(l.split('=')[1]) + shift) for l in b)
    with open(src) as f, open(dst, mode) as g:
        for line in f:
            if line.startswith('*Step'):
                put(g, buf, i); i += bool(buf); buf = [line]
            else: buf.append(line)
        if not drop_last: put(g, buf, i, last=True)       # the last state is always kept (a thinned stand-in must still reach the end time)


def folder(dst, parts, case_json, schedule, ncyc, t_end, drop_last=()):
    """a read folder: the logs of the parts one after the other, case.json (baseline source), a schedule with cycles = ncyc"""
    if os.path.exists(dst): shutil.rmtree(dst)
    os.makedirs(dst)
    for lg in LOGS:
        for i, p in enumerate(parts): copy_states(os.path.join(p, lg), os.path.join(dst, lg), 'w' if i == 0 else 'a', drop_last=p in drop_last)
    shutil.copy(case_json, os.path.join(dst, 'case.json'))
    s = json.load(open(schedule)); s['windows'][0]['cycles'] = ncyc; s['windows'][0]['t1'] = t_end; s['window_cycles'] = dict(s.get('window_cycles') or {}, n=ncyc)
    json.dump(s, open(os.path.join(dst, 'physio_schedule.json'), 'w'), indent=1)


def paths(p, root=None):
    r = root or P
    return os.path.join(r, A, CLS, p), os.path.join(r, A, SRC_CLS, DESIGNS[p]['A']), os.path.join(r, A, SRC_CLS, DESIGNS[p]['B'])


def jload(f): return json.load(open(f)) if os.path.isfile(f) else None


def used_leg(cd, k):
    for l in ('S%d' % k, 'S%db' % k):
        if os.path.isfile(os.path.join(cd, 'resources_%s.json' % l)): return l
    return None


def same_binary(a, b): return bool(a and b) and all(a.get(k) == b.get(k) for k in ('febio_sha256', 'lib_sha256', 'solver_plugin'))


def prestart(p, leg, root=None):
    """before a leg is started: the build gates hold, the leg input is the one of the build, the file the leg starts from is the one that was
    handed over, and the binary, library and solver plug-in on disk are those of the stored run A (another binary would void the comparison)."""
    cd, src, _ = paths(p, root); rec = jload(os.path.join(cd, 'relay_legs.json')) or {}; L = (rec.get('legs') or {}).get(leg) or {}; k = seg_of(leg); c = {}
    c['build gates all hold'] = bool(rec.get('gates')) and all(rec['gates'].values())
    f = os.path.join(cd, 'w_' + leg, 'restart.feb'); c['leg input is the one the build recorded'] = os.path.isfile(f) and sha(f) == L.get('restart_sha256')
    c['leg not started before'] = not os.path.exists(os.path.join(cd, 'started_at_' + leg))
    if leg.endswith('b'): c['second start only after a first start stopped from outside'] = os.path.isfile(os.path.join(cd, 'INTERRUPTED_' + leg[:-1])) and not os.path.exists(os.path.join(cd, 'resources_%s.json' % leg[:-1]))
    if k == 1: c['copied insertion checkpoint equals the stored run A checkpoint'] = os.path.isfile(os.path.join(cd, 'case.dmp')) and sha(os.path.join(cd, 'case.dmp')) == rec.get('source_checkpoint_sha256') == sha(os.path.join(src, 'case.dmp'))
    else:
        h = jload(os.path.join(cd, 'handover_S%d.json' % (k - 1))) or {}; hf = os.path.join(cd, 'handover_S%d.dmp' % (k - 1)); prev = used_leg(cd, k - 1)
        g = jload(os.path.join(cd, 'gate_%s.json' % prev)) if prev else None
        c['segment %d has a gated end' % (k - 1)] = bool(g and g.get('ok'))
        c['hand-over file equals the checkpoint of the gated leg'] = bool(prev) and os.path.isfile(hf) and h.get('from_leg') == prev and sha(hf) == h.get('sha256') == sha(os.path.join(cd, 'w_' + prev, 'leg_end.dmp'))
    la = jload(os.path.join(src, 'launch.json'))
    try:
        sys.path.insert(0, os.path.join(P, 'scripts/5_compute')); import h24_preflight as h24, h47_restart_pilot as h47
        now = dict(febio_sha256=h24.sha(h47.FEBIO_FRIC), lib_sha256=h24.sha(os.path.join(P, 'third_party/FEBio/cbuild_fric/lib/libfebiomech.so')), solver_plugin=h24.solver_plugin(h47.CNF))
    except Exception as ex: now = None; c['binary record readable (%s)' % type(ex).__name__] = False
    c['binary, library and solver plug-in on disk are those of run A'] = same_binary(la, now)
    res = dict(leg=leg, ok=all(c.values()), checks=c); json.dump(res, open(os.path.join(cd, 'prestart_%s.json' % leg), 'w'), indent=1, ensure_ascii=False)
    return res


def gate_leg(p, leg, root=None, write=True):
    """mechanism gate of an ended leg (the RELAYT gates, at every hand-over): reads resources_<leg>.json, launch_<leg>.json, the marker files and
    the C3 rotation log of the leg. It does not open the cage or endplate logs."""
    import relayt_read as RD, e04_dislocation as e4
    cd, src, _ = paths(p, root); rec = jload(os.path.join(cd, 'relay_legs.json')) or {}; L = (rec.get('legs') or {}).get(leg) or {}
    r = jload(os.path.join(cd, 'resources_%s.json' % leg)); c = {}; rot = None
    c['end record exists'] = r is not None; r = r or {}
    c['normal end'] = bool(r.get('normal')); c['no dropped stiffness entry'] = bool(r.get('valid'))
    c['checkpoint written at the end of the leg'] = bool(r.get('dump_ok')) and os.path.isfile(os.path.join(cd, 'w_' + leg, 'leg_end.dmp'))
    c['the file the leg started from is unchanged'] = bool(r.get('archive_unchanged')); c['stick-memory line in the log'] = bool(r.get('stick_memory_logged'))
    c['not cut at the time cap'] = not os.path.exists(os.path.join(cd, 'TIME_CAP_' + leg))
    c['computed to the end of the segment'] = r.get('t_last') is not None and L.get('t1') is not None and abs(r['t_last'] - L['t1']) <= 1e-4
    c['ran with the binary, library and solver plug-in of run A'] = same_binary(jload(os.path.join(src, 'launch.json')), jload(os.path.join(cd, 'launch_%s.json' % leg)))
    c3 = os.path.join(cd, 'w_' + leg, 'C3pot.txt')
    if os.path.isfile(c3) and L.get('curve_points') and os.path.isfile(os.path.join(src, 'C3pot.txt')):
        ins = e4.read_log(os.path.join(src, 'C3pot.txt')); k0 = min(ins, key=lambda a: abs(a - T0)); neutral = float(list(ins[k0].values())[0][4])
        pts = [tuple(float(a) for a in q.split(',')) for q in L['curve_points']]; dev, n = RD.rot_law(c3, neutral, pts, L['t0'], L['t1'])
        rot = dict(neutral_rad=neutral, neutral_state_time=k0, max_dev_rad=dev, n_states=n, tolerance_rad=ROT_TOL, law='rotation = neutral + %.3f x curve(t)' % ROT)
        c['neutral rotation read at the end of the insertion (t 3.5)'] = abs(k0 - T0) <= 1e-6
        c['C3 rotation follows the curve of the segment at every logged state (1e-6 rad)'] = n > 0 and dev is not None and dev <= ROT_TOL
    else: c['C3 rotation follows the curve of the segment at every logged state (1e-6 rad)'] = False
    res = dict(leg=leg, segment=seg_of(leg), ok=all(c.values()), checks=c, rotation=rot)
    if write: json.dump(res, open(os.path.join(cd, 'gate_%s.json' % leg), 'w'), indent=1, ensure_ascii=False)
    return res


def read_design(p, cd, src_a, stored_a, stored_b, rt, root=None):
    """one design. cd: the case folder; src_a: the stored run A; stored_a / stored_b: the e10 records of CYC8G (results/method/e10/cyc8g/<tag>.json)."""
    import e10_cycles as e10
    os.makedirs(rt, exist_ok=True); relp = lambda q: os.path.relpath(q, root or P)
    att = {l: dict(started=os.path.exists(os.path.join(cd, 'started_at_' + l)), ended=os.path.isfile(os.path.join(cd, 'resources_%s.json' % l)),
                   time_cap=os.path.exists(os.path.join(cd, 'TIME_CAP_' + l)), stopped_from_outside=os.path.exists(os.path.join(cd, 'INTERRUPTED_' + l))) for l in LEGS}
    used = {k: used_leg(cd, k) for k in range(1, NSEG + 1)}; gates = {}; ok = {}
    for k in range(1, NSEG + 1):
        gates[k] = gate_leg(p, used[k], root, write=False) if used[k] else None
        ok[k] = bool(gates[k] and gates[k]['ok']) and all(ok[j] for j in range(1, k))
    # read gate: e10 (unchanged) on the stored run A must give the stored CYC8G record of run A
    ra = e10.main(os.path.join(src_a, 'w_flexion'), os.path.join(rt, '%s_runA_reread.json' % p)); sa = series(ra, NCYC); st = series(json.load(open(stored_a)), NCYC)
    dv = [abs(a - b) for a, b in zip(sa['post'], st['post'])]
    rg = dict(posterior_dev_mm=max(dv) if dv else None, max_inplane_dev_mm=abs((sa['max_inplane'] or 0) - (st['max_inplane'] or 0)))
    read_gate = bool(len(sa['post']) == len(st['post']) == NCYC and dv and rg['posterior_dev_mm'] <= 5e-5 and rg['max_inplane_dev_mm'] <= 1e-6 and sa['state'] == st['state'])
    body = dict(case=relp(cd), reference=relp(src_a), attempts=att, used_legs=used, segment_gates={k: gates[k] for k in gates}, segments_with_gated_end=[k for k in ok if ok[k]],
                read_gate=dict(ok=read_gate, **rg))
    sch = os.path.join(cd, 'w_flexion/physio_schedule.json'); pk = {}; extra = []; rep = None; post = []
    if used[1]:
        cj = os.path.join(cd, 'w_%s/case.json' % used[1])
        parts = [os.path.join(cd, 'w_' + used[1])] + [os.path.join(cd, 'w_' + used[k]) for k in (2, 3) if used[k] and all(ok[j] for j in range(1, k))]
        folder(os.path.join(cd, 'read_S1'), parts[:1], cj, sch, NCYC, seg_limits(1)[1])
        sc = series(e10.main(os.path.join(cd, 'read_S1'), os.path.join(rt, '%s_S1.json' % p)), NCYC)
        r_ok, r_why, r_cmp = reproduction(sa, sc); _, b_why, b_cmp = reproduction(series(json.load(open(stored_b)), NCYC), sc)
        rep = dict(reproduced=r_ok, why=r_why, against_run_A=r_cmp, against_run_B=dict(b_cmp, why=b_why, note='reported, not a gate: run B had 4 threads and its own insertion'))
        folder(os.path.join(cd, 'read_24'), parts, cj, sch, N, seg_limits(NSEG)[1])
        d24 = e10.main(os.path.join(cd, 'read_24'), os.path.join(rt, '%s_24.json' % p)); s24 = series(d24, N); pk = s24['pk']; post = s24['post']
        body.update(baseline=d24.get('baseline'), t_end=s24['t_end'], state_e10_24_cycles=s24['state'], state_note='the state word of methods/e10_cycles.py, reported only: it does not see a slow drift in one direction (pending item 82)')
        for k in range(1, NSEG + 1):                 # a first start stopped from outside: its computed peaks count for the fail rule only
            l = 'S%d' % k
            if att[l]['stopped_from_outside'] and all(ok[j] for j in range(1, k)) and all(os.path.isfile(os.path.join(cd, 'w_' + l, g)) for g in LOGS):
                pd = os.path.join(cd, 'read_partial_' + l); before = [os.path.join(cd, 'w_' + used[j]) for j in range(1, k)]; cut = os.path.join(cd, 'w_' + l)
                folder(pd, before + [cut], cj, sch, N, seg_limits(NSEG)[1], drop_last=(cut,))
                sp = series(e10.main(pd, os.path.join(rt, '%s_partial_%s.json' % (p, l))), N)
                extra += [v for (c, w), v in sorted(sp['pk'].items()) if NCYC * (k - 1) < c <= NCYC * k]
    complete = all(ok.values())
    v, why = verdict24(pk, extra, complete, bool(rep and rep['reproduced']), read_gate)
    cyc = [dict(cycle=c, flexion_peak_mm=pk.get((c, 'flexion')), extension_peak_mm=pk.get((c, 'extension')), extension_peak_posterior_mm=(post[c - 1] if c <= len(post) else None)) for c in range(1, N + 1)]
    body.update(verdict=v, verdict_reason=why, complete=complete, peak_read_outs=len(pk), max_peak_mm=max(pk.values()) if pk else None, peaks_of_stopped_starts_mm=extra,
                first_cycle_over={'%.2f' % x: first_over(pk, x) for x in (LO, LIMIT, HI)}, reproduction=rep, cycles=cyc, segment_drift=moving(post),
                hand_over_steps_mm=[round(post[NCYC * k] - post[NCYC * k - 1], 4) if len(post) > NCYC * k else None for k in (1, 2)],
                hand_over_note='cycle 9 minus cycle 8 and cycle 17 minus cycle 16 of the extension-peak posterior translation: one cycle of change plus whatever the hand-over adds; the two cannot be told apart (RELAYT: 無法判定)',
                class_table=CLASS_NOTE)
    return body


def main():
    out = os.path.join(E, 'results/method/e10/cyc24.json'); rt = os.path.join(E, 'results/method/e10/cyc24'); mark = os.path.join(rt, 'read_started')
    if os.path.exists(out): sys.exit('results/method/e10/cyc24.json exists: the study is read once')
    for p in DESIGNS:
        lane = os.path.join(P, A, 'gap_1208', 'lane_cyc24_%s.log' % p)
        if not (os.path.isfile(lane) and 'CYC24 LANE DONE %s' % p in open(lane).read()): sys.exit('the lane of %s has not printed CYC24 LANE DONE: not read' % p)
    os.makedirs(rt, exist_ok=True)
    try: fd = os.open(mark, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError: sys.exit('a read was started before (%s) and left no result: not read again without a registered decision' % os.path.relpath(mark, E))
    import time
    os.write(fd, time.strftime('%Y-%m-%d %H:%M:%S\n').encode()); os.close(fd)
    designs = {}
    for p, d in DESIGNS.items():
        cd, src, _ = paths(p)
        designs[p] = read_design(p, cd, src, os.path.join(E, 'results/method/e10/cyc8g/%s.json' % d['tagA']), os.path.join(E, 'results/method/e10/cyc8g/%s.json' % d['tagB']), rt)
    res = dict(pre_registration='results/method/e10/CYC24_PREREGISTRATION.md', study='CYC24', U_mm=U, limit_mm=LIMIT, band_mm=BAND, fail_over_mm=HI, pass_under_mm=LO, cycles=N, rule=RULE,
               designs=designs, verdicts={p: designs[p]['verdict'] for p in designs})
    json.dump(res, open(out, 'w'), indent=1, ensure_ascii=False)
    print(json.dumps(dict(verdicts=res['verdicts'], reasons={p: designs[p]['verdict_reason'] for p in designs}), ensure_ascii=False))


def selftest():
    full = {(c, w): 0.6 for c in range(1, N + 1) for w in ('flexion', 'extension')}; ed = lambda v: {**full, (20, 'extension'): v}
    assert verdict24(full, [], True, True)[0] == PASS and verdict24(full, [], True, True, read_gate=False)[0] == VOID
    assert verdict24(ed(0.9499), [], True, True)[0] == PASS and verdict24(ed(0.95), [], True, True)[0] == OPEN and verdict24(ed(1.0001), [], True, True)[0] == OPEN
    assert verdict24(ed(1.05), [], True, True)[0] == OPEN and verdict24(ed(1.0501), [], True, True)[0] == FAIL and verdict24(ed(1.0501), [], False, True)[0] == FAIL_LB
    part = {k: v for k, v in full.items() if k[0] <= 12}
    assert verdict24(part, [], False, True)[0] == NOANS and verdict24(part, [], True, True)[0] == NOANS and verdict24({**part, (12, 'flexion'): 1.2}, [], False, True)[0] == FAIL_LB
    assert verdict24(full, [1.3], True, True)[0] == FAIL and verdict24(part, [1.3], False, False)[0] == FAIL_LB and verdict24(full, [1.04], True, True)[0] == PASS
    assert verdict24(full, [], True, False)[0] == NOREP and verdict24(ed(1.2), [], True, False)[0] == FAIL and verdict24(part, [], False, False)[0] == NOANS
    assert verdict24({}, [], False, False)[0] == NOANS
    s = lambda v, st='steady': dict(post=list(v), state=st, complete=len(v) == NCYC, pk={(c, w): 0.5 for c in range(1, NCYC + 1) for w in ('flexion', 'extension')})
    a = s([0.5 + 0.02 * i for i in range(8)])
    assert reproduction(a, s([0.5 + 0.02 * i + 0.0309 for i in range(8)]))[0] and not reproduction(a, s([0.5 + 0.02 * i + 0.0311 for i in range(8)]))[0]
    assert not reproduction(a, s(a['post'], 'ratcheting'))[0] and not reproduction(a, s(a['post'][:7]))[0] and not reproduction(a, None)[0]
    b = s(a['post']); b['pk'][(3, 'flexion')] = 0.532; assert not reproduction(a, b)[0]
    m = moving([0.5 + 0.005 * i for i in range(8)] + [0.6] * 8 + [0.7 - 0.01 * i for i in range(8)])
    assert [x['flag'] for x in m] == ['still moving', 'no conclusion', 'moving back'] and len(moving([0.5] * 15)) == 1
    assert first_over(ed(0.97), LO) == 20 and first_over(full, LO) is None and seg_limits(2) == (19.5, 35.5) and seg_limits(3)[1] == 51.5
    import tempfile
    td = tempfile.mkdtemp()
    try:
        f = os.path.join(td, 'a.txt'); open(f, 'w').write(''.join('*Step  = %d\n*Time  = %g\n*Data  = x\n1,%d\n' % (i, 3.5 + i, i) for i in range(1, 9)))
        g = os.path.join(td, 'b.txt'); copy_states(f, g); assert open(g).read() == open(f).read()
        copy_states(f, g, drop_last=True); assert open(g).read().count('*Time') == 7 and '*Time  = 11.5' not in open(g).read()
        copy_states(f, g, shift=16.0); assert '*Time  = 20.5\n' in open(g).read() and open(g).read().count('*Time') == 8
        copy_states(f, g, every=4); assert open(g).read().count('*Time') == 3 and '*Time  = 11.5' in open(g).read()
        copy_states(f, g, 'a'); assert open(g).read().count('*Time') == 11
    finally: shutil.rmtree(td)
    print('SELFTEST OK')


def dry(out):
    """the read path on stand-ins (NOT a result): a case folder under <out> whose legs are thinned copies of the stored logs of p094
    (S1 = run A, S2 = run A shifted by 16, S3 = run A shifted by 32; run A's own neutral rotation, so the rotation gate is a real check), with stand-in leg records. Writes only under <out>."""
    p = 'p094'; cd0, a, b = paths(p); root = os.path.abspath(out); cd = os.path.join(root, A, CLS, p); sa = os.path.join(root, A, SRC_CLS, DESIGNS[p]['A']); os.makedirs(cd); os.makedirs(os.path.join(sa, 'w_flexion'))
    import relayt_build as RB
    for f in ('launch.json', 'C3pot.txt', 'cage_nodes.txt', 'C4_endplate_nodes.txt'): shutil.copy(os.path.join(a, f), sa)
    for lg in LOGS: copy_states(os.path.join(a, 'w_flexion', lg), os.path.join(sa, 'w_flexion', lg), every=20)
    for f in ('physio_schedule.json', 'case.json'): shutil.copy(os.path.join(a, 'w_flexion', f), os.path.join(sa, 'w_flexion'))
    os.makedirs(os.path.join(cd, 'w_flexion')); shutil.copy(os.path.join(a, 'w_flexion/physio_schedule.json'), os.path.join(cd, 'w_flexion'))
    pts = RB.curve_points(open(os.path.join(a, 'case.feb')).read()); legs = {}
    for k, (srcw, sh) in enumerate(((os.path.join(a, 'w_flexion'), 0.0), (os.path.join(a, 'w_flexion'), 16.0), (os.path.join(a, 'w_flexion'), 32.0)), 1):
        l = 'S%d' % k; wd = os.path.join(cd, 'w_' + l); os.makedirs(wd); t0, t1 = seg_limits(k)
        for lg in LOGS: copy_states(os.path.join(srcw, lg), os.path.join(wd, lg), shift=sh, every=20)
        c = json.load(open(os.path.join(a, 'w_flexion/case.json'))); c.setdefault('params', {})['restart_source'] = os.path.join(A, SRC_CLS, DESIGNS[p]['A']); json.dump(c, open(os.path.join(wd, 'case.json'), 'w'))
        open(os.path.join(wd, 'leg_end.dmp'), 'w').write(l)
        legs[l] = dict(t0=t0, t1=t1, curve_points=['%r,%s' % (q[0] + sh, q[2].split(',')[1]) for q in pts])
        json.dump(dict(normal=True, valid=True, dump_ok=True, archive_unchanged=True, stick_memory_logged=True, t_last=t1), open(os.path.join(cd, 'resources_%s.json' % l), 'w'))
        shutil.copy(os.path.join(a, 'launch.json'), os.path.join(cd, 'launch_%s.json' % l)); open(os.path.join(cd, 'started_at_' + l), 'w').write('0')
    json.dump(dict(legs=legs, gates={'stand-in': True}), open(os.path.join(cd, 'relay_legs.json'), 'w'))
    rt = os.path.join(root, 'rt'); os.makedirs(rt)
    thin = lambda tag: (json.dump(__import__('e10_cycles').main(os.path.join(sa, 'w_flexion'), os.path.join(rt, 'thin_A.json')), open(os.path.join(rt, 'stored_%s.json' % tag), 'w')) or os.path.join(rt, 'stored_%s.json' % tag))
    stored = thin('A')         # the stand-in for the stored record of run A is the e10 record of the thinned run A itself, so the read gate can hold
    r = read_design(p, cd, sa, stored, os.path.join(E, 'results/method/e10/cyc8g/%s.json' % DESIGNS[p]['tagB']), rt, root)
    json.dump(r, open(os.path.join(root, 'dry_result.json'), 'w'), indent=1, ensure_ascii=False)
    print(json.dumps(dict(NOT_A_RESULT=True, verdict=r['verdict'], reason=r['verdict_reason'], read_gate=r['read_gate'], complete=r['complete'], peak_read_outs=r['peak_read_outs'], max_peak_mm=r['max_peak_mm'],
                          gates={k: (g or {}).get('ok') for k, g in r['segment_gates'].items()}, reproduction=(r['reproduction'] or {}).get('why'), drift=[(x['segment'], x['flag']) for x in r['segment_drift']],
                          hand_over_steps_mm=r['hand_over_steps_mm']), ensure_ascii=False, indent=1))


if __name__ == '__main__':
    a = sys.argv[1:]      # a bare call is THE one read: a mistyped argument must not fall through to it
    if not a: main()
    elif a == ['--test']: selftest()
    elif len(a) == 2 and a[0] == '--dry': dry(a[1])
    elif len(a) in (3, 4) and a[0] in ('--gate', '--prestart') and a[1] in DESIGNS and a[2] in LEGS:
        root = os.path.abspath(a[3]) if len(a) == 4 else None
        if root and os.path.realpath(root) == os.path.realpath(P): root = None
        r = (gate_leg if a[0] == '--gate' else prestart)(a[1], a[2], root)
        for k, v in r['checks'].items(): print('%s %-4s %-84s %s' % (a[0][2:], a[2], k, 'ok' if v else 'FAIL'))
        sys.exit(0 if r['ok'] else 1)
    else: sys.exit('cyc24_read.py: unknown argument(s) %s; a call with no argument is the one read; allowed: --test, --dry <folder>, --gate <p> <leg> [root], --prestart <p> <leg> [root]' % a)
