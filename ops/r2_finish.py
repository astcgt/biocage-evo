#!/usr/bin/env python
"""Round 2: the tail of a batch without a session, from "the lanes have ended" to "scored and checked"
(registration amendment results/round2/prereg_amendment_2026-12-25c.json, section retarget_wait_rule).

What it waits for and what it then does (one tick every --tick seconds; every finished stage has a marker, so a stopped program can be started
again and repeats nothing):
  read        `ops/r2_round.py read <batch>` (the friction windows; it reads no tied run) is queued once as a CPU job of the shared scheduler
              (2 threads), unless work/round2/<batch>/readout.json exists or finish/read.queued says it was queued. Nothing waits for it: the
              score does not read it; the round table and the report do.
  which read  FINAL when the retarget program has written retarget/final.json; PROVISIONAL when the time t1 of the amendment has passed with
              no final.json; nothing before that. After a provisional score it goes on waiting for final.json until t2.
  chain       one CPU job in the shared scheduler (3 threads): mirror `run 2`, then `diff`, then `marks` (ops/r2_chain_mirror.py). This program
              only queues the job and waits for its result file finish/chain_<kind>.rc. `diff` not passed, or a step that failed = ALERT + STOP.
  gate        the score is NOT taken until the file finish/AUDIT_OK exists. A person or a session writes it after the narrow audit of the
              read programs has been read and every item "not met" is corrected (one line: audit file, date). Until then: one INFO line, wait.
  score       mirror `score` (FINAL) or `score provisional` (PROVISIONAL), then `ops/r2_round.py check <batch>` (its PASS / FAIL lines are
              stored in finish/check_<kind>.out; a FAIL there is an outcome to report, not a stop).
  end         FINAL scored: DONE. PROVISIONAL scored and t2 passed with no final.json: DONE "provisional only".
It starts no solver, edits no file of the live chain and writes no report. The conclusion audit and the report need a session.

Files: work/round2/<batch>/finish/events.log (`time KIND text`, KIND = INFO | STAGE | ALERT | STOP | DONE), chain_<kind>.rc, check_<kind>.out,
score_<kind>.out, final.json, STOP (touch it: the program leaves at the next tick), AUDIT_OK (the gate).

usage: python ops/r2_finish.py <batch> [--tick 120] [--plan]   |   python ops/r2_finish.py <batch> chain-job <provisional|final|rehearsal>   |   python ops/r2_finish.py selftest
       start: tmux new-session -d -s r2fin_<batch> "cd <this repository> && python ops/r2_finish.py <batch> >> work/round2/<batch>/finish_stdout.log 2>&1"
              (it computes nothing itself: no placeholder; the chain job declares its own threads in the shared scheduler)
       --plan   prints what a tick would do now, once; writes nothing, queues nothing"""
import json, os, re, subprocess, sys, time

EVO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AMEND = os.path.join(EVO, 'results/round2/prereg_amendment_2026-12-25c.json')
KINDS = ('provisional', 'final'); CHAIN_WAIT_ALERT_H = 12; PLAN = False


def bdir(b): return os.path.join(EVO, 'work/round2', b)
def fdir(b): return os.path.join(bdir(b), 'finish')
def now(): return time.strftime('%Y-%m-%d %H:%M:%S')
def epoch(s): return time.mktime(time.strptime(s, '%Y-%m-%d %H:%M'))
def fp(b, name): return os.path.join(fdir(b), name)


def ev(b, kind, text):
    line = f'{now()} {kind} {text}'; print(line, flush=True)
    if not PLAN: os.makedirs(fdir(b), exist_ok=True); open(fp(b, 'events.log'), 'a').write(line + '\n')


def once(b, key, kind, text):
    """an event line that is written one time only (a wait that lasts many ticks gives one line)"""
    f = fp(b, 'said_' + key)
    if PLAN: print(f'{kind} {text}'); return
    if not os.path.exists(f): os.makedirs(fdir(b), exist_ok=True); open(f, 'w').write(now() + '\n'); ev(b, kind, text)


def facts(b, t=None):
    """everything a decision needs, read from the files (no memory between ticks)"""
    R = json.load(open(AMEND))['retarget_wait_rule']; rc = {}
    for k in KINDS:
        f = fp(b, f'chain_{k}.rc'); rc[k] = json.load(open(f)) if os.path.exists(f) else None
    return dict(now=t or time.time(), t1=epoch(R['t1']), t2=epoch(R['t2']), stop=os.path.exists(fp(b, 'STOP')), read_done=os.path.exists(os.path.join(bdir(b), 'readout.json')),
                retarget_final=os.path.exists(os.path.join(bdir(b), 'retarget', 'final.json')),
                retarget_final_time=(os.path.getmtime(os.path.join(bdir(b), 'retarget', 'final.json')) if os.path.exists(os.path.join(bdir(b), 'retarget', 'final.json')) else None), retarget_stop=os.path.exists(os.path.join(bdir(b), 'retarget', 'STOP')),
                audit_ok=os.path.exists(fp(b, 'AUDIT_OK')), rc=rc, read_queued=os.path.exists(fp(b, 'read.queued')),
                queued={k: (os.path.getmtime(fp(b, f'chain_{k}.queued')) if os.path.exists(fp(b, f'chain_{k}.queued')) else None) for k in KINDS},
                scored={k: os.path.exists(fp(b, f'score_{k}.done')) for k in KINDS})


def decide(F):
    """the one action of this tick: (action, kind or None, text). Pure: the self-test drives it with made-up facts."""
    if F['stop']: return 'stop', None, 'STOP file found'
    if not F['read_done'] and not F['read_queued']: return 'queue_read', None, 'queue the read of the friction windows'
    for k in KINDS:                                           # a chain job that was queued and has not reported is waited for first: two mirror runs never overlap
        if F['queued'][k] and F['rc'][k] is None: return 'wait_chain', k, f'the chain job of the {k} read has not reported'
    if F['scored']['final']: return 'done', 'final', 'final score taken'
    in_time = F['retarget_final'] and F['retarget_final_time'] <= F['t2']          # amendment 2026-12-25c (e), (f): an end of the passes after t2 gives no final score (audit D-20261225-15)
    kind = 'final' if in_time else ('provisional' if F['now'] >= F['t1'] else None)
    if kind is None: return 'wait', None, 'the retarget passes have not ended and t1 has not passed'
    if kind == 'provisional' and F['scored']['provisional']:
        return ('done', 'provisional', 'provisional score only: t2 passed with no end of the retarget passes before it') if F['now'] >= F['t2'] else ('wait', None, 'provisional score taken; waiting for the end of the retarget passes until t2')
    if not F['queued'][kind]: return 'queue_chain', kind, f'queue the mirror chain job of the {kind} read'
    r = F['rc'][kind]
    if r['rc'] != 0: return 'alert_stop', kind, f"the chain job of the {kind} read failed at step {r.get('step')} (rc {r['rc']})"
    if not F['audit_ok']: return 'wait_gate', kind, 'the gate file finish/AUDIT_OK is missing: no score before the narrow audit is read'
    return 'score', kind, f'take the {kind} score, then the process checks'


def sh(cmd, out=None):
    q = subprocess.run(cmd, cwd=EVO, capture_output=True, text=True)
    if out: open(out, 'w').write(q.stdout[-20000:] + ('\n--- stderr\n' + q.stderr[-6000:] if q.stderr.strip() else ''))
    return q.returncode, (q.stdout + q.stderr)[-600:]


def mirror_lock(b):
    """the lock of ops/r2_chain_mirror.py, held here over several steps so that no other mirror job runs between them (audit D-20261225-16)"""
    import fcntl
    d = os.path.join(os.path.dirname(EVO), f'r2_chain_mirror_{b}'); f = open(os.path.join(d, 'mirror.lock'), 'w'); fcntl.flock(f, fcntl.LOCK_EX); os.environ['R2_MIRROR_LOCK_HELD'] = '1'; return f


def chain_job(b, kind):
    """runs inside the scheduler's CPU job; always leaves a result file"""
    res = dict(kind=kind, started=now(), rc=1, step='start')
    if kind == 'rehearsal' and any(os.path.exists(fp(b, f'chain_{k}.queued')) for k in KINDS):      # a rehearsal never runs beside or after a real chain job: it would change the tables a score waits on
        res.update(rc=0, step='skipped', tail='a real chain job was queued before this rehearsal got its turn', ended=now()); json.dump(res, open(fp(b, f'chain_{kind}.rc'), 'w'), indent=1); return 0
    lk = mirror_lock(b)
    try:
        if kind == 'rehearsal' and any(os.path.exists(fp(b, f'chain_{k}.queued')) for k in KINDS):      # asked again with the lock in hand: a real chain job may have been queued while this rehearsal waited for the lock (audit addendum 2026-12-25a)
            res.update(rc=0, step='skipped', tail='a real chain job was queued while this rehearsal waited for the mirror lock')
        else:
            for step, cmd in (('run', [sys.executable, 'ops/r2_chain_mirror.py', b, 'run', '2']), ('diff', [sys.executable, 'ops/r2_chain_mirror.py', b, 'diff']), ('marks', [sys.executable, 'ops/r2_chain_mirror.py', b, 'marks'])):
                res['step'] = step; rc, tail = sh(cmd, fp(b, f'chain_{kind}_{step}.out')); res['tail'] = tail[-300:]
                if rc: res['rc'] = rc; break
            else: res['rc'] = 0
    finally:
        lk.close(); res['ended'] = now(); json.dump(res, open(fp(b, f'chain_{kind}.rc.tmp'), 'w'), indent=1); os.replace(fp(b, f'chain_{kind}.rc.tmp'), fp(b, f'chain_{kind}.rc'))
    return res['rc']


def act(b, a, kind, text):
    if a == 'queue_read':
        q = subprocess.run(['gpusched', 'add', '--res', 'cpu', '--threads', '2', '--ram', '12000', '--project', 'biocage', '--name', f'r2_read_{b}',
                            '--cmd', f'env OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 python ops/r2_round.py read {b}', '--done', f'test -f work/round2/{b}/readout.json'], cwd=EVO, capture_output=True, text=True)
        open(fp(b, 'read.queued'), 'w').write(now() + (' queue refused: ' + (q.stdout + q.stderr)[-200:] if q.returncode else '') + '\n')
        ev(b, 'ALERT' if q.returncode else 'STAGE', f'[read] the scheduler refused the read job (queue it by hand)' if q.returncode else f'READ queued as biocage/r2_read_{b} (2 threads)')
    elif a == 'queue_chain':
        for f in (f'chain_{kind}.rc',):
            if os.path.exists(fp(b, f)): os.remove(fp(b, f))
        q = subprocess.run(['gpusched', 'add', '--res', 'cpu', '--threads', '3', '--ram', '12000', '--project', 'biocage', '--name', f'r2_chain_{b}_{kind}',
                            '--cmd', f'python ops/r2_finish.py {b} chain-job {kind}', '--done', f'test -f work/round2/{b}/finish/chain_{kind}.rc'], cwd=EVO, capture_output=True, text=True)
        if q.returncode: ev(b, 'ALERT', f'[queue] the scheduler refused the chain job: {(q.stdout + q.stderr)[-200:]}'); open(fp(b, 'STOP'), 'w').write(now() + ' queue failed\n'); return
        open(fp(b, f'chain_{kind}.queued'), 'w').write(now() + '\n'); ev(b, 'STAGE', f'CHAIN_{kind.upper()} queued as biocage/r2_chain_{b}_{kind} (3 threads)')
    elif a == 'wait_chain':
        if time.time() - os.path.getmtime(fp(b, f'chain_{kind}.queued')) > CHAIN_WAIT_ALERT_H * 3600: once(b, f'chain_wait_{kind}', 'ALERT', f'[chain wait] the chain job of the {kind} read has not reported for {CHAIN_WAIT_ALERT_H} h: look at `gpusched status` (the program goes on waiting)')
    elif a == 'alert_stop':
        ev(b, 'ALERT', f'[chain] {text}; see finish/chain_{kind}_*.out and results/round2/chain_{b}/run.log'); ev(b, 'STOP', 'no score is taken; start again after the cause is dealt with (remove finish/STOP, finish/chain_%s.queued and finish/chain_%s.rc)' % (kind, kind))
        open(fp(b, 'STOP'), 'w').write(now() + ' ' + text + '\n')
    elif a == 'wait_gate': once(b, f'gate_{kind}', 'INFO', text)
    elif a == 'wait': once(b, 'wait_' + re.sub(r'[^a-z0-9]+', '_', text.lower())[:48], 'INFO', text)
    elif a == 'score':
        ev(b, 'STAGE', f'SCORE_{kind.upper()} start (gate file: {open(fp(b, "AUDIT_OK")).read().strip()[:160]})'); lk = mirror_lock(b)
        rc, tail = sh([sys.executable, 'ops/r2_chain_mirror.py', b, 'score'] + (['provisional'] if kind == 'provisional' else []), fp(b, f'score_{kind}.out'))
        if rc: lk.close(); os.environ.pop('R2_MIRROR_LOCK_HELD', None); ev(b, 'ALERT', f'[score] rc {rc}: {tail[-300:]}'); ev(b, 'STOP', 'the score step refused or failed; nothing was scored'); open(fp(b, 'STOP'), 'w').write(now() + ' score failed\n'); return
        rc2, tail2 = sh([sys.executable, 'ops/r2_round.py', 'check', b], fp(b, f'check_{kind}.out')); lk.close(); os.environ.pop('R2_MIRROR_LOCK_HELD', None)
        open(fp(b, f'score_{kind}.done'), 'w').write(now() + '\n')
        lines = [l for l in open(fp(b, f'check_{kind}.out')).read().splitlines() if l.startswith(('PASS ', 'FAIL '))]
        ev(b, 'STAGE', f'SCORE_{kind.upper()} done; process checks: ' + '; '.join(l[:60] for l in lines))


def main(b, tick):
    if not os.path.exists(AMEND): sys.exit('refused: the amendment with the wait rule is missing: ' + os.path.relpath(AMEND, EVO))
    if not os.path.exists(os.path.join(bdir(b), 'designs.json')): sys.exit(f'refused: batch {b} has no designs.json')
    R = json.load(open(AMEND))['retarget_wait_rule']
    if PLAN:
        F = facts(b); a, k, text = decide(F); print(json.dumps(dict(t1=R['t1'], t2=R['t2'], facts={x: F[x] for x in ('read_done', 'read_queued', 'retarget_final', 'retarget_stop', 'audit_ok', 'queued', 'scored')}, action=a, kind=k, text=text), indent=1)); return
    ev(b, 'INFO', f"tail of batch {b} started (tick {tick} s; provisional read at {R['t1']}, last wait until {R['t2']})")
    while True:
        F = facts(b); a, k, text = decide(F)
        if F['retarget_stop'] and not F['retarget_final']: once(b, 'retarget_stop', 'ALERT', '[retarget] the retarget program has a STOP file and no final record: its passes will not end by themselves; the provisional read is taken at t1')
        if a == 'stop': ev(b, 'STOP', text + '; nothing more is done'); sys.exit(3)
        if a == 'done':
            json.dump(dict(time=now(), batch=b, record=k, note=text, files=dict(score='work/round2/%s/%s' % (b, 'score_provisional/' if k == 'provisional' else ''), tables=f'results/round2/chain_{b}/', marks=f'results/round2/chain_{b}/tied_marks.json',
                           checks=f'work/round2/{b}/finish/check_{k}.out'), owed='conclusion audit (postflight) and the report: they need a session'), open(fp(b, 'final.json'), 'w'), indent=1)
            ev(b, 'DONE', f'{text}; owed: conclusion audit and report'); return
        act(b, a, k, text); time.sleep(tick)


def selftest():
    """the decision function on made-up facts (no file, no job, no clock)"""
    base = dict(now=100.0, t1=1000.0, t2=5000.0, stop=False, read_done=True, read_queued=True, retarget_final=False, retarget_final_time=None, retarget_stop=False, audit_ok=True,
                rc=dict(provisional=None, final=None), queued=dict(provisional=None, final=None), scored=dict(provisional=False, final=False))
    def F(**kw):
        d = json.loads(json.dumps(base))
        for k, v in kw.items():
            if isinstance(v, dict): d[k].update(v)
            else: d[k] = v
        if d['retarget_final'] and d['retarget_final_time'] is None: d['retarget_final_time'] = min(d['now'], d['t2'])      # made-up facts: the passes ended in time unless the check says otherwise
        return d
    ok0, bad = dict(rc=0, step='marks'), dict(rc=1, step='diff')
    cases = [
        ('no read-out and no read job queued: queue the read', F(read_done=False, read_queued=False), ('queue_read', None)),
        ('read job queued, read-out not there yet: nothing waits for it', F(read_done=False, retarget_final=True), ('queue_chain', 'final')),
        ('before t1, retarget not ended: wait, nothing is queued', F(), ('wait', None)),
        ('retarget ended before t1: the final chain job is queued', F(retarget_final=True), ('queue_chain', 'final')),
        ('final chain job queued and not reported: wait for it', F(retarget_final=True, queued=dict(final=50.0)), ('wait_chain', 'final')),
        ('final chain job ended well, gate file missing: no score', F(retarget_final=True, queued=dict(final=50.0), rc=dict(final=ok0), audit_ok=False), ('wait_gate', 'final')),
        ('final chain job ended well, gate file present: score', F(retarget_final=True, queued=dict(final=50.0), rc=dict(final=ok0)), ('score', 'final')),
        ('final scored: done', F(retarget_final=True, queued=dict(final=50.0), rc=dict(final=ok0), scored=dict(final=True)), ('done', 'final')),
        ('diff not passed in the chain job: alert and stop, no score', F(retarget_final=True, queued=dict(final=50.0), rc=dict(final=bad)), ('alert_stop', 'final')),
        ('t1 passed, retarget not ended: the provisional chain job is queued', F(now=1001.0), ('queue_chain', 'provisional')),
        ('provisional chain ended well: provisional score', F(now=1100.0, queued=dict(provisional=1001.0), rc=dict(provisional=ok0)), ('score', 'provisional')),
        ('provisional scored, before t2: wait for the retarget end', F(now=1200.0, queued=dict(provisional=1001.0), rc=dict(provisional=ok0), scored=dict(provisional=True)), ('wait', None)),
        ('provisional scored, retarget ends before t2: the final chain job is queued', F(now=1300.0, retarget_final=True, queued=dict(provisional=1001.0), rc=dict(provisional=ok0), scored=dict(provisional=True)), ('queue_chain', 'final')),
        ('provisional scored, t2 passed: done, provisional only', F(now=5001.0, queued=dict(provisional=1001.0), rc=dict(provisional=ok0), scored=dict(provisional=True)), ('done', 'provisional')),
        ('retarget ends while the provisional chain job runs: that job is waited for, no second mirror run beside it', F(now=1100.0, retarget_final=True, queued=dict(provisional=1001.0)), ('wait_chain', 'provisional')),
        ('retarget ended, provisional chain ended but was never scored: the final read is taken, no provisional score', F(now=1100.0, retarget_final=True, queued=dict(provisional=1001.0), rc=dict(provisional=ok0)), ('queue_chain', 'final')),
        ('a provisional chain job that failed: alert and stop, no score', F(now=1100.0, queued=dict(provisional=1001.0), rc=dict(provisional=bad)), ('alert_stop', 'provisional')),
        ('the passes end AFTER t2, a provisional score exists: no final score, done with the provisional record', F(now=6000.0, retarget_final=True, retarget_final_time=5500.0, queued=dict(provisional=1001.0), rc=dict(provisional=ok0), scored=dict(provisional=True)), ('done', 'provisional')),
        ('the passes end AFTER t2, no provisional score yet (the gate came late): the provisional read is taken, not a final one', F(now=6000.0, retarget_final=True, retarget_final_time=5500.0), ('queue_chain', 'provisional')),
        ('the passes ended BEFORE t2, the gate came after t2: the final score is still taken', F(now=6000.0, retarget_final=True, retarget_final_time=4000.0, queued=dict(final=4100.0), rc=dict(final=ok0)), ('score', 'final')),
        ('STOP file: stop before anything else', F(stop=True, retarget_final=True), ('stop', None)),
    ]
    rows = []
    for name, f, want in cases:
        a, k, _ = decide(f); rows.append(dict(check=name, got=[a, k], want=list(want), ok=(a, k) == want))
    res = dict(time=now(), program='ops/r2_finish.py', checks=rows, passed=sum(r['ok'] for r in rows), of=len(rows)); res['pass'] = res['passed'] == res['of']
    json.dump(res, open(os.path.join(EVO, 'results/round2/finish_selftest.json'), 'w'), indent=1)
    for r in rows: print(('PASS ' if r['ok'] else 'FAIL ') + r['check'] + ('' if r['ok'] else f"  got {r['got']} want {r['want']}"))
    print(f"{res['passed']} of {res['of']}"); return res['pass']


if __name__ == '__main__':
    A = sys.argv[1:]
    if A[:1] == ['selftest']: sys.exit(0 if selftest() else 1)
    if len(A) >= 3 and A[1] == 'chain-job' and A[2] in KINDS + ('rehearsal',): os.makedirs(fdir(A[0]), exist_ok=True); sys.exit(chain_job(A[0], A[2]))   # rehearsal: run + diff + marks with no score after it; the decisions never read its result file
    if not A or A[0].startswith('-'): sys.exit(__doc__.split('usage:')[1])
    PLAN = '--plan' in A; tick = int(A[A.index('--tick') + 1]) if '--tick' in A else 120
    main(A[0], tick)
