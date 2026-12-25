#!/usr/bin/env python
"""Round 2: the retarget passes of the tied screening, without a session (platform pending item 43 U4, PI 2026-12-11: every new design gets the
tied screening of the first round, with retarget passes as physio_rot_split3 / split4).

Why: the first pass of the second stage (set `tied_split` of the batch) drives a window to the rotation its first stage reached, or, when the
first stage stopped before that window, to the first-round fallback amplitude. A window whose driving moment stayed below the target moment is
then only a lower bound. The first round ran such a case again with a larger amplitude (platform h28 rot_retarget: tangent of the moment-rotation
curve at the last ramp point x 1.15). This program does the same for a batch, by the platform runner's own rule (tied_amplitudes):
  pass b   set <tied_split>_b, amplitudes from the runs in <tied_split>      cases: every case with at least one window short of the target
  pass c   set <tied_split>_c, amplitudes from the runs in <tied_split>_b    cases: the cases that ran in pass b and are still short
There is no pass after c (the first round had two retarget passes). A case with no window short of the target is not run again.

Per pass, with a done-marker each (markers/rt_<stage>_<pass>.done; a stopped program can be started again and repeats no finished stage):
  need    which cases and windows; written to retarget/need_<pass>.json
  build   platform runner `build-tied --stage tied_split --prev <set before>` once per design that has a case in the list; then a check of every
          listed case: passing, current launch preflight, and the built amplitudes equal the list
  run     one lane per design (ops/r2_lane.sh tied ... with the retarget set: the lane finds the first stage ended and the decks built, so it only
          runs the listed cases, one start per case), started through ops/r2_start.sh (tmux session r2t<pass>_<first case>_gpu<N> + placeholder
          in the shared scheduler). One start per tick, only when: no earlier start still waits for its placeholder, 32 - reserved threads >= 4,
          a card with no process and no owner (rule of ops/r2_round.py gpu_pick), and the first lane of the pass has a started case.
It never starts a case twice. A lane that ended with a listed case NOT STARTED (refused before the solver) is started again, at most 3 starts
per design; then an ALERT. A started case with no end record and no live lane = interrupted: ALERT, not run again.
ALERT and STOP (exit 3): a build fails, a built case is not as listed, a lane whose placeholder the shared scheduler does not know (neither alive nor queued) after 4 ticks, a lane start fails, the
first lane of a pass ends with no started case, the scheduler status cannot be read 5 times.

Files: work/round2/<batch>/retarget/events.log (`time KIND text`, KIND = INFO | STAGE | ALERT | STOP | DONE), state.json, need_<pass>.json,
build_<pass>.out, final.json (windows still short after the last pass: they stay lower bounds), STOP (touch it: the program leaves at the next tick).
Not in it: any read-out, the verdict chain, the score. It writes nothing outside the batch folder and the two retarget sets.

usage: python ops/r2_retarget.py <batch> [--tick 150] [--plan]      |      python ops/r2_retarget.py selftest
       start: bash ops/r2_start.sh r2rt_<batch> 2 febio "cd <this repository> && python ops/r2_retarget.py <batch> >> work/round2/<batch>/retarget_stdout.log 2>&1"
       --plan   prints the list of pass b and what a tick would do, once; writes nothing, builds nothing, starts nothing"""
import argparse, fcntl, glob, importlib.util, json, os, re, subprocess, sys, time

EVO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(EVO, 'ops'))
import r2_round as RR

PLAT, AL = RR.PLAT, RR.AL
H63 = os.path.join(PLAT, 'scripts/5_compute/h63_new_design_runner.py')
THREADS = 4; MAX_STARTS = 3; QUEUED_NOTE = 24; PLAN = False      # QUEUED_NOTE: ticks a placeholder may sit in the queue of the shared scheduler before one alert line is written (no stop)
_mods = {}


def rdir(b): return os.path.join(RR.bdir(b), 'retarget')
def now(): return time.strftime('%Y-%m-%d %H:%M:%S')
def key(k): return re.sub(r'[^A-Za-z0-9_.-]', '_', k)


def ev(b, kind, text):
    line = f'{now()} {kind} {text}'; print(line, flush=True)
    if not PLAN: os.makedirs(rdir(b), exist_ok=True); open(os.path.join(rdir(b), 'events.log'), 'a').write(line + '\n')


def alert(b, k, text, stop=False):
    f = os.path.join(rdir(b), 'ALERT_' + key(k))
    if PLAN: print(f'would write ALERT {k}: {text}' + (' and STOP' if stop else '')); return
    if not os.path.exists(f): os.makedirs(rdir(b), exist_ok=True); open(f, 'w').write(f'{now()} {text}\n'); ev(b, 'ALERT', f'[{k}] {text}')
    if stop: ev(b, 'STOP', f'stopped by [{k}]; lanes that run go on; start again after the cause is dealt with (remove {os.path.relpath(f, EVO)})'); sys.exit(3)


def done(b, stage): return os.path.exists(os.path.join(RR.bdir(b), 'markers', f'rt_{stage}.done'))
def mark(b, stage, **kw): RR.dump(dict(stage=stage, time=now(), **kw), os.path.join(RR.bdir(b), 'markers', f'rt_{stage}.done'))
def sets(C, pas): s = C['sets']['tied_split']; return (s + '_b', s) if pas == 'b' else (s + '_c', s + '_b')        # (set of the pass, set before)


def runner():
    """the platform's new-design runner and its amplitude module, loaded once (the runner parses no argument at import)"""
    if not _mods:
        sys.path.insert(0, os.path.join(PLAT, 'scripts/5_compute')); argv = sys.argv; sys.argv = [H63]
        try:
            sp = importlib.util.spec_from_file_location('_h63_runner', H63); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); _mods['h63'] = m; _mods['h28'] = m.load_h28()
        finally: sys.argv = argv
    return _mods['h63'], _mods['h28']


def ended_run(root, st, p):
    """the run folder of case p in set st that was started and has an end record, or None"""
    return next((r for r in sorted(glob.glob(os.path.join(root, st, p + '_gpu*'))) if glob.glob(os.path.join(r, 'started_at*')) and os.path.exists(os.path.join(r, 'resources.json'))), None)


def run_amp(root, st, p):
    r = ended_run(root, st, p); f = os.path.join(r, 'physio_schedule.json') if r else ''
    return json.load(open(f))['rot_rad'] if r and os.path.exists(f) else None


def changed(new, old, tol=1e-9): return {w: [old.get(w), new[w]] for w in new if old.get(w) is None or abs(new[w] - old[w]) > tol}


def need_table(b, pas, amp=None, root=None):
    """one row per tied case: the windows whose amplitude the retarget rule changes against the run in the set before (empty = no run in this pass)"""
    C = RR.cfg(b); T = RR.rd(os.path.join(RR.bdir(b), 'designs.json')); st, prev = sets(C, pas); root = root or os.path.join(PLAT, AL); rows = []
    if amp is None:
        h63, h28 = runner(); amp = lambda p: h63.tied_amplitudes(h28, p, C['sets']['tied_prerun'], prev)[0]
    for d in T['designs']:
        for h, p in d['case_ids'].items():
            old = run_amp(root, prev, p); row = dict(design=d['design'], design_file=d.get('design_file'), height=h, case=p)
            if old is None: rows.append(dict(row, need={}, why=f'no ended run in {prev}: not in this pass')); continue
            new = amp(p)
            if new is None: rows.append(dict(row, need={}, why='the amplitude rule gave nothing (no first-stage output)')); continue
            rows.append(dict(row, need=changed(new, old), amplitudes=new))
    return dict(batch=b, retarget_pass=pas, set=st, set_before=prev, time=now(), rows=rows, rule='platform h28 rot_retarget through the new-design runner tied_amplitudes; a window is listed when its amplitude differs from the run in the set before')


def lanes_of(N):
    """[(design, design file, [listed case ids])] in the order of the table"""
    out = {}
    for r in N['rows']:
        if r['need']: out.setdefault(r['design'], dict(file=r['design_file'], ids=[]))['ids'].append(r['case'])
    return [(d, v['file'], v['ids']) for d, v in out.items()]


def case_state(root, st, p):
    runs = sorted(glob.glob(os.path.join(root, st, p + '_gpu*')))
    if not any(glob.glob(os.path.join(r, 'started_at*')) for r in runs): return 'todo'
    return 'ended' if any(os.path.exists(os.path.join(r, 'resources.json')) for r in runs) else 'running'


def status_names(out):
    """names in the status text of the shared scheduler: (records alive in its running list, records still in its queue)"""
    alive = {l.split()[1] for l in out.splitlines() if '存活' in l and len(l.split()) > 2 and 'pid=' in l}; queued = set(); inq = False
    for l in out.splitlines():
        if l.startswith('==='): inq = '佇列' in l; continue
        if inq and 'thr=' in l and len(l.split()) > 2: queued.add(l.split()[1])
    return alive, queued


def reserved():
    try: out = subprocess.run(['gpusched', 'status'], capture_output=True, text=True, timeout=120).stdout
    except Exception: return None, set(), set()
    m = re.search(r'已保留\s*(\d+)\s*/\s*上限\s*(\d+)', out)
    return ((int(m.group(1)) if m else None),) + status_names(out)


def pending_step(pend, ticks, alive, queued, sess):
    """what a tick does about a lane start whose placeholder was not yet seen alive -> (action, ticks, text); action = clear | queued | unknown | alert.
    A placeholder that is still in the scheduler's QUEUE waits for its turn there: it is registered, not lost, and does not count toward the alert
    (2026-12-25 18:33: the scheduler's memory margin was below zero and it started the placeholder of r2tb_p156_gpu5 after 12 minutes; the rule of that day
    counted those ticks and stopped the program 2 minutes before the placeholder came alive). Only ticks in which the scheduler does not know the
    placeholder at all (neither alive nor queued) count. While a start waits, the tick makes no new start."""
    if 'hold_' + pend in alive: return 'clear', 0, f'placeholder hold_{pend} is alive'
    if pend not in sess: return 'clear', 0, f'lane {pend} has already ended'
    if 'hold_' + pend in queued: return 'queued', ticks, f'placeholder hold_{pend} is still queued in the shared scheduler; no new lane start until it is alive'
    ticks += 1
    return ('alert' if ticks >= 4 else 'unknown'), ticks, f'lane {pend} runs and the shared scheduler knows no placeholder hold_{pend} (neither alive nor queued) after {ticks} ticks'


def stage_need(b, pas):
    f = os.path.join(rdir(b), f'need_{pas}.json')
    if done(b, f'need_{pas}') and os.path.exists(f): return RR.rd(f)
    N = need_table(b, pas); L = lanes_of(N)
    if PLAN:
        for r in N['rows']: print(f"{r['design']:6} {r['height']:4} {r['case']}  " + (', '.join(f'{w} {o:.5f}->{n:.5f}' for w, (o, n) in r['need'].items()) or r.get('why', 'no window short of the target')))
        print(f"pass {pas}: {sum(bool(r['need']) for r in N['rows'])} of {len(N['rows'])} cases, {len(L)} lanes, set {N['set']} from {N['set_before']}"); return N
    RR.dump(N, f); mark(b, f'need_{pas}', cases=sum(bool(r['need']) for r in N['rows']), lanes=len(L))
    ev(b, 'STAGE', f"NEED_{pas.upper()} {sum(bool(r['need']) for r in N['rows'])} of {len(N['rows'])} cases have a window short of the target ({len(L)} designs); set {N['set']} from {N['set_before']}"); return N


def stage_build(b, pas, N):
    if done(b, f'build_{pas}'): return
    C = RR.cfg(b); st, prev = N['set'], N['set_before']; root = os.path.join(PLAT, AL); L = lanes_of(N)
    if PLAN: print(f'build {pas}: would run build-tied --set {st} --prev {prev} for {len(L)} designs and check {sum(len(i) for _, _, i in L)} cases'); return
    log = open(os.path.join(rdir(b), f'build_{pas}.out'), 'a')
    for dsg, f, ids in L:
        if all(os.path.exists(os.path.join(root, st, p, 'case.feb')) for p in ids): continue
        q = subprocess.run([sys.executable, H63, 'build-tied', f, '--set', st, '--stage', 'tied_split', '--prerun', C['sets']['tied_prerun'], '--prev', prev], cwd=PLAT, stdout=log, stderr=subprocess.STDOUT); log.flush()
        if q.returncode: alert(b, f'build_{pas}_{dsg}', f'build-tied of {dsg} in {st} ended with exit {q.returncode}; see retarget/build_{pas}.out', stop=True)
        ev(b, 'INFO', f'built {dsg} in {st} ({" ".join(ids)} listed)')
    sys.path.insert(0, os.path.join(PLAT, 'scripts/5_compute')); import h24_preflight as H
    bad = []
    for r in N['rows']:
        if not r['need']: continue
        cd = os.path.join(root, st, r['case']); pf = os.path.join(root, st, r['case'] + '_params.json')
        got = json.load(open(pf)).get('physio_rot_rad') if os.path.exists(pf) else None
        if not got or changed(r['amplitudes'], got, 1e-12): bad.append(f"{r['case']}: built amplitudes differ from the list")
        if case_state(root, st, r['case']) == 'todo' and not H.valid(cd): bad.append(f"{r['case']}: no passing, current launch preflight")
    if bad: alert(b, f'built_{pas}', '; '.join(bad)[:600], stop=True)
    mark(b, f'build_{pas}', designs=len(L)); ev(b, 'STAGE', f"BUILD_{pas.upper()}_DONE {len(L)} designs, {sum(len(i) for _, _, i in L)} cases: preflight current, amplitudes as listed")


def tick_once(b, pas, N, S, go=True):
    """one tick of the run stage; returns True when the pass has nothing left to start and no lane alive"""
    C = RR.cfg(b); st = N['set']; root = os.path.join(PLAT, AL); pre = f'r2t{pas}_'
    res, names, queued = reserved(); sess = RR.sessions()
    if res is None:
        S['status_fail'] = S.get('status_fail', 0) + 1
        if S['status_fail'] >= 5: alert(b, 'status', 'the scheduler status could not be read 5 times', stop=True)
        return False
    S['status_fail'] = 0; cand = []; alive = 0
    for dsg, f, ids in lanes_of(N):
        live = [s for s in sess if s.startswith(f'{pre}{ids[0]}_gpu')]; cs = {p: case_state(root, st, p) for p in ids}
        if live:
            alive += 1
            if S.get('canary') == dsg and any(v != 'todo' for v in cs.values()): S['canary'] = 'ok'; ev(b, 'STAGE', f'FIRST_LANE_{pas.upper()}_STARTED_A_CASE {dsg}')
            continue
        if S.get('canary') == dsg:
            if any(v != 'todo' for v in cs.values()): S['canary'] = 'ok'
            elif S.get('starts', {}).get(dsg): alert(b, f'canary_{pas}', f'the first lane of pass {pas} ({dsg}) ended with no started case; see the lane log', stop=True)
        for p, v in cs.items():
            if v == 'running': alert(b, f'interrupted_{st}_{p}', f'{st}/{p} was started, has no end record and its lane is gone: interrupted, not run again; it needs a recorded decision')
        todo = [p for p, v in cs.items() if v == 'todo']
        if todo and S.get('starts', {}).get(dsg, 0) >= MAX_STARTS: alert(b, f'byhand_{pas}_{dsg}', f'{dsg}: {" ".join(todo)} not started after {MAX_STARTS} lane starts; read the lane log before a start by hand')
        elif todo: cand.append((dsg, f, ids[0], todo))
    pend = S.get('pending')
    if pend:
        act, S['pending_ticks'], text = pending_step(pend, S.get('pending_ticks', 0), names, queued, sess)
        if act == 'clear': ev(b, 'INFO', text); S['pending'] = None; S['queued_ticks'] = 0
        else:
            if act == 'alert': alert(b, f'placeholder_{pend}', text, stop=True)
            S['queued_ticks'] = S.get('queued_ticks', 0) + 1 if act == 'queued' else S.get('queued_ticks', 0)
            if act == 'queued' and S['queued_ticks'] == 2: ev(b, 'INFO', text)
            if act == 'queued' and S['queued_ticks'] == QUEUED_NOTE: alert(b, f'placeholder_queued_{pend}', f'placeholder hold_{pend} is queued in the shared scheduler for {QUEUED_NOTE} ticks: the lane goes on, no new lane starts; look at the memory margin of the scheduler')
            return False
    if not cand: return alive == 0
    if S.get('canary') not in (None, 'ok'): return False                     # the first lane of the pass has not started a case yet
    if 32 - res < THREADS: return False
    g = RR.gpu_pick()
    if g is None: return False
    dsg, f, first, todo = cand[0]; name = f'{pre}{first}_gpu{g}'
    cmd = ['bash', os.path.join(EVO, 'ops/r2_start.sh'), name, str(THREADS), 'febio', 'bash', os.path.join(EVO, 'ops/r2_lane.sh'), 'tied', str(g), C['sets']['tied_prerun'], st, f] + todo
    if not go: print(f'would start {dsg} ({" ".join(todo)}) on GPU {g}: {" ".join(cmd)}'); return False
    q = subprocess.run(cmd, cwd=PLAT, capture_output=True, text=True)
    if q.returncode: alert(b, f'start_{name}', f'the start of {name} failed: {(q.stdout + q.stderr).strip()[-300:]}', stop=True)
    S.setdefault('starts', {})[dsg] = S.get('starts', {}).get(dsg, 0) + 1; S['pending'] = name; S['pending_ticks'] = 0
    if S.get('canary') is None: S['canary'] = dsg
    ev(b, 'INFO', f'started {dsg} pass {pas} ({" ".join(todo)}) on GPU {g} (session {name}); reserved before the start {res} of 32'); return False


def stage_run(b, pas, N, tick):
    if done(b, f'run_{pas}'): return
    sf = os.path.join(rdir(b), 'state.json'); S = RR.rd(sf) if os.path.exists(sf) else {}
    if S.get('pass') != pas: S = dict(S, **{'pass': pas, 'canary': None, 'pending': None, 'pending_ticks': 0})
    if PLAN: tick_once(b, pas, N, S, go=False); return
    n = 0
    while True:
        if os.path.exists(os.path.join(rdir(b), 'STOP')): ev(b, 'STOP', 'STOP file found; lanes that run go on'); sys.exit(0)
        fin = tick_once(b, pas, N, S); RR.dump(S, sf)
        if fin: break
        if n % max(1, 3600 // tick) == 0:
            root = os.path.join(PLAT, AL); cs = [case_state(root, N['set'], p) for _, _, ids in lanes_of(N) for p in ids]
            ev(b, 'INFO', f"tick: pass {pas} cases todo/running/ended {cs.count('todo')}/{cs.count('running')}/{cs.count('ended')}")
        n += 1; time.sleep(tick)
    root = os.path.join(PLAT, AL); cs = {p: case_state(root, N['set'], p) for _, _, ids in lanes_of(N) for p in ids}
    mark(b, f'run_{pas}', cases=cs); ev(b, 'STAGE', f"RUN_{pas.upper()}_DONE {sum(v == 'ended' for v in cs.values())} of {len(cs)} listed cases have an end record")


def main(b, tick):
    C = RR.cfg(b)
    if C.get('test'): sys.exit('a test batch has no runs')
    if not PLAN:
        os.makedirs(rdir(b), exist_ok=True); lock = open(os.path.join(rdir(b), 'lock'), 'w')
        try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError: sys.exit('another r2_retarget.py holds the lock of this batch')
        ev(b, 'INFO', f'retarget passes started for batch {b} (tick {tick} s)')
    for pas in ('b', 'c'):
        N = stage_need(b, pas)
        if not lanes_of(N):
            if not PLAN: ev(b, 'INFO', f'pass {pas}: no case has a window short of the target')
            break
        stage_build(b, pas, N); stage_run(b, pas, N, tick)
        if PLAN: return
    if PLAN: return
    last = 'c' if done(b, 'run_c') else ('b' if done(b, 'run_b') else None); left = []
    if last:
        h63, h28 = runner(); st = sets(C, last)[0]; root = os.path.join(PLAT, AL)
        for d in RR.rd(os.path.join(RR.bdir(b), 'designs.json'))['designs']:
            for h, p in d['case_ids'].items():
                old = run_amp(root, st, p)
                if old is None: continue
                new = h63.tied_amplitudes(h28, p, C['sets']['tied_prerun'], st)[0]; ch = changed(new, old) if new else {}
                if ch: left.append(dict(design=d['design'], height=h, case=p, windows=sorted(ch)))
    RR.dump(dict(time=now(), last_pass=last, still_short=left, note='windows still short of the target after the last pass stay lower bounds (the first round had two retarget passes)'), os.path.join(rdir(b), 'final.json'))
    ev(b, 'DONE', f'retarget passes of batch {b} ended (last pass {last}); cases with a window still short: {len(left)}; next = the read stage of the session')


def selftest():
    import tempfile
    tmp = tempfile.mkdtemp(); R = os.path.join(tmp, 'al'); out = []
    def mk(rel, text=''):
        f = os.path.join(R, rel); os.makedirs(os.path.dirname(f), exist_ok=True); open(f, 'w').write(text)
    def run(st, p, amp=None, start=True, end=True):
        mk(f'{st}/{p}/case.feb')
        if start: mk(f'{st}/{p}_gpu3/started_at')
        if start and end: mk(f'{st}/{p}_gpu3/resources.json')
        if amp: mk(f'{st}/{p}_gpu3/physio_schedule.json', json.dumps(dict(rot_rad=amp)))
    A = dict(flexion=0.06, extension=0.05)
    run('ts', 'p901', A); run('ts', 'p902', A); run('ts', 'p903', A, end=False); mk('ts/p904/case.feb'); run('ts_b', 'p901', dict(A, extension=0.07)); run('ts_b', 'p905', A, start=False)
    out.append(('an ended run gives its amplitudes; a run without end record or without start gives none',
                run_amp(R, 'ts', 'p901') == A and run_amp(R, 'ts', 'p903') is None and run_amp(R, 'ts', 'p904') is None))
    out.append(('changed lists only the windows whose amplitude differs', changed(dict(A, extension=0.07), A) == {'extension': [0.05, 0.07]} and changed(A, A) == {}))
    out.append(('case states: todo, running, ended', [case_state(R, 'ts', p) for p in ('p904', 'p903', 'p901')] == ['todo', 'running', 'ended'] and case_state(R, 'ts_b', 'p905') == 'todo'))
    b = 'selftest_rt'; bd = RR.bdir(b); keep = RR.bdir; RR.bdir = lambda x: os.path.join(tmp, 'batch')
    try:
        os.makedirs(RR.bdir(b)); json.dump(dict(sets=dict(tied_split='ts', tied_prerun='tp')), open(os.path.join(RR.bdir(b), 'config.json'), 'w'))
        json.dump(dict(designs=[dict(design='X', design_file='x.json', case_ids={'0.8': 'p901', '0.5': 'p902'}), dict(design='Y', design_file='y.json', case_ids={'0.8': 'p903', '0.5': 'p904'})]), open(os.path.join(RR.bdir(b), 'designs.json'), 'w'))
        new = dict(p901=dict(A, extension=0.07), p902=dict(A))
        Nb = need_table(b, 'b', amp=lambda p: new.get(p), root=R)
        out.append(('pass b: the case with a changed window is listed, the unchanged case and the cases with no ended run are not',
                    [(r['case'], sorted(r['need'])) for r in Nb['rows']] == [('p901', ['extension']), ('p902', []), ('p903', []), ('p904', [])] and lanes_of(Nb) == [('X', 'x.json', ['p901'])] and Nb['set'] == 'ts_b'))
        Nc = need_table(b, 'c', amp=lambda p: dict(A, extension=0.09) if p == 'p901' else dict(A), root=R)
        out.append(('pass c: only a case that ran in pass b can be listed, compared with its pass-b amplitudes',
                    [(r['case'], r['need']) for r in Nc['rows'] if r['need']] == [('p901', {'extension': [0.07, 0.09]})] and Nc['set'] == 'ts_c' and Nc['set_before'] == 'ts_b'))
        Nc2 = need_table(b, 'c', amp=lambda p: dict(A, extension=0.07), root=R)
        out.append(('pass c: a case whose pass-b run reached the target everywhere is not listed', lanes_of(Nc2) == []))
    finally: RR.bdir = keep
    txt = ('=== 佇列 2 項 ===\n  biocage        hold_r2tb_p901_gpu5 cpu thr=6   vram=0      ram=64     bash x\n  other          job_a              gpu thr=4   vram=1      ram=8      y\n\n'
           '=== 執行中 1 項（依 PID 實查）===\n  biocage        hold_r2tb_p902_gpu3 pid=11  cpu gpu=None 存活  已跑 1.0 分\n\n=== 資源（全帳號）===\n  CPU：已保留 6 / 上限 32 執行緒\n')
    al, qu = status_names(txt)
    out.append(('scheduler status text: alive and queued records are told apart', al == {'hold_r2tb_p902_gpu3'} and qu == {'hold_r2tb_p901_gpu5', 'job_a'}))
    ps = lambda pend, ticks, sess=('r2tb_p901_gpu5', 'r2tb_p902_gpu3', 'r2tb_p903_gpu1'): pending_step(pend, ticks, al, qu, set(sess))[:2]
    out.append(('a placeholder that is alive, or a lane that has ended, clears the wait', ps('r2tb_p902_gpu3', 2) == ('clear', 0) and ps('r2tb_p904_gpu4', 3) == ('clear', 0)))
    out.append(('a placeholder still queued in the scheduler is waited for and never counts toward the alert (the case of 2026-12-25 18:43)', ps('r2tb_p901_gpu5', 3) == ('queued', 3) and ps('r2tb_p901_gpu5', 40) == ('queued', 40)))
    out.append(('a placeholder the scheduler does not know stops the program at the fourth tick, not before', ps('r2tb_p903_gpu1', 2) == ('unknown', 3) and ps('r2tb_p903_gpu1', 3) == ('alert', 4)))
    for t, ok in out: print(('PASS ' if ok else 'FAIL ') + t)
    RR.dump(dict(time=now(), checks=[dict(check=t, passed=bool(ok)) for t, ok in out], passed=all(ok for _, ok in out), level='stand-in folders only; no build, no lane, no scheduler'), os.path.join(EVO, 'results/round2/retarget_selftest.json'))
    return 0 if all(ok for _, ok in out) else 1


if __name__ == '__main__':
    if sys.argv[1:2] == ['selftest']: sys.exit(selftest())
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0]); ap.add_argument('batch'); ap.add_argument('--tick', type=int, default=150); ap.add_argument('--plan', action='store_true')
    a = ap.parse_args(); PLAN = a.plan; main(a.batch, a.tick)
