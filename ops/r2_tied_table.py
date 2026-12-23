#!/usr/bin/env python
"""Round 2: one row per tied case of a batch, read-only. It answers one question the gap list of ops/r2_round.py does not ask
(platform decisions record, entry of 2026-12-24 02:36): does every first-stage tied run that ended, with or without a solver error,
have a second-stage deck and a second-stage end record?

The first stage (set `tied_prerun` of the batch) is the moment-driven run of the first round. A solver error after the flexion peak is its
usual end; the lane then builds the second stage from the run's C3pot.txt. A first stage that left no C3pot.txt cannot feed the second stage:
that is an outcome of the design, not a hole.

usage: python ops/r2_tied_table.py <batch> [--json <file>]          exit 0 = no hole, 1 = holes listed, 2 = a first stage still runs / not started
It writes nothing unless --json is given, and starts nothing. While lanes run, a HOLE row is a second stage that the lane has not reached yet;
it is a finding only after the autopilot's DONE line."""
import argparse, glob, json, os, re, sys

EVO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLAT = os.path.join(os.path.dirname(EVO), 'biocage_simulation_test_oct2026'); AL = 'human_study/al_v2'
END = ('N O R M A L   T E R M I N A T I O N', 'E R R O R   T E R M I N A T I O N')


def run_of(root, st, p):
    """(run folder or None, state, last converged time) of case p in set st"""
    if not os.path.exists(os.path.join(root, st, p, 'case.feb')): return None, 'no deck', None
    runs = [r for r in sorted(glob.glob(os.path.join(root, st, p + '_gpu*'))) if glob.glob(os.path.join(r, 'started_at*'))]
    if not runs: return None, 'not started', None
    r = runs[0]; lg = os.path.join(r, 'case.log'); t = None; tail = ''
    if os.path.exists(lg):
        with open(lg, 'rb') as f:
            f.seek(max(0, os.path.getsize(lg) - 400000)); tail = f.read().decode('utf8', 'replace')
        m = re.findall(r'converged at time : ([\d.eE+-]+)', tail); t = float(m[-1]) if m else None
    if not os.path.exists(os.path.join(r, 'resources.json')): return r, 'no end record', t
    return r, 'normal end' if END[0] in tail else ('error end' if END[1] in tail else 'ended, no termination line'), t


def table(batch, root=None, bdir=None):
    root = root or os.path.join(PLAT, AL); bdir = bdir or os.path.join(EVO, 'work/round2', batch)
    C = json.load(open(os.path.join(bdir, 'config.json'))); T = json.load(open(os.path.join(bdir, 'designs.json')))
    rows = []
    for d in T['designs']:
        for h, p in d['case_ids'].items():
            r1, s1, t1 = run_of(root, C['sets']['tied_prerun'], p); r2, s2, t2 = run_of(root, C['sets']['tied_split'], p)
            feeds = bool(r1) and os.path.exists(os.path.join(r1, 'C3pot.txt')) and os.path.exists(os.path.join(r1, 'physio_schedule.json'))
            if s1 in ('not started', 'no end record', 'no deck'): verdict = 'open'
            elif not feeds: verdict = 'outcome: first stage left nothing for the second stage'
            elif s2 in ('no deck', 'not started', 'no end record'): verdict = 'HOLE: second stage ' + s2
            else: verdict = 'ok'
            rows.append(dict(design=d['design'], height=h, case=p, first_stage=s1, first_stage_last_time=t1, feeds_second_stage=feeds, second_stage=s2, second_stage_last_time=t2, verdict=verdict))
    return rows


def selftest():
    import tempfile
    tmp = tempfile.mkdtemp(); R = os.path.join(tmp, 'al'); B = os.path.join(tmp, 'b'); os.makedirs(B)
    def mk(rel, text=''):
        f = os.path.join(R, rel); os.makedirs(os.path.dirname(f), exist_ok=True); open(f, 'w').write(text)
    er = ' converged at time : 4.7\n E R R O R   T E R M I N A T I O N\n'; ok = ' converged at time : 3.5\n N O R M A L   T E R M I N A T I O N\n'
    def first(p, log, feed=True, end=True):
        mk(f'tp/{p}/case.feb'); mk(f'tp/{p}_gpu3/started_at'); mk(f'tp/{p}_gpu3/case.log', log)
        if end: mk(f'tp/{p}_gpu3/resources.json')
        if feed: mk(f'tp/{p}_gpu3/C3pot.txt'); mk(f'tp/{p}_gpu3/physio_schedule.json')
    def second(p, started=True, end=True):
        mk(f'ts/{p}/case.feb')
        if started: mk(f'ts/{p}_gpu3/started_at'); mk(f'ts/{p}_gpu3/case.log', ok)
        if started and end: mk(f'ts/{p}_gpu3/resources.json')
    first('p901', er); second('p901')                              # error end, second stage ended: ok
    first('p902', er)                                              # error end, no second-stage deck: HOLE (the case the gap list misses)
    first('p903', er, feed=False)                                  # error end before any output: outcome
    first('p904', er); second('p904', started=False)               # deck, never started: HOLE
    first('p905', er, end=False)                                   # still running: open
    mk('tp/p906/case.feb')                                         # not started: open
    first('p907', ok); second('p907', end=False)                   # second stage without end record: HOLE
    json.dump(dict(sets=dict(tied_prerun='tp', tied_split='ts')), open(os.path.join(B, 'config.json'), 'w'))
    json.dump(dict(designs=[dict(design='X', case_ids={str(i): f'p90{i}' for i in range(1, 8)})]), open(os.path.join(B, 'designs.json'), 'w'))
    got = {r['case']: r['verdict'].split(':')[0] for r in table('b', R, B)}
    want = dict(p901='ok', p902='HOLE', p903='outcome', p904='HOLE', p905='open', p906='open', p907='HOLE')
    print('selftest', 'PASS' if got == want else f'FAIL {got}'); return 0 if got == want else 1


if __name__ == '__main__':
    if sys.argv[1:2] == ['selftest']: sys.exit(selftest())
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0]); ap.add_argument('batch'); ap.add_argument('--json'); a = ap.parse_args()
    rows = table(a.batch)
    for r in rows: print(f"{r['design']:6} {r['height']:4} {r['case']}  first: {r['first_stage']:14} t {r['first_stage_last_time']}  second: {r['second_stage']:14} t {r['second_stage_last_time']}  {r['verdict']}")
    n = lambda k: sum(r['verdict'].startswith(k) for r in rows)
    print(f"cases {len(rows)}: ok {n('ok')}, open {n('open')}, outcome {n('outcome')}, HOLE {n('HOLE')}; first stage error end {sum(r['first_stage'] == 'error end' for r in rows)}, normal end {sum(r['first_stage'] == 'normal end' for r in rows)}")
    if a.json: json.dump(dict(batch=a.batch, rows=rows), open(a.json, 'w'), indent=1)
    sys.exit(1 if n('HOLE') else (2 if n('open') else 0))
