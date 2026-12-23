"""Round-2 autopilot: takes one batch from "design files written" to "every lane has ended, gaps listed" without a session (PI 2026-12-24).

It starts nothing by a rule of its own: it calls ops/r2_round.py (build, refresh, pump) and adds the checks that were made by hand before.

Stages (each writes work/round2/<batch>/markers/ap_<stage>.done and is skipped when that file exists; a stopped autopilot can be started again):
  marker   wait until BOTH round-2 friction classes of the platform settings name BIOCAGE_WINDOWS_BY_RESTART in restart_env with one value
           (pending item 89 (b); the settings file is the platform main line's; this program only reads it)
  build    `r2_round.py build <batch>` once. When the first design with a friction lane is built, its friction cases are checked (current h24
           preflight; the marker inside case.json). A failed check stops the build process and the autopilot. At the end every friction case is checked.
  audit    wait for work/round2/<batch>/markers/audit_ok.json (written by the session from the auditor's result; never by this program)
  pump     one tick every --tick seconds. One lane per tick at most, by `r2_round.py pump <batch> --go --max <alive + 1>`, and only when
             - no earlier start waits for its placeholder (the placeholder hold_<session> must show as alive in `gpusched status`),
             - 32 minus the reserved threads of `gpusched status` covers the lane (tied 4, friction 6),
             - the first lane of that kind (tied, friction) has shown a real start (a run folder with started_at).
           Ends when no lane is alive and none is left to start: writes autopilot/final_gaps.json and the line DONE.

It never starts a lane "by hand" (a design with a started case and a case left over): it writes an ALERT for that design and goes on with the others.
ALERT (goes on): a lane for a start by hand; a case with no end record and no live lane (interrupted); a design that stays NOT READY.
ALERT + STOP: the first design's check fails; the build ends without its marker; a started lane shows no placeholder; a lane start fails; the first
lane of a kind ends with no started case; an insertion ended normally and its folder has no windows_skipped.json (the skip of item 89 (b) did not
work); `gpusched status` cannot be read 5 times; 3 designs stay NOT READY.

Files: work/round2/<batch>/autopilot/events.log (one line per event: time KIND text; KIND = INFO | STAGE | ALERT | STOP | DONE), state.json,
ALERT_<key> (one per alert, so an alert is written once), build.out, STOP (touch it: the autopilot leaves at its next tick; lanes go on).

usage: python ops/r2_autopilot.py <batch> [--tick 150] [--plan] [--assume marker,build,audit]      |      python ops/r2_autopilot.py selftest
       --plan     prints what each stage sees and would do, once; writes nothing, starts nothing (--assume: take these stages as done)
start: bash ops/r2_start.sh r2ap_<batch> 2 febio python <this file> <batch>      (tmux session + a 2-thread placeholder for the build and the ticks)
"""
import argparse, fcntl, glob, json, os, re, subprocess, sys, time

EVO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(EVO, 'ops'))
import r2_round as RR

PLAT, AL = RR.PLAT, RR.AL
MARK = 'BIOCAGE_WINDOWS_BY_RESTART'
OKLINE = 'N O R M A L   T E R M I N A T I O N'
THREADS = dict(tied=4, friction=6)
PLAN = False


def adir(b): return os.path.join(RR.bdir(b), 'autopilot')
def now(): return time.strftime('%Y-%m-%d %H:%M:%S')


def ev(b, kind, text):
    line = f'{now()} {kind} {text}'; print(line, flush=True)
    if not PLAN:
        os.makedirs(adir(b), exist_ok=True); open(os.path.join(adir(b), 'events.log'), 'a').write(line + '\n')


def alert(b, key, text, stop=False):
    f = os.path.join(adir(b), 'ALERT_' + re.sub(r'[^A-Za-z0-9_.-]', '_', key))
    if PLAN: print(f'would write ALERT {key}: {text}' + (' and STOP' if stop else '')); return
    if not os.path.exists(f): os.makedirs(adir(b), exist_ok=True); open(f, 'w').write(f'{now()} {text}\n'); ev(b, 'ALERT', f'[{key}] {text}')
    if stop: ev(b, 'STOP', f'autopilot stopped by [{key}]; lanes that run go on; start the autopilot again after the cause is dealt with (remove {os.path.relpath(f, EVO)})'); sys.exit(3)


def alerted(b, key): return os.path.exists(os.path.join(adir(b), 'ALERT_' + re.sub(r'[^A-Za-z0-9_.-]', '_', key)))
def ap_done(b, stage): return os.path.exists(os.path.join(RR.bdir(b), 'markers', f'ap_{stage}.done'))
def ap_mark(b, stage, **kw): RR.dump(dict(stage=stage, time=now(), **kw), os.path.join(RR.bdir(b), 'markers', f'ap_{stage}.done'))


def marker_values(C):
    S = json.load(open(os.path.join(PLAT, 'human_study/current_settings.json')))['classes']
    return [((S.get(f"{AL}/{C['sets'][k]}/") or {}).get('restart_env') or {}).get(MARK) for k in ('insertion', 'window')]


def marker_ok(C): v = marker_values(C); return v[0] is not None and v[0] == v[1]


def friction_case_problems(C, d):
    """what is wrong with the built friction cases of one design: no current h24 preflight, or the marker missing from the built case"""
    sys.path.insert(0, os.path.join(PLAT, 'scripts/5_compute')); import h24_preflight as H
    want = marker_values(C)[0]; bad = []
    for p in d['case_ids'].values():
        cd = os.path.join(PLAT, AL, C['sets']['insertion'], p)
        try: got = ((json.load(open(os.path.join(cd, 'case.json'))).get('params') or {}).get('restart_env') or {}).get(MARK)
        except (OSError, ValueError): bad.append(f'{p}: no readable case.json'); continue
        if got != want or got is None: bad.append(f'{p}: case.json restart_env has {MARK} = {got!r}, the class has {want!r}')
        if not glob.glob(cd + '_gpu*') and not H.valid(cd): bad.append(f'{p}: no passing, current h24 preflight')
    return bad


def reserved():
    """(threads reserved in the shared scheduler, names of its live records) or (None, set()) when the status cannot be read"""
    try: out = subprocess.run(['gpusched', 'status'], capture_output=True, text=True, timeout=120).stdout
    except Exception: return None, set()
    m = re.search(r'已保留\s*(\d+)\s*/\s*上限\s*(\d+)', out)
    return (int(m.group(1)) if m else None), {l.split()[1] for l in out.splitlines() if '存活' in l and len(l.split()) > 2 and 'pid=' in l}


def snapshot(b):
    """per design: lane states, what the driver would start, what is left for a start by hand, cases that need a decision"""
    C = RR.cfg(b); T = RR.rd(os.path.join(RR.bdir(b), 'designs.json')); rows = []
    for d in T['designs']:
        st = RR.lane_state(C, d); kind, parts = RR.lane_plan(st, RR.lane_rest(C, d, st)); g = RR.run_gaps(C, dict(designs=[d]))
        lane_of = lambda x: 'tied' if x['kind'].startswith('tied') else 'friction'
        rows.append(dict(design=d['design'], kind_of=d['kind'], case_ids=d['case_ids'], st=st, start=kind, by_hand=parts,
                         interrupted=[x for x in g if RR.GAP_STATES[x['state']] == 'decision' and st[lane_of(x)] != 'running'],
                         deck_missing=[x for x in g if RR.GAP_STATES[x['state']] == 'build']))
    return C, T, rows, [s for s in RR.sessions() if s.startswith(('r2t_', 'r2f_'))]


def skip_path_broken(C, T):
    """friction cases whose insertion ended normally and whose run folder has no windows_skipped.json: the windows inside the insertion folder ran"""
    bad = []
    for d in T['designs']:
        if d['kind'] == 'twin': continue
        for p in d['case_ids'].values():
            for r in glob.glob(os.path.join(PLAT, AL, C['sets']['insertion'], p + '_gpu*')):
                lg = os.path.join(r, 'case.log')
                if os.path.exists(lg) and OKLINE in open(lg, errors='ignore').read()[-4000:] and not os.path.exists(os.path.join(r, 'windows_skipped.json')) \
                        and (os.path.exists(os.path.join(r, 'resources.json')) or glob.glob(os.path.join(r, 'w_*', '*.log'))): bad.append(os.path.relpath(r, PLAT))
    return bad


def stage_marker(b, C, tick):
    if ap_done(b, 'marker'): return
    n = 0
    while not marker_ok(C):
        if PLAN: print(f'marker: NOT in both classes yet {marker_values(C)}: the autopilot would wait'); return
        if n % max(1, 1800 // tick) == 0: ev(b, 'INFO', f'waiting for the marker {MARK} in both round-2 friction classes (now {marker_values(C)})')
        n += 1; time.sleep(tick)
    if PLAN: print(f'marker: present in both classes {marker_values(C)}'); return
    ap_mark(b, 'marker', values=marker_values(C)); ev(b, 'STAGE', f'MARKER_PRESENT {marker_values(C)}')


def stage_build(b, C):
    if ap_done(b, 'build'): return
    T = RR.rd(os.path.join(RR.bdir(b), 'designs.json')); first = next(d for d in T['designs'] if d['kind'] != 'twin')
    if PLAN: print(f"build: would run `r2_round.py build {b}` ({len(T['designs'])} designs), check the friction cases of {first['design']} when its build marker lands, and every friction case at the end"); return
    if not RR.done(b, 'build'):
        os.makedirs(adir(b), exist_ok=True); log = open(os.path.join(adir(b), 'build.out'), 'a'); ev(b, 'INFO', f"build started ({len(T['designs'])} designs); first check on {first['design']}")
        p = subprocess.Popen([sys.executable, os.path.join(EVO, 'ops/r2_round.py'), 'build', b], cwd=EVO, stdout=log, stderr=subprocess.STDOUT,
                             env=dict(os.environ, OMP_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2', MKL_NUM_THREADS='2'))
        checked = False; m = os.path.join(RR.bdir(b), 'markers', f"build_{first['design']}.json")
        while p.poll() is None:
            time.sleep(10)
            if not checked and os.path.exists(m):
                bad = (['the runner did not report the design ready'] if not RR.rd(m).get('ready') else []) or friction_case_problems(C, first)
                if bad: p.terminate(); alert(b, 'build_first_design', f"first design {first['design']} failed its check, build stopped: {bad}", stop=True)
                checked = True; ev(b, 'STAGE', f"FIRST_DESIGN_CHECKED {first['design']} cases {list(first['case_ids'].values())}: h24 current, {MARK} in case.json; the build goes on")
        if not RR.done(b, 'build'):
            nr = [os.path.basename(f)[6:-5] for f in sorted(glob.glob(os.path.join(RR.bdir(b), 'markers', 'build_*.json'))) if not RR.rd(f).get('ready')]
            alert(b, 'build', f'build ended (exit {p.returncode}) without its marker; designs not ready: {nr}; see {os.path.relpath(os.path.join(adir(b), "build.out"), EVO)}', stop=True)
    bad = [x for d in T['designs'] if d['kind'] != 'twin' for x in friction_case_problems(C, d)]
    if bad: alert(b, 'build_cases', f'{len(bad)} friction case(s) fail the check after the build: {bad[:6]}', stop=True)
    ap_mark(b, 'build', designs=len(T['designs'])); ev(b, 'STAGE', f"BUILD_DONE {len(T['designs'])} designs; every friction case has a current h24 preflight and {MARK} in case.json")


def stage_audit(b, tick):
    f = os.path.join(RR.bdir(b), 'markers', 'audit_ok.json'); n = 0
    while not os.path.exists(f):
        if PLAN: print(f'audit: {os.path.relpath(f, EVO)} is absent: the autopilot would wait and start no lane'); return False
        if n % max(1, 3600 // tick) == 0: ev(b, 'INFO', f'waiting for {os.path.relpath(f, EVO)} (the audit result, written by the session); no lane is started before it')
        n += 1; time.sleep(tick)
    if PLAN: print('audit: result file present'); return True
    if not ap_done(b, 'audit'): ap_mark(b, 'audit', audit=RR.rd(f)); ev(b, 'STAGE', f"AUDIT_OK {RR.rd(f).get('audit_file')}")
    return True


def run_driver(b, *args):
    q = subprocess.run([sys.executable, os.path.join(EVO, 'ops/r2_round.py')] + list(args), cwd=EVO, capture_output=True, text=True)
    return q.returncode, (q.stdout + q.stderr).strip()


def stage_pump(b, C, tick):
    sf = os.path.join(adir(b), 'state.json'); st = RR.rd(sf) if os.path.exists(sf) else {}
    st.setdefault('pending', None); st.setdefault('pending_ticks', 0); st.setdefault('canary', dict(tied=None, friction=None)); st.setdefault('not_ready', {}); st.setdefault('status_fail', 0); st.setdefault('refreshed_at', 0); n = 0
    while True:
        if os.path.exists(os.path.join(adir(b), 'STOP')): ev(b, 'STOP', 'STOP file found: autopilot leaves; lanes that run go on'); sys.exit(0)
        C, T, rows, alive = snapshot(b); R, holds = reserved()
        if R is None:
            st['status_fail'] += 1
            if st['status_fail'] >= 5: alert(b, 'gpusched_status', '`gpusched status` could not be read 5 times: no start without it', stop=True)
        else: st['status_fail'] = 0
        for r in rows:      # states that need a person: written once, the other designs go on
            for k in r['by_hand']: alert(b, f"by_hand_{r['design']}_{k}", f"{r['design']} {k} lane has a case left for a start by hand (a case never started or a second-stage case was not built); `r2_round.py pump {b}` prints the command; the autopilot does not start it")
            for x in r['interrupted']: alert(b, f"interrupted_{x['case']}_{x['set']}", f"{r['design']} case {x['case']} in {x['set']}: {x['state']}, no live lane: not rerun; needs a recorded decision before the score")
            for x in r['deck_missing']: alert(b, f"deck_{x['case']}_{x['set']}", f"{r['design']} case {x['case']}: no first-stage deck in {x['set']}")
        bad = skip_path_broken(C, T)
        if bad: alert(b, 'skip_path', f'insertion ended normally and no windows_skipped.json in {bad[:3]}: the windows inside the insertion folder were not skipped (item 89 (b))', stop=True)
        for k, c in st['canary'].items():      # the first lane of a kind must show a real start before more lanes of that kind are started
            if isinstance(c, dict):
                if any(glob.glob(os.path.join(PLAT, AL, c['set'], p + '_gpu*', 'started_at*')) for p in c['ids']): st['canary'][k] = 'ok'; ev(b, 'STAGE', f"FIRST_{k.upper()}_LANE_STARTED_A_CASE {c['design']}")
                elif c['session'] not in alive and st['pending'] != c['session']: alert(b, f'first_{k}_lane', f"the first {k} lane ({c['design']}, session {c['session']}) ended and no case of it started; see {AL}/{c['set']}_r2_lanes.log", stop=True)
        wait_canary = [k for k, c in st['canary'].items() if isinstance(c, dict)]
        if st['pending']:
            if 'hold_' + st['pending'] in holds: ev(b, 'INFO', f"placeholder hold_{st['pending']} is alive"); st['pending'] = None; st['pending_ticks'] = 0
            else:
                st['pending_ticks'] += 1
                if st['pending_ticks'] >= 4: alert(b, f"placeholder_{st['pending']}", f"lane {st['pending']} was started and its placeholder hold_{st['pending']} does not show as alive in `gpusched status` after {st['pending_ticks']} ticks", stop=True)
        todo = [r for r in rows if r['start'] and not alerted(b, f"not_ready_{r['design']}")]
        if not st['pending'] and not wait_canary and R is not None and todo:
            rc, out = run_driver(b, 'pump', b); plan = RR.rd(os.path.join(RR.bdir(b), 'pump_last.json'))['plan'] if rc == 0 else []
            if rc: alert(b, 'pump_plan', f'`pump {b}` failed (exit {rc}): {out[-300:]}', stop=True)
            for r in plan:
                if str(r.get('waits', '')).startswith('not ready'):
                    c = st['not_ready'][r['design']] = st['not_ready'].get(r['design'], 0) + 1
                    if c >= 2 and time.time() - st['refreshed_at'] > 3600:      # e.g. the settings file got a new class: preflights of cases that have not started are stale
                        st['refreshed_at'] = time.time(); st['not_ready'] = {}; ev(b, 'INFO', 'a design is NOT READY twice: `refresh` (at most once an hour): ' + run_driver(b, 'refresh', b)[1][-200:]); break
                    if c >= 4: alert(b, f"not_ready_{r['design']}", f"{r['design']} {r['lane']} stays NOT READY: {r['waits'][:300]}")
            if sum(alerted(b, f"not_ready_{r['design']}") for r in rows) >= 3: alert(b, 'not_ready_many', '3 designs stay NOT READY: no more starts', stop=True)
            go = next((r for r in plan if 'gpu' in r), None)
            if go and RR.QUOTA - R >= go['threads']:
                rc, out = run_driver(b, 'pump', b, '--go', '--max', str(len(alive) + 1)); done_ = [r for r in RR.rd(os.path.join(RR.bdir(b), 'pump_last.json'))['plan'] if 'started' in r]
                if rc or (done_ and not done_[0]['started']): alert(b, 'lane_start', f"lane start failed (exit {rc}): {(done_[0].get('output') if done_ else out[-300:])}", stop=True)
                if not done_: ev(b, 'INFO', 'the driver started nothing at this tick (the state changed between the plan and the start)'); RR.dump(st, sf); n += 1; time.sleep(tick); continue
                r = done_[0]; d = next(x for x in rows if x['design'] == r['design']); ids = list(d['case_ids'].values()); set_ = C['sets']['tied_prerun' if r['lane'] == 'tied' else 'insertion']
                sess = f"r2{'t' if r['lane'] == 'tied' else 'f'}_{set_}_{ids[0]}"; st['pending'] = sess; st['pending_ticks'] = 0
                if st['canary'][r['lane']] is None: st['canary'][r['lane']] = dict(design=r['design'], session=sess, set=set_, ids=ids)
                ev(b, 'INFO', f"started {r['design']} {r['lane']} lane on GPU {r['gpu']} (session {sess}); reserved before the start {R} of {RR.QUOTA}")
            elif go and n % max(1, 1800 // tick) == 0: ev(b, 'INFO', f"{go['design']} {go['lane']} waits: {RR.QUOTA - R} threads free in the shared scheduler, the lane needs {go['threads']}")
        RR.dump(st, sf)
        left = [r for r in rows if r['start']]; blocked = [r for r in left if alerted(b, f"not_ready_{r['design']}")]
        if not alive and not st['pending'] and len(left) == len(blocked):
            g = RR.run_gaps(C, T); RR.dump(dict(time=now(), gaps=g, alerts=sorted(os.path.basename(f)[6:] for f in glob.glob(os.path.join(adir(b), 'ALERT_*')))), os.path.join(adir(b), 'final_gaps.json'))
            ap_mark(b, 'pump', gaps=len(g)); ev(b, 'DONE', f"every lane of batch {b} has ended; cases with no run to an end: {len(g)}; alerts: {len(glob.glob(os.path.join(adir(b), 'ALERT_*')))}; next = the read stage of the session (set-list lines, chain, read, score, check)"); return
        if n % max(1, 3600 // tick) == 0:
            cnt = lambda k, v: sum(1 for r in rows if r['st'][k] == v)
            ev(b, 'INFO', f"tick: lanes alive {len(alive)}; tied todo/ended {cnt('tied', 'todo')}/{cnt('tied', 'ended')}; friction todo/ended {cnt('friction', 'todo')}/{cnt('friction', 'ended')}; reserved {R}")
        n += 1; time.sleep(tick)


def show_plan(b, C, assume):
    print(f'PLAN for batch {b} (nothing is written or started); stages taken as done: {sorted(assume) or "none"}')
    if 'marker' not in assume: stage_marker(b, C, 1)
    if 'build' not in assume: stage_build(b, C)
    if 'audit' not in assume: stage_audit(b, 1)
    R, holds = reserved(); print(f'scheduler: {R} of {RR.QUOTA} threads reserved; live records {sorted(holds)}')
    if not RR.done(b, 'build'): print('pump: the batch has no build marker yet: the table below shows the state without decks')
    C, T, rows, alive = snapshot(b); print(f'lanes alive: {alive}')
    for r in rows: print(f"  {r['design']:6s} tied {r['st']['tied']:8s} friction {r['st']['friction']:8s} driver would start: {r['start'] or '-':8s} by hand: {r['by_hand'] or '-'} interrupted: {len(r['interrupted'])}")
    print('skip path:', skip_path_broken(C, T) or 'no insertion that ended normally without windows_skipped.json')
    rc, out = run_driver(b, 'pump', b); go = next((r for r in RR.rd(os.path.join(RR.bdir(b), 'pump_last.json'))['plan'] if 'gpu' in r), None) if rc == 0 else None
    print('next start: ' + (f"{go['design']} {go['lane']} on GPU {go['gpu']} ({go['threads']} threads) " + ('NOW' if R is not None and RR.QUOTA - R >= go['threads'] else 'waits for threads') if go else 'none startable (' + out.splitlines()[-1][:160] + ')'))


def selftest():
    """the tick loop on stand-ins: no settings file, no scheduler, no driver, no lane. Each scenario is a list of ticks
    (rows of snapshot, live lane sessions, reserved threads, live scheduler records, plan rows of the driver); time.sleep moves to the next tick."""
    import tempfile, shutil
    global snapshot, reserved, run_driver, skip_path_broken
    keep = (snapshot, reserved, run_driver, skip_path_broken, RR.bdir, time.sleep); c = {}
    row = lambda d, tied, fr, start=None, by_hand=(), interrupted=(): dict(design=d, kind_of='design', case_ids={'0.8': 'p9' + d[-2:]}, st=dict(tied=tied, friction=fr), start=start, by_hand=list(by_hand), interrupted=list(interrupted), deck_missing=[])
    C = dict(sets=dict(tied_prerun='tp', tied_split='ts', insertion='ins', window='win'))
    def play(ticks, broken=()):
        global snapshot, reserved, run_driver, skip_path_broken
        tmp = tempfile.mkdtemp(prefix='r2ap_'); i = [0]; calls = []
        class End(Exception): pass
        def nxt(_):
            i[0] += 1
            if i[0] >= len(ticks): raise End()
        cur = lambda: ticks[i[0]]
        def drv(b, *a):
            calls.append((i[0],) + a[2:] if a[0] == 'pump' else (i[0], a[0]))
            if a[0] == 'pump':
                plan = [dict(r) for r in cur()[4]]
                if '--go' in a:
                    for r in plan:
                        if 'gpu' in r: r['started'] = r.pop('start_ok', True); r['output'] = ['stand-in']; break
                RR.dump(dict(plan=plan), os.path.join(tmp, 'pump_last.json'))
            return 0, 'stand-in'
        RR.bdir = lambda b: tmp; time.sleep = nxt; run_driver = drv; skip_path_broken = lambda C, T: list(broken) if i[0] >= 1 else []
        snapshot = lambda b: (C, dict(designs=[]), cur()[0], cur()[1]); reserved = lambda: (cur()[2], set(cur()[3]))
        try: stage_pump('t', C, 150); end = 'returned'
        except End: end = 'ticks used up'
        except SystemExit as e: end = f'exit {e.code}'
        finally: snapshot, reserved, run_driver, skip_path_broken, RR.bdir, time.sleep = keep
        lf = os.path.join(tmp, 'autopilot', 'events.log'); log = open(lf).read() if os.path.exists(lf) else ''
        al = sorted(os.path.basename(f)[6:] for f in glob.glob(os.path.join(tmp, 'autopilot', 'ALERT_*'))); shutil.rmtree(tmp, ignore_errors=True)
        return dict(end=end, starts=[x for x in calls if '--go' in x], alerts=al, log=log)
    t = lambda d, lane='tied', th=4: dict(design=d, lane=lane, threads=th, gpu=3)
    A, B = row('A-01', 'todo', 'todo', 'tied'), row('B-01', 'todo', 'todo', 'tied')
    Ar = row('A-01', 'running', 'todo'); Ae = row('A-01', 'ended', 'ended'); Be = row('B-01', 'ended', 'ended')
    # 1 one lane per tick; the second start waits for the placeholder of the first AND for a started case of the first lane (no started_at exists here, so it never comes)
    r = play([([A, B], [], 16, [], [t('A-01'), t('B-01')]), ([Ar, B], ['r2t_tp_p901'], 20, [], [t('B-01')]), ([Ar, B], ['r2t_tp_p901'], 20, ['hold_r2t_tp_p901'], [t('B-01')]), ([Ar, B], ['r2t_tp_p901'], 20, ['hold_r2t_tp_p901'], [t('B-01')])])
    c['one_start_then_it_waits_for_the_placeholder_and_for_a_started_case_of_the_first_lane'] = len(r['starts']) == 1 and r['starts'][0][0] == 0 and r['end'] == 'ticks used up' and 'placeholder hold_r2t_tp_p901 is alive' in r['log']
    # 2 the placeholder never shows: stop
    r = play([([A], [], 16, [], [t('A-01')])] + [([Ar], ['r2t_tp_p901'], 16, [], [])] * 6)
    c['a_lane_without_a_live_placeholder_stops_the_autopilot'] = r['end'] == 'exit 3' and r['alerts'] == ['placeholder_r2t_tp_p901'] and len(r['starts']) == 1
    # 3 not enough free threads in the shared scheduler: no start
    r = play([([A], [], 30, [], [t('A-01')])] * 3)
    c['no_start_when_the_reserved_threads_leave_too_few'] = r['starts'] == [] and r['end'] == 'ticks used up'
    # 4 the scheduler status cannot be read: no start, stop after 5 times
    r = play([([A], [], None, [], [t('A-01')])] * 7)
    c['no_start_without_the_scheduler_status_and_a_stop_after_five_times'] = r['starts'] == [] and r['end'] == 'exit 3' and r['alerts'] == ['gpusched_status']
    # 5 the first lane ends and no case of it started: stop
    r = play([([A], [], 16, [], [t('A-01')]), ([Ar], ['r2t_tp_p901'], 20, ['hold_r2t_tp_p901'], []), ([row('A-01', 'todo', 'todo', 'tied')], [], 16, [], [t('A-01')])])
    c['the_first_lane_that_ends_with_no_started_case_stops_the_autopilot'] = r['end'] == 'exit 3' and r['alerts'] == ['first_tied_lane'] and len(r['starts']) == 1
    # 6 a lane for a start by hand and an interrupted case: one alert each, written once, and the autopilot goes on to the end
    H = row('B-01', 'ended', 'ended', None, by_hand=['tied'], interrupted=[dict(case='p902', set='win', state='window without end record (running or interrupted)')])
    r = play([([Ae, H], [], 16, [], [])] * 2)
    c['by_hand_and_interrupted_are_alerts_that_do_not_stop_and_the_end_is_written'] = r['end'] == 'returned' and r['alerts'] == ['by_hand_B-01_tied', 'interrupted_p902_win'] and r['starts'] == [] and ' DONE ' in r['log']
    # 7 the skip of the windows inside the insertion folder did not work: stop
    r = play([([Ae, Ar], ['r2t_tp_p901'], 16, [], [])] * 3, broken=['ins/p901_gpu3'])
    c['an_insertion_whose_inside_windows_were_not_skipped_stops_the_autopilot'] = r['end'] == 'exit 3' and r['alerts'] == ['skip_path']
    # 8 a failed lane start: stop
    r = play([([A], [], 16, [], [dict(t('A-01'), start_ok=False)])] * 2)
    c['a_failed_lane_start_stops_the_autopilot'] = r['end'] == 'exit 3' and r['alerts'] == ['lane_start']
    # 9 a design that stays NOT READY: refresh once, then an alert for that design; the end is reached without it
    nr = [dict(design='A-01', lane='tied', threads=4, waits='not ready: p901: no passing, current h24 preflight')]
    r = play([([A, Be], [], 16, [], nr)] * 8)
    c['a_design_that_stays_not_ready_gets_a_refresh_then_an_alert_and_does_not_block_the_end'] = 'not_ready_A-01' in r['alerts'] and r['log'].count('`refresh`') == 1 and r['end'] == 'returned' and r['starts'] == []
    out = dict(written=now(), checks=c, passed=all(c.values()), note='stand-ins for the settings, the scheduler, the driver and the lanes; nothing is started')
    RR.dump(out, os.path.join(EVO, 'results/round2/autopilot_selftest.json')); return out


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'selftest': r_ = selftest(); print(json.dumps(r_, indent=1)); sys.exit(0 if r_['passed'] else 1)
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0]); ap.add_argument('batch'); ap.add_argument('--tick', type=int, default=150); ap.add_argument('--plan', action='store_true'); ap.add_argument('--assume', default='')
    a = ap.parse_args(); b = a.batch; C = RR.cfg(b); RR.no_test(C, 'autopilot'); RR.need(b, 'designs')
    if a.plan: PLAN = True; show_plan(b, C, set(x for x in a.assume.split(',') if x)); sys.exit(0)
    os.makedirs(adir(b), exist_ok=True); lock = open(os.path.join(adir(b), 'lock'), 'w')
    try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError: sys.exit('another autopilot of this batch is running')
    ev(b, 'INFO', f'autopilot started for batch {b} (tick {a.tick} s)')
    stage_marker(b, C, a.tick); stage_build(b, C); stage_audit(b, a.tick)
    if ap_done(b, 'pump'): ev(b, 'INFO', 'the pump stage finished before; nothing to do'); sys.exit(0)
    stage_pump(b, C, a.tick)
