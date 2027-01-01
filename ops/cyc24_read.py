"""CYC24 read-out and segment checks (pre-registration results/method/e10/CYC24_PREREGISTRATION.md; PI pending item 82, option 甲二).
24 cycles for p094 and p110 in three relay segments of 8 cycles (class pilot_cyc24G; built by ops/cyc24_build.py, run by ops/cyc24_lane.sh).
Segment k = cycles 8k-7 .. 8k, t 3.5 + 16 (k - 1) -> 3.5 + 16 k. Legs: S1, S2, S3; S1b, S2b, S3b = the one further start of a segment whose
first start was stopped from outside (same input, own folder). The used leg of a segment = the first of (Sk, Skb) that has an end record.
Amendment 6 (2027-01-02, before any read): a stop from outside uses up no start, so a segment may have legs Sk, Skb, Skc ...; a leg with a valid record
OUTSIDE_<leg>.json (ops/cyc24_outside.py) is never the used leg, also when it has an end record; its computed peaks count as those of any other started leg.
Amendment 2 of the registration (2026-12-26, before any start): the 24-cycle series is made of the GATED segments only (an unbroken chain from
segment 1). Every other started leg of a segment whose earlier segments are gated (stopped from outside, cut at the time cap, ended without
an end record, or ended without a gated end) is read up to its last whole logged state. Its computed peaks COUNT (fail rule, and they block a
pass) when the mechanism checks that need no end of the leg hold (leg_mechanism); they are listed and NOT counted when one of them fails.
Amendment 3 (2026-12-26, after the start of the lanes, before any read; audit finding D-20261226-119): the one read never ends without a result
file. It refuses BEFORE its marker when an input it needs is absent (the case folder, the stored run A with its three logs, the stored records).
After the marker an error is caught where it happens and becomes a verdict that is never a pass: the stored run A cannot be re-read -> the read
gate is not met -> 作廢; the gated segments or segment 1 cannot be read -> a read error -> 沒有答案 (or 超過位移限值（下界） when a counted peak of
another leg is over 1.05 mm); any other error in the read of a design -> 沒有答案 for that design, the other design is still read. A started leg
that left some of its three logs but not all of them is a leg that cannot be read (never a pass); a leg that left no log with a state computed
nothing and is listed only. The functions the lanes call (prestart, gate_leg) are not changed.

The verdict of THIS study (per design; values as the read-out stores them, rounded to 0.0001 mm; "peak" = any-direction translation of the cage
at the logged state nearest a flexion / extension peak time, within 0.05 of it, as in ops/cyc8g_read.py):
  1 read gate fails (methods/e10_cycles.py does not reproduce the stored CYC8G record of run A)        -> 作廢
  2 any counted computed peak of any leg, the stopped and cut ones included, over 1.05 mm               -> 超過位移限值 (24 cycles complete)
                                                                                                           超過位移限值（下界） (not complete)
  3 not complete (a segment not started, not ended, cut, or without a gated end; fewer than 48 peaks;
    or a started leg that could not be read)                                                            -> 沒有答案 (never a pass)
  4 segment 1 does not reproduce the stored run A (rule of ops/cyc8g_read.py for run B, U = 0.031 mm)   -> 不重現
  5 largest counted peak (the 48 of cycles 1 .. 24 and those of the other started legs) under 0.95 mm  -> 24 圈內通過 (no word on cycle 25)
  6 otherwise (largest counted peak from 0.95 to 1.05 mm)                                               -> 未定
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
       python3 ops/cyc24_read.py --dry-cut <folder>            the same with segment 2 cut at the time cap (no end record, the three logs cut in
                                                               the middle of different states) and segment 3 not started; NOT a result
[root] = another tree that holds human_study/al_v2/... (walk of the lane on stand-ins); the one read always uses the platform repository."""
import os, sys, json, shutil, hashlib
E = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); P = os.path.join(os.path.dirname(E), 'biocage_simulation_test_oct2026')
sys.path.insert(0, os.path.join(E, 'methods')); sys.path.insert(0, os.path.join(E, 'ops'))
A = 'human_study/al_v2'; CLS = 'pilot_cyc24G'; SRC_CLS = 'pilot_cyc8g56GNdt'
DESIGNS = {'p094': dict(A='p094_gpu3', B='p094r1_gpu3', tagA='p094', tagB='p094r1'), 'p110': dict(A='p110_gpu5', B='p110r1_gpu5', tagA='p110', tagB='p110r1')}
U = 0.031; LIMIT = 1.0; BAND = 0.05; HI = 1.05; LO = 0.95; NSEG = 3; NCYC = 8; N = NSEG * NCYC; T0 = 3.5; SEG_T = 16.0; TOL_T = 0.05
ROT = 0.126; ROT_TOL = 1e-6; LOGS = ('cage_nodes.txt', 'C4_endplate_nodes.txt', 'C3pot.txt'); import cyc24_outside as OUT; LEGS = tuple(l for k in range(1, NSEG + 1) for l in OUT.names(k))      # amendment 6: S3, S3b, S3c ...
PASS = '24 圈內通過'; OPEN = '未定'; NOANS = '沒有答案'; NOREP = '不重現'; FAIL = '超過位移限值'; FAIL_LB = '超過位移限值（下界）'; VOID = '作廢'
RULE = ('read gate fails -> 作廢; any counted computed peak over 1.05 mm -> 超過位移限值 (24 cycles complete) / 超過位移限值（下界） (not complete); not complete, or a started leg '
        'that could not be read -> 沒有答案; segment 1 does not reproduce run A (U 0.031 mm) -> 不重現; largest counted peak under 0.95 mm -> 24 圈內通過; otherwise -> 未定. '
        'Counted = the peaks of the gated segments and of every other started leg whose mechanism checks hold (amendment 2)')
END_ONLY = ('end record exists', 'normal end', 'checkpoint written at the end of the leg', 'not cut at the time cap', 'computed to the end of the segment')   # gate checks that only say "the leg did not reach its end"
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


def verdict24(pk, extra, complete, reproduced, read_gate=True, unread=0):
    """pk: {(cycle, window): mm} of the gated segments; extra: counted peaks (mm) of the other started legs (stopped from outside, cut at the
    time cap, ended without a record or without a gated end) whose mechanism checks hold; complete: three gated segments; reproduced: segment 1
    against run A (True / False); unread: started legs that could not be read (rule 2 cannot be applied to them: never a pass).
    Returns (verdict, reason)."""
    if not read_gate: return VOID, 'the read gate failed: no verdict'
    allv = list(pk.values()) + list(extra); full = bool(complete) and not unread and set(pk) == {(c, w) for c in range(1, N + 1) for w in ('flexion', 'extension')}
    if any(v > HI for v in allv): return (FAIL if full else FAIL_LB), 'a computed peak is over %.2f mm (largest %.4f)' % (HI, max(allv))
    if unread: return NOANS, '%d started leg(s) could not be read: the fail rule cannot be applied to what they computed' % unread
    if not full: return NOANS, 'the 24 cycles are not complete with gated segment ends (%d of %d peak read-outs)' % (len(pk), 2 * N)
    if not reproduced: return NOREP, 'segment 1 does not reproduce the stored run A within U'
    if max(allv) < LO: return PASS, 'largest peak %.4f mm is under %.2f mm through cycle %d' % (max(allv), LO, N)
    if max(pk.values()) < LO: return OPEN, 'a computed peak of a start that is not the used one (%.4f mm) lies in the band %.2f .. %.2f mm' % (max(extra), LO, HI)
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
    for l in OUT.names(k):
        if os.path.isfile(os.path.join(cd, 'resources_%s.json' % l)) and not OUT.valid(cd, l)[0]: return l
    return None


def same_binary(a, b): return bool(a and b) and all(a.get(k) == b.get(k) for k in ('febio_sha256', 'lib_sha256', 'solver_plugin'))


def prestart(p, leg, root=None):
    """before a leg is started: the build gates hold, the leg input is the one of the build, the file the leg starts from is the one that was
    handed over, and the binary, library and solver plug-in on disk are those of the stored run A (another binary would void the comparison)."""
    cd, src, _ = paths(p, root); rec = jload(os.path.join(cd, 'relay_legs.json')) or {}; L = (rec.get('legs') or {}).get(leg) or {}; k = seg_of(leg); c = {}
    c['build gates all hold'] = bool(rec.get('gates')) and all(rec['gates'].values())
    f = os.path.join(cd, 'w_' + leg, 'restart.feb'); c['leg input is the one the build recorded'] = os.path.isfile(f) and sha(f) == L.get('restart_sha256')
    c['leg not started before'] = not os.path.exists(os.path.join(cd, 'started_at_' + leg))
    if OUT.previous(leg): c['further start only after every earlier start has a valid record of a stop from outside (amendment 6)'] = all(OUT.valid(cd, l)[0] for l in OUT.names(k)[:OUT.names(k).index(leg)])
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


def leg_mechanism(p, leg, root=None):
    """amendment 2: the mechanism checks of a started leg that need no end of the leg (gate_leg without END_ONLY). With an end record its
    values are taken; without one they are read from the files the leg left (launch record, stderr, FEBio log, the file it started from).
    The C3 rotation law is checked over the logged states, without the last one unless the leg ended normally (a stop may have cut it).
    A leg that fails one of these checks does not count (registration: a segment whose mechanism check fails does not count)."""
    import relayt_read as RD, e04_dislocation as e4, tempfile
    cd, src, _ = paths(p, root); rec = jload(os.path.join(cd, 'relay_legs.json')) or {}; L = (rec.get('legs') or {}).get(leg) or {}; wd = os.path.join(cd, 'w_' + leg)
    r = jload(os.path.join(cd, 'resources_%s.json' % leg)); la = jload(os.path.join(cd, 'launch_%s.json' % leg)); c = {}; rot = None
    c['ran with the binary, library and solver plug-in of run A'] = same_binary(jload(os.path.join(src, 'launch.json')), la)
    if r is not None:
        c['no dropped stiffness entry'] = bool(r.get('valid')); c['the file the leg started from is unchanged'] = bool(r.get('archive_unchanged')); c['stick-memory line in the log'] = bool(r.get('stick_memory_logged'))
    else:
        err = os.path.join(cd, 'stderr_%s.log' % leg); lg = os.path.join(wd, 'case.log'); arch = os.path.normpath(os.path.join(wd, L.get('archive') or 'no archive recorded'))
        c['no dropped stiffness entry'] = os.path.isfile(err) and 'CRSSparseMatrix::add' not in open(err, errors='ignore').read()
        c['the file the leg started from is unchanged'] = bool(la and la.get('archive_sha256')) and os.path.isfile(arch) and sha(arch) == la['archive_sha256']
        c['stick-memory line in the log'] = os.path.isfile(lg) and any('stick_memory = 1' in l for l in open(lg, errors='ignore') if 'BIOCAGE patch 7' in l)
    key = 'C3 rotation follows the curve of the segment at every logged state (1e-6 rad)'; c[key] = False; c3 = os.path.join(wd, 'C3pot.txt')
    if os.path.isfile(c3) and L.get('curve_points') and os.path.isfile(os.path.join(src, 'C3pot.txt')):
        td = tempfile.mkdtemp()
        try:
            whole = os.path.join(td, 'C3pot.txt'); copy_states(c3, whole, drop_last=not (r and r.get('normal')))
            ins = e4.read_log(os.path.join(src, 'C3pot.txt')); k0 = min(ins, key=lambda a: abs(a - T0)); neutral = float(list(ins[k0].values())[0][4])
            pts = [tuple(float(a) for a in q.split(',')) for q in L['curve_points']]; dev, n = RD.rot_law(whole, neutral, pts, L['t0'], L['t1'])
        finally: shutil.rmtree(td)
        rot = dict(neutral_rad=neutral, neutral_state_time=k0, max_dev_rad=dev, n_states=n, tolerance_rad=ROT_TOL, law='rotation = neutral + %.3f x curve(t)' % ROT)
        c['neutral rotation read at the end of the insertion (t 3.5)'] = abs(k0 - T0) <= 1e-6; c[key] = n > 0 and dev is not None and dev <= ROT_TOL
    return dict(leg=leg, ok=all(c.values()), checks=c, rotation=rot, end_record=r is not None)


def largest_any_state(wd, src, t_from):
    """reported, never a verdict (amendment 2): the largest any-direction translation over ALL logged states of a read folder after t_from
    and its time. Baseline: the t 3.5 state of the insertion logs of run A (as methods/e10_cycles.py takes it). A leg cut while the cage
    was sliding between two peak times has no computed peak over the limit; this number shows it to the person who writes the conclusion."""
    import numpy as np, e04_dislocation as e4
    m = lambda d, t: np.array(list(d[t].values())).mean(0)
    cn0 = e4.read_log(os.path.join(src, 'cage_nodes.txt')); c40 = e4.read_log(os.path.join(src, 'C4_endplate_nodes.txt')); k = min((t for t in cn0 if t in c40), key=lambda t: abs(t - T0))
    if abs(k - T0) >= 1e-3: return None
    u0 = m(cn0, k) - m(c40, k); cn = e4.read_log(os.path.join(wd, 'cage_nodes.txt')); c4 = e4.read_log(os.path.join(wd, 'C4_endplate_nodes.txt')); best = None
    for t in sorted(t for t in cn if t in c4 and t > t_from + 1e-9):
        u = m(cn, t) - m(c4, t) - u0; v = float(np.hypot(u[0], u[1]))
        if best is None or v > best[0]: best = (v, t)
    return dict(mm=round(best[0], 4), t=best[1]) if best else None


def how_ended(att, is_used):
    if is_used: return 'ended with an end record, no gated end'
    if att.get('outside'): return 'stopped from outside (amendment 6, kind %s)' % att['outside']
    if att['time_cap']: return 'cut at the time cap, no end record'
    if att['ended_no_record']: return 'ended without an end record while the lane was alive'
    if att['stopped_from_outside']: return 'stopped from outside, no end record'
    return 'started, no end record and no marker'


def read_design(p, cd, src_a, stored_a, stored_b, rt, root=None):
    """one design. cd: the case folder; src_a: the stored run A; stored_a / stored_b: the e10 records of CYC8G (results/method/e10/cyc8g/<tag>.json)."""
    import e10_cycles as e10
    os.makedirs(rt, exist_ok=True); relp = lambda q: os.path.relpath(q, root or P); ex_ = lambda e: '%s: %s' % (type(e).__name__, str(e)[:300])
    att = {l: dict(started=os.path.exists(os.path.join(cd, 'started_at_' + l)), ended=os.path.isfile(os.path.join(cd, 'resources_%s.json' % l)),
                   time_cap=os.path.exists(os.path.join(cd, 'TIME_CAP_' + l)), stopped_from_outside=os.path.exists(os.path.join(cd, 'INTERRUPTED_' + l)),
                   ended_no_record=os.path.exists(os.path.join(cd, 'ENDED_NO_RECORD_' + l)), outside=(OUT.jload(os.path.join(cd, 'OUTSIDE_%s.json' % l)) or {}).get('kind') if OUT.valid(cd, l)[0] else None)
           for l in LEGS if l[2:] in ('', 'b') or os.path.exists(os.path.join(cd, 'started_at_' + l))}
    used = {k: used_leg(cd, k) for k in range(1, NSEG + 1)}; gates = {}; ok = {}; errors = []
    for l in att:                             # amendment 6: a record that does not hold is a read error (never a pass)
        if os.path.exists(os.path.join(cd, 'OUTSIDE_%s.json' % l)) and not att[l]['outside']: errors.append('%s: the record of the stop from outside does not hold: %s' % (l, OUT.valid(cd, l)[1]))
    for k in range(1, NSEG + 1):
        gates[k] = None
        if used[k]:
            try: gates[k] = gate_leg(p, used[k], root, write=False)
            except Exception as e:                # e.g. the last state of the C3 log was cut by a signal: the leg has no gated end; it is read below as a leg that did not reach its end
                gates[k] = dict(leg=used[k], segment=k, ok=False, checks={'gate could be evaluated': False}, rotation=None, error=ex_(e))
        ok[k] = bool(gates[k] and gates[k]['ok']) and all(ok[j] for j in range(1, k))
    # read gate: e10 (unchanged) on the stored run A must give the stored CYC8G record of run A
    sa = None; read_gate = False
    try:
        ra = e10.main(os.path.join(src_a, 'w_flexion'), os.path.join(rt, '%s_runA_reread.json' % p)); sa = series(ra, NCYC); st = series(json.load(open(stored_a)), NCYC)
        dv = [abs(a - b) for a, b in zip(sa['post'], st['post'])]
        rg = dict(posterior_dev_mm=max(dv) if dv else None, max_inplane_dev_mm=abs((sa['max_inplane'] or 0) - (st['max_inplane'] or 0)))
        read_gate = bool(len(sa['post']) == len(st['post']) == NCYC and dv and rg['posterior_dev_mm'] <= 5e-5 and rg['max_inplane_dev_mm'] <= 1e-6 and sa['state'] == st['state'])
    except Exception as e:                    # amendment 3: the stored run A cannot be re-read: the read gate is not met (作廢), the read goes on and lists what it finds
        sa = None; read_gate = False; rg = dict(posterior_dev_mm=None, max_inplane_dev_mm=None, error=ex_(e)); errors.append('read gate (re-read of the stored run A): ' + rg['error'])
    body = dict(case=relp(cd), reference=relp(src_a), attempts=att, used_legs=used, segment_gates={k: gates[k] for k in gates}, segments_with_gated_end=[k for k in ok if ok[k]],
                read_gate=dict(ok=read_gate, **rg))
    sch = os.path.join(cd, 'w_flexion/physio_schedule.json'); pk = {}; extra = []; rep = None; post = []; others = {}
    cj = next((f for f in (os.path.join(cd, 'w_%s/case.json' % l) for l in ([used[1]] if used[1] else []) + ['S1', 'S1b']) if os.path.isfile(f)), None)
    parts = [os.path.join(cd, 'w_' + used[k]) for k in range(1, NSEG + 1) if ok[k]]            # the gated segments: an unbroken chain from segment 1
    if parts:
        try:                                  # amendment 3: an error in the read of the gated segments is a read error (never a pass), not the end of the read
            folder(os.path.join(cd, 'read_S1'), parts[:1], cj, sch, NCYC, seg_limits(1)[1])
            sc = series(e10.main(os.path.join(cd, 'read_S1'), os.path.join(rt, '%s_S1.json' % p)), NCYC)
            if sa is None: rep = dict(reproduced=False, why='the stored run A could not be re-read: no comparison', against_run_A=None, against_run_B=None)
            else:
                r_ok, r_why, r_cmp = reproduction(sa, sc); _, b_why, b_cmp = reproduction(series(json.load(open(stored_b)), NCYC), sc)
                rep = dict(reproduced=r_ok, why=r_why, against_run_A=r_cmp, against_run_B=dict(b_cmp, why=b_why, note='reported, not a gate: run B had 4 threads and its own insertion'))
        except Exception as e: rep = None; body['segment_1_read_error'] = ex_(e); errors.append('segment 1 (reproduction against run A): ' + body['segment_1_read_error'])
        try:
            folder(os.path.join(cd, 'read_24'), parts, cj, sch, N, seg_limits(NSEG)[1])
            d24 = e10.main(os.path.join(cd, 'read_24'), os.path.join(rt, '%s_24.json' % p)); s24 = series(d24, N); pk = dict(s24['pk']); post = list(s24['post'])
            body.update(baseline=d24.get('baseline'), t_end=s24['t_end'], state_e10_24_cycles=s24['state'], state_note='the state word of methods/e10_cycles.py, reported only: it does not see a slow drift in one direction (pending item 82)')
            try: body['largest_any_state_mm'] = largest_any_state(os.path.join(cd, 'read_24'), src_a, T0)
            except Exception as e: body['largest_any_state_mm'] = None; body['largest_any_state_error'] = ex_(e)
        except Exception as e: pk = {}; post = []; body['gated_segments_read_error'] = ex_(e); errors.append('gated segments %s: %s' % ([k for k in ok if ok[k]], body['gated_segments_read_error']))
    for k in range(1, NSEG + 1):
        if not all(ok[j] for j in range(1, k)): break          # the lane starts no leg after a segment without a gated end: nothing later is read
        for l in (q for q in OUT.names(k) if q in att):        # every started leg of the segment that is not its gated leg (amendment 2)
            if not att[l]['started'] or (l == used[k] and ok[k]): continue
            o = dict(segment=k, how=how_ended(att[l], l == used[k]), counted=False, peaks_mm=[]); others[l] = o
            try:
                m = leg_mechanism(p, l, root); o.update(mechanism_ok=m['ok'], mechanism_checks=m['checks'], rotation=m['rotation'])
                cut = os.path.join(cd, 'w_' + l)
                have = [g for g in LOGS if os.path.isfile(os.path.join(cut, g)) and os.path.getsize(os.path.join(cut, g)) > 0]
                if not have: o['note'] = 'the leg left no log with a state: it computed nothing that can be read'; continue
                if len(have) < len(LOGS): raise IOError('the leg left %d of its %d logs (%s): what it computed cannot be read' % (len(have), len(LOGS), ', '.join(have)))   # amendment 3: never a pass
                r = jload(os.path.join(cd, 'resources_%s.json' % l)); pd = os.path.join(cd, 'read_partial_' + l)
                folder(pd, parts[:k - 1] + [cut], cj, sch, N, seg_limits(NSEG)[1], drop_last=() if (r and r.get('normal')) else (cut,))
                sp = series(e10.main(pd, os.path.join(rt, '%s_partial_%s.json' % (p, l))), N)
                o['peaks_mm'] = [dict(cycle=c, window=w, mm=v) for (c, w), v in sorted(sp['pk'].items()) if NCYC * (k - 1) < c <= NCYC * k]
                o['counted'] = bool(m['ok'])
                if not m['ok']: o['note'] = 'a mechanism check failed: the peaks of this leg are listed and count for nothing'
            except Exception as e: o['counted'] = False; o['read_error'] = ex_(e); errors.append('%s: %s' % (l, o['read_error'])); continue
            if o['counted']: extra += [q['mm'] for q in o['peaks_mm']]
            try: o['largest_any_state_mm'] = largest_any_state(pd, src_a, seg_limits(k)[0])
            except Exception as e: o['largest_any_state_mm'] = None; o['largest_any_state_error'] = ex_(e)
    complete = all(ok.values())
    v, why = verdict24(pk, extra, complete, bool(rep and rep['reproduced']), read_gate, unread=len(errors))
    cyc = [dict(cycle=c, flexion_peak_mm=pk.get((c, 'flexion')), extension_peak_mm=pk.get((c, 'extension')), extension_peak_posterior_mm=(post[c - 1] if c <= len(post) else None)) for c in range(1, N + 1)]
    body.update(verdict=v, verdict_reason=why, complete=complete, peak_read_outs=len(pk), max_peak_mm=max(pk.values()) if pk else None, peaks_of_stopped_starts_mm=extra,
                other_started_legs=others, read_errors=errors,
                other_started_legs_note='every started leg that is not the gated leg of its segment (amendment 2). counted = its mechanism checks hold: its computed peaks count for the fail rule and block a pass; '
                                        'not counted = listed only. largest_any_state_mm is a report over all logged states, never a verdict',
                first_cycle_over={'%.2f' % x: first_over(pk, x) for x in (LO, LIMIT, HI)}, reproduction=rep, cycles=cyc, segment_drift=moving(post),
                hand_over_steps_mm=[round(post[NCYC * k] - post[NCYC * k - 1], 4) if len(post) > NCYC * k else None for k in (1, 2)],
                hand_over_note='cycle 9 minus cycle 8 and cycle 17 minus cycle 16 of the extension-peak posterior translation: one cycle of change plus whatever the hand-over adds; the two cannot be told apart (RELAYT: 無法判定)',
                class_table=CLASS_NOTE)
    return body


def stored_records(p): return tuple(os.path.join(E, 'results/method/e10/cyc8g/%s.json' % DESIGNS[p][t]) for t in ('tagA', 'tagB'))


def inputs_missing(p):
    """amendment 3: what the one read of design p needs and cannot be made again; asked BEFORE the marker is written (a stored run can sit
    behind a link to the archive). Returns the list of absent paths."""
    cd, src, _ = paths(p); need = [cd, os.path.join(cd, 'relay_legs.json')] + [os.path.join(src, 'w_flexion', g) for g in LOGS] + list(stored_records(p))
    return [q for q in need if not os.path.exists(q)]


def read_one(p, cd, src_a, stored_a, stored_b, rt, root=None):
    """read_design that never raises (amendment 3): an error nobody caught lower down gives 沒有答案 for this design, with the error; the
    other design is still read and the result file is still written."""
    try: return read_design(p, cd, src_a, stored_a, stored_b, rt, root)
    except Exception as e:
        import traceback
        err = '%s: %s' % (type(e).__name__, str(e)[:300])
        return dict(case=os.path.relpath(cd, root or P), reference=os.path.relpath(src_a, root or P), read_stopped=True, verdict=NOANS,
                    verdict_reason='the read of this design stopped on an error (%s): no answer, never a pass' % err, read_errors=['read of the design: ' + err],
                    traceback=traceback.format_exc()[-2000:], read_gate=dict(ok=None), complete=False, peak_read_outs=0, max_peak_mm=None, segment_gates={}, segments_with_gated_end=[],
                    reproduction=None, segment_drift=[], hand_over_steps_mm=[], other_started_legs={}, peaks_of_stopped_starts_mm=[], cycles=[], class_table=CLASS_NOTE)


def main():
    out = os.path.join(E, 'results/method/e10/cyc24.json'); rt = os.path.join(E, 'results/method/e10/cyc24'); mark = os.path.join(rt, 'read_started')
    if os.path.exists(out): sys.exit('results/method/e10/cyc24.json exists: the study is read once')
    for p in DESIGNS:
        lane = os.path.join(P, A, 'gap_1208', 'lane_cyc24_%s.log' % p)
        if not (os.path.isfile(lane) and 'CYC24 LANE DONE %s' % p in open(lane).read()): sys.exit('the lane of %s has not printed CYC24 LANE DONE: not read' % p)
    for p in DESIGNS:
        miss = inputs_missing(p)
        if miss: sys.exit('an input of the read of %s is absent (%s): not read, the marker is not written' % (p, '; '.join(os.path.relpath(q, os.path.dirname(E)) for q in miss[:4])))
    os.makedirs(rt, exist_ok=True)
    try: fd = os.open(mark, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError: sys.exit('a read was started before (%s) and left no result: not read again without a registered decision' % os.path.relpath(mark, E))
    import time
    os.write(fd, time.strftime('%Y-%m-%d %H:%M:%S\n').encode()); os.close(fd)
    designs = {}
    for p, d in DESIGNS.items():
        cd, src, _ = paths(p)
        designs[p] = read_one(p, cd, src, *stored_records(p), rt)
    res = dict(pre_registration='results/method/e10/CYC24_PREREGISTRATION.md', study='CYC24', U_mm=U, limit_mm=LIMIT, band_mm=BAND, fail_over_mm=HI, pass_under_mm=LO, cycles=N, rule=RULE,
               designs=designs, verdicts={p: designs[p]['verdict'] for p in designs})
    tmp = out + '.tmp'; json.dump(res, open(tmp, 'w'), indent=1, ensure_ascii=False, default=str); os.replace(tmp, out)      # default=str: a value json does not know never costs the read
    print(json.dumps(dict(verdicts=res['verdicts'], reasons={p: designs[p]['verdict_reason'] for p in designs}, read_errors={p: designs[p]['read_errors'] for p in designs if designs[p]['read_errors']}), ensure_ascii=False))


def selftest():
    full = {(c, w): 0.6 for c in range(1, N + 1) for w in ('flexion', 'extension')}; ed = lambda v: {**full, (20, 'extension'): v}
    assert verdict24(full, [], True, True)[0] == PASS and verdict24(full, [], True, True, read_gate=False)[0] == VOID
    assert verdict24(ed(0.9499), [], True, True)[0] == PASS and verdict24(ed(0.95), [], True, True)[0] == OPEN and verdict24(ed(1.0001), [], True, True)[0] == OPEN
    assert verdict24(ed(1.05), [], True, True)[0] == OPEN and verdict24(ed(1.0501), [], True, True)[0] == FAIL and verdict24(ed(1.0501), [], False, True)[0] == FAIL_LB
    part = {k: v for k, v in full.items() if k[0] <= 12}
    assert verdict24(part, [], False, True)[0] == NOANS and verdict24(part, [], True, True)[0] == NOANS and verdict24({**part, (12, 'flexion'): 1.2}, [], False, True)[0] == FAIL_LB
    assert verdict24(full, [1.3], True, True)[0] == FAIL and verdict24(part, [1.3], False, False)[0] == FAIL_LB and verdict24(full, [1.04], True, True)[0] == OPEN and verdict24(full, [0.9499], True, True)[0] == PASS
    assert verdict24(full, [], True, True, unread=1)[0] == NOANS and verdict24(full, [1.2], True, True, unread=1)[0] == FAIL_LB and verdict24(ed(1.2), [], True, True, unread=1)[0] == FAIL_LB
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


def dry(out, cut=False):
    """the read path on stand-ins (NOT a result): a case folder under <out> whose legs are thinned copies of the stored logs of p094
    (S1 = run A, S2 = run A shifted by 16, S3 = run A shifted by 32; run A's own neutral rotation, so the rotation gate is a real check), with stand-in leg records. Writes only under <out>.
    cut: segment 2 is a leg cut at the time cap (marker, no end record, each of its three logs cut in the middle of a different state) and
    segment 3 is not started. The peaks segment 2 computed must come out as counted peaks, equal to those of segment 1 eight cycles earlier."""
    p = 'p094'; cd0, a, b = paths(p); root = os.path.abspath(out); cd = os.path.join(root, A, CLS, p); sa = os.path.join(root, A, SRC_CLS, DESIGNS[p]['A']); os.makedirs(cd); os.makedirs(os.path.join(sa, 'w_flexion'))
    import relayt_build as RB
    for f in ('launch.json', 'C3pot.txt', 'cage_nodes.txt', 'C4_endplate_nodes.txt'): shutil.copy(os.path.join(a, f), sa)
    for lg in LOGS: copy_states(os.path.join(a, 'w_flexion', lg), os.path.join(sa, 'w_flexion', lg), every=20)
    for f in ('physio_schedule.json', 'case.json'): shutil.copy(os.path.join(a, 'w_flexion', f), os.path.join(sa, 'w_flexion'))
    os.makedirs(os.path.join(cd, 'w_flexion')); shutil.copy(os.path.join(a, 'w_flexion/physio_schedule.json'), os.path.join(cd, 'w_flexion'))
    pts = RB.curve_points(open(os.path.join(a, 'case.feb')).read()); legs = {}
    def cut_in_state(f, back):          # leave the file as a stop leaves it: the <back>-th state from the end is cut in the middle of a line
        t = open(f).read(); pos = [i for i in range(len(t)) if t.startswith('*Step', i) and (i == 0 or t[i - 1] == '\n')]; i = pos[-back]; j = t.index('\n', t.index('*Data', i)) + 1
        open(f, 'w').write(t[:j + max(3, (t.index('\n', j) - j) // 2)])
    for k, (srcw, sh) in enumerate(((os.path.join(a, 'w_flexion'), 0.0), (os.path.join(a, 'w_flexion'), 16.0), (os.path.join(a, 'w_flexion'), 32.0)), 1):
        l = 'S%d' % k; wd = os.path.join(cd, 'w_' + l); os.makedirs(wd); t0, t1 = seg_limits(k)
        if cut and k == 3: legs[l] = dict(t0=t0, t1=t1); continue
        for lg in LOGS: copy_states(os.path.join(srcw, lg), os.path.join(wd, lg), shift=sh, every=20)
        c = json.load(open(os.path.join(a, 'w_flexion/case.json'))); c.setdefault('params', {})['restart_source'] = os.path.join(A, SRC_CLS, DESIGNS[p]['A']); json.dump(c, open(os.path.join(wd, 'case.json'), 'w'))
        open(os.path.join(wd, 'leg_end.dmp'), 'w').write(l)
        legs[l] = dict(t0=t0, t1=t1, curve_points=['%r,%s' % (q[0] + sh, q[2].split(',')[1]) for q in pts])
        shutil.copy(os.path.join(a, 'launch.json'), os.path.join(cd, 'launch_%s.json' % l)); open(os.path.join(cd, 'started_at_' + l), 'w').write('0')
        if cut and k == 2:
            for lg, back in zip(LOGS, (9, 14, 4)): cut_in_state(os.path.join(wd, lg), back)
            h = os.path.join(cd, 'handover_S1.dmp'); open(h, 'w').write('stand-in'); legs[l]['archive'] = '../handover_S1.dmp'; os.remove(os.path.join(wd, 'leg_end.dmp'))
            json.dump(dict(json.load(open(os.path.join(a, 'launch.json'))), archive_sha256=sha(h)), open(os.path.join(cd, 'launch_%s.json' % l), 'w'))
            open(os.path.join(cd, 'stderr_%s.log' % l), 'w').close(); open(os.path.join(wd, 'case.log'), 'w').write(' BIOCAGE patch 7: stick_memory = 1 (stand-in line)\n')
            open(os.path.join(cd, 'TIME_CAP_' + l), 'w').write('stand-in'); continue
        json.dump(dict(normal=True, valid=True, dump_ok=True, archive_unchanged=True, stick_memory_logged=True, t_last=t1), open(os.path.join(cd, 'resources_%s.json' % l), 'w'))
    json.dump(dict(legs=legs, gates={'stand-in': True}), open(os.path.join(cd, 'relay_legs.json'), 'w'))
    rt = os.path.join(root, 'rt'); os.makedirs(rt)
    thin = lambda tag: (json.dump(__import__('e10_cycles').main(os.path.join(sa, 'w_flexion'), os.path.join(rt, 'thin_A.json')), open(os.path.join(rt, 'stored_%s.json' % tag), 'w')) or os.path.join(rt, 'stored_%s.json' % tag))
    stored = thin('A')         # the stand-in for the stored record of run A is the e10 record of the thinned run A itself, so the read gate can hold
    r = read_one(p, cd, sa, stored, stored_records(p)[1], rt, root)
    json.dump(r, open(os.path.join(root, 'dry_result.json'), 'w'), indent=1, ensure_ascii=False)
    print(json.dumps(dict(NOT_A_RESULT=True, verdict=r['verdict'], reason=r['verdict_reason'], read_gate=r['read_gate'], complete=r['complete'], peak_read_outs=r['peak_read_outs'], max_peak_mm=r['max_peak_mm'],
                          gates={k: (g or {}).get('ok') for k, g in r['segment_gates'].items()}, reproduction=(r['reproduction'] or {}).get('why'), drift=[(x['segment'], x['flag']) for x in r['segment_drift']],
                          hand_over_steps_mm=r['hand_over_steps_mm'], read_errors=r['read_errors'], largest_any_state_mm=r.get('largest_any_state_mm'),
                          other_started_legs={l: dict(how=o['how'], counted=o['counted'], mechanism_ok=o.get('mechanism_ok'), peaks=len(o['peaks_mm']), largest_any_state_mm=o.get('largest_any_state_mm'),
                                                      read_error=o.get('read_error')) for l, o in r['other_started_legs'].items()}), ensure_ascii=False, indent=1))
    if cut:
        o = r['other_started_legs'].get('S2') or {}; s1 = {(q['cycle'], w): q[w + '_peak_mm'] for q in r['cycles'] for w in ('flexion', 'extension')}
        d = [abs(q['mm'] - s1[(q['cycle'] - NCYC, q['window'])]) for q in o.get('peaks_mm', [])]
        good = (r['verdict'] == NOANS and not r['complete'] and r['segments_with_gated_end'] == [1] and r['peak_read_outs'] == 2 * NCYC and o.get('counted') is True and not r['read_errors']
                and 2 <= len(d) < 2 * NCYC and max(d) <= 1e-9 and sorted(r['peaks_of_stopped_starts_mm']) == sorted(q['mm'] for q in o['peaks_mm']) and 'S3' not in r['other_started_legs'])
        print('DRY-CUT %s: %d peaks of the cut segment 2 came out as counted peaks; largest difference to segment 1 eight cycles earlier %s mm' % ('OK' if good else 'NOT AS EXPECTED', len(d), max(d) if d else None))
    return r


if __name__ == '__main__':
    a = sys.argv[1:]      # a bare call is THE one read: a mistyped argument must not fall through to it
    if not a: main()
    elif a == ['--test']: selftest()
    elif len(a) == 2 and a[0] in ('--dry', '--dry-cut'): dry(a[1], cut=a[0] == '--dry-cut')
    elif len(a) in (3, 4) and a[0] in ('--gate', '--prestart') and a[1] in DESIGNS and a[2] in LEGS:
        root = os.path.abspath(a[3]) if len(a) == 4 else None
        if root and os.path.realpath(root) == os.path.realpath(P): root = None
        r = (gate_leg if a[0] == '--gate' else prestart)(a[1], a[2], root)
        for k, v in r['checks'].items(): print('%s %-4s %-84s %s' % (a[0][2:], a[2], k, 'ok' if v else 'FAIL'))
        sys.exit(0 if r['ok'] else 1)
    else: sys.exit('cyc24_read.py: unknown argument(s) %s; a call with no argument is the one read; allowed: --test, --dry <folder>, --dry-cut <folder>, --gate <p> <leg> [root], --prestart <p> <leg> [root]' % a)
