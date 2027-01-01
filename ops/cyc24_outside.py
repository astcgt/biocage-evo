"""Amendment 6 of results/method/e10/CYC24_PREREGISTRATION.md (and the same rule for CYC24R): a stop from OUTSIDE does not use up a start.
One record per stopped leg, <case>/OUTSIDE_<leg>.json. Only a leg with a VALID record is set aside by the lane and by the read program, and only
then may the next leg of the segment start (S3 -> S3b -> S3c ...; same start file, byte-identical input). Without a record the leg ended by itself.
Kinds and what each needs (every kind: at least one evidence file that is not an output of the solver):
  restart      the machine, the account or the server was stopped              no end record, no time-cap marker
  gpu          card or driver fault (failed card queries, system error log,
               solver held in the driver; also the stop of amendment 5)         no normal end, no time-cap marker
  gpu_slow     72 h cap reached while the driver was faulty                     time-cap marker, and at least 0.86 s per iteration on average
                                                                                (twice the 0.43 s of a healthy driver; counted here from the log)
  gpu_memory   another job filled the memory of the card                        an end record that is not normal, and the solver's own log or
                                                                                stderr names a failed allocation
Refused always: a leg that ended normally; a leg that is still running; leg S3 of p110 (its second computation is CYC24R); a result file (cage,
endplate, push, drive, plot) whose access time is later than its last write: somebody opened it, and the PI decides.
This program reads the time-step and iteration lines of case.log, file times and markers; never a displacement or a force. It starts nothing.
Limits: an access before the last write is not seen (relatime); whether an evidence file really shows an outside cause is judged by the person
who removes the hold file.
usage: python3 ops/cyc24_outside.py record <case folder> <leg> <kind> --why <text> --reads <text> --evidence <file> [<file> ...]
           --reads: what is known about who opened result files of the leg ("none known" when nothing is)
           writes the record with copies of the evidence, the marker INTERRUPTED_<leg>, the HOLD file of the lane, and the next leg folder
       python3 ops/cyc24_outside.py valid <case folder> <leg>      exit 0 when the record holds; else 1 and the reason"""
import os, re, sys, json, time, shutil, hashlib, string, functools
SUFFIX = ('',) + tuple(string.ascii_lowercase[1:])          # '', b, c ... z
KINDS = ('restart', 'gpu', 'gpu_slow', 'gpu_memory'); SLOW_S = 0.86
RESULTS = ('cage_nodes.txt', 'C4_endplate_nodes.txt', 'push_reaction.txt', 'drive.txt', 'case.xplt')
INPUTS = ('restart.feb', 'case.feb', 'case.json', 'cage_elems.npz', 'physio_schedule.json', 'window_drive.json')
LANES = {'p094': ('lane_cyc24_p094.log', 'CYC24 LANE DONE p094', 'cyc24_hold_p094'), 'p110': ('lane_cyc24_p110.log', 'CYC24 LANE DONE p110', 'cyc24_hold_p110'),
         'p110r': ('lane_cyc24r_p110.log', 'CYC24R LANE DONE', 'cyc24r_hold_p110')}


def names(k): return tuple('S%d%s' % (k, s) for s in SUFFIX)
def previous(leg): i = SUFFIX.index(leg[2:]); return None if i == 0 else leg[:2] + SUFFIX[i - 1]
def following(leg): i = SUFFIX.index(leg[2:]); return leg[:2] + SUFFIX[i + 1] if i + 1 < len(SUFFIX) else None
def jload(f): return json.load(open(f)) if os.path.isfile(f) else None


def sha(f):
    h = hashlib.sha256()
    with open(f, 'rb') as g:
        for b in iter(lambda: g.read(1 << 20), b''): h.update(b)
    return h.hexdigest()


@functools.lru_cache(maxsize=64)
def _count(lg, size, mtime):
    """(iterations, last time step) of a solver log; kept by size and time, the logs are large and asked for often"""
    n = 0; t = None
    for line in open(lg, errors='ignore'):
        if 'Nonlinear solution status' in line: n += 1
        elif 'beginning time step' in line:
            m = re.search(r'beginning time step\s+\d+\s*:\s*([0-9.eE+-]+)', line)
            if m: t = float(m.group(1))
    return n, t


def measure(cd, leg):
    """times and counts of a leg; nothing that is a result"""
    lg = os.path.join(cd, 'w_' + leg, 'case.log'); n, t = _count(lg, os.path.getsize(lg), os.path.getmtime(lg)) if os.path.isfile(lg) else (0, None)
    cap = os.path.join(cd, 'TIME_CAP_' + leg); st = os.path.join(cd, 'started_at_' + leg); spent = None
    if os.path.isfile(cap) and os.path.isfile(st): spent = os.path.getmtime(cap) - float(open(st).read())
    return dict(t_reached=t, iterations=n, seconds_to_cap=spent, seconds_per_iteration=round(spent / n, 4) if spent and n else None)


def opened(cd, leg):
    """result files whose access time is later than their last write"""
    out = []
    for f in RESULTS:
        p = os.path.join(cd, 'w_' + leg, f)
        if os.path.exists(p) and os.stat(p).st_atime_ns > os.stat(p).st_mtime_ns: out.append(f)
    return out


def state_problem(cd, leg, kind, m):
    """why this kind does not fit the files of the leg (None = it fits)"""
    has = lambda f: os.path.exists(os.path.join(cd, f)); r = jload(os.path.join(cd, 'resources_%s.json' % leg)); cap = has('TIME_CAP_' + leg)
    if kind not in KINDS: return 'unknown kind %s' % kind
    if not has('started_at_' + leg): return 'the leg was never started'
    if os.path.basename(os.path.normpath(cd)) == 'p110' and leg == 'S3': return 'leg S3 of p110 is not set aside: its second computation is the study CYC24R'
    if r is not None and r.get('normal'): return 'the leg ended normally'
    if kind == 'restart' and (r is not None or cap or has('ENDED_NO_RECORD_' + leg)): return 'a stop of the machine leaves no end record and no end marker'
    if kind == 'gpu' and cap: return 'the leg met its time cap: only the kind gpu_slow applies'
    if kind == 'gpu_slow':
        if not cap: return 'no time-cap marker'
        if m['seconds_per_iteration'] is None or m['seconds_per_iteration'] < SLOW_S: return 'mean time per iteration %s s is under %.2f s' % (m['seconds_per_iteration'], SLOW_S)
    if kind == 'gpu_memory':
        txt = ''.join(open(f, errors='ignore').read() for f in (os.path.join(cd, 'stderr_%s.log' % leg), os.path.join(cd, 'w_' + leg, 'case.log')) if os.path.isfile(f))
        if r is None or not re.search(r'ALLOC_FAILED|alloc\w* failed|out of memory', txt, flags=re.I): return 'no end record with a failed allocation in the log or stderr'
    return None


def valid(cd, leg):
    """(True, '') when OUTSIDE_<leg>.json holds"""
    try: d = jload(os.path.join(cd, 'OUTSIDE_%s.json' % leg))
    except ValueError: return False, 'the record cannot be read'
    if not d: return False, 'no record OUTSIDE_%s.json' % leg
    if d.get('leg') != leg or d.get('case') != os.path.basename(os.path.normpath(cd)): return False, 'the record is for another leg or case'
    if not (d.get('why') and d.get('known_reads') and d.get('time')): return False, 'the record is not complete'
    w = state_problem(cd, leg, d.get('kind'), measure(cd, leg))
    if w: return False, w
    if not d.get('evidence'): return False, 'no evidence'
    for e in d['evidence']:
        f = os.path.join(cd, e['copy'])
        if not os.path.isfile(f) or sha(f) != e['sha256']: return False, 'evidence file %s is absent or changed' % e['copy']
    return True, ''


def running(cd, leg):
    w = os.path.realpath(os.path.join(cd, 'w_' + leg))
    for q in os.listdir('/proc'):
        if q.isdigit():
            try:
                if os.readlink('/proc/%s/cwd' % q) == w: return int(q)
            except OSError: pass
    return None


def record(cd, leg, kind, why, reads, evidence):
    cd = os.path.abspath(cd); p = os.path.basename(cd); G = os.path.join(os.path.dirname(os.path.dirname(cd)), 'gap_1208'); out = os.path.join(cd, 'OUTSIDE_%s.json' % leg)
    if p not in LANES or not re.fullmatch(r'S[123][b-z]?', leg): sys.exit('unknown case or leg')
    if os.path.exists(out): sys.exit('%s exists: a record is written once' % out)
    q = running(cd, leg)
    if q: sys.exit('process %d still runs in the leg folder: nothing written' % q)
    nx = following(leg); rec = jload(os.path.join(cd, 'relay_legs.json')); m = measure(cd, leg); w = state_problem(cd, leg, kind, m)
    if w: sys.exit('not an outside stop of this kind: %s' % w)
    if nx is None: sys.exit('no leg name is left')
    if os.path.exists(os.path.join(cd, 'started_at_' + nx)): sys.exit('leg %s was already started' % nx)
    o = opened(cd, leg)
    if o: sys.exit('opened after the last write: %s. The PI decides; nothing written' % ', '.join(o))
    if not (why.strip() and reads.strip() and evidence): sys.exit('--why, --reads and --evidence are needed')
    for f in evidence:
        if not os.path.isfile(f) or os.path.getsize(f) == 0: sys.exit('evidence file %s is absent or empty' % f)
        if os.path.realpath(f).startswith(os.path.realpath(cd) + os.sep): sys.exit('%s lies in the case folder: a file of the solver is not evidence of an outside cause' % f)
        if os.path.getsize(f) > 50e6: sys.exit('%s is over 50 MB: give an extract' % f)
    log, done, hold = LANES[p]
    with open(os.path.join(G, hold), 'a') as h: h.write('%s outside stop of leg %s of %s recorded (amendment 6): leg %s starts only after the PI agreed and a person removed this file\n' % (time.strftime('%F %T'), leg, p, nx))
    ed = os.path.join(cd, 'outside_' + leg); os.makedirs(ed); ev = []
    for i, f in enumerate(evidence, 1):
        c = os.path.join('outside_' + leg, '%d_%s' % (i, os.path.basename(f))); shutil.copy2(f, os.path.join(cd, c)); ev.append(dict(source=os.path.abspath(f), copy=c, sha256=sha(os.path.join(cd, c))))
    # the next leg folder: inputs only, each byte for byte the one of the first leg of the segment
    first = leg[:2]; wd = os.path.join(cd, 'w_' + nx); src = os.path.join(cd, 'w_' + first); have = [f for f in INPUTS if os.path.isfile(os.path.join(src, f))]
    if not os.path.isdir(wd):
        os.makedirs(wd)
        for f in have: shutil.copy2(os.path.join(src, f), wd)
    same = all(os.path.isfile(os.path.join(wd, f)) and sha(os.path.join(wd, f)) == sha(os.path.join(src, f)) for f in have) and sha(os.path.join(wd, 'restart.feb')) == rec['legs'][first]['restart_sha256']
    if not same: sys.exit('the inputs of w_%s are not those of w_%s: no record written, the hold file stays' % (nx, first))
    if nx not in rec['legs']:
        rec['legs'][nx] = dict(rec['legs'][first]); rec['gates']['%s and %s inputs are identical (amendment 6)' % (first, nx)] = True
        t = os.path.join(cd, 'relay_legs.json'); json.dump(rec, open(t + '.tmp', 'w'), indent=1); os.replace(t + '.tmp', t)
    times = {f: dict(read=time.strftime('%F %T', time.localtime(os.stat(os.path.join(cd, 'w_' + leg, f)).st_atime)), written=time.strftime('%F %T', time.localtime(os.stat(os.path.join(cd, 'w_' + leg, f)).st_mtime)))
             for f in RESULTS if os.path.exists(os.path.join(cd, 'w_' + leg, f))}
    json.dump(dict(what='stop from outside (amendment 6)', case=p, leg=leg, kind=kind, time=time.strftime('%F %T'), why=why, known_reads=reads, next_leg=nx, measured=m, result_file_times=times, evidence=ev),
              open(out + '.tmp', 'w'), indent=1, ensure_ascii=False); os.replace(out + '.tmp', out)
    mk = os.path.join(cd, 'INTERRUPTED_' + leg)
    if not os.path.exists(mk): open(mk, 'w').write(time.strftime('%F %T\n'))
    lf = os.path.join(G, log)                       # a lane with a done line starts nothing: the line is renamed, the log as it was is kept beside it
    if os.path.isfile(lf) and done in open(lf, errors='ignore').read():
        shutil.copy2(lf, lf + '.before_outside_' + leg); t = open(lf, errors='ignore').read().replace(done, done.replace(' DONE', ' WAS DONE')); open(lf, 'w').write(t)
    ok, w = valid(cd, leg); print('record %s: %s; next leg %s; hold file %s is in place; nothing was started' % (out, 'valid' if ok else 'NOT VALID: ' + w, nx, hold)); return 0 if ok else 1


if __name__ == '__main__':
    import argparse
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); s = a.add_subparsers(dest='do', required=True)
    r = s.add_parser('record'); v = s.add_parser('valid')
    for x in (r, v): x.add_argument('case'); x.add_argument('leg')
    r.add_argument('kind', choices=KINDS); r.add_argument('--why', required=True); r.add_argument('--reads', required=True); r.add_argument('--evidence', nargs='+', required=True); n = a.parse_args()
    if n.do == 'record': sys.exit(record(n.case, n.leg, n.kind, n.why, n.reads, n.evidence))
    ok, w = valid(n.case, n.leg); print('valid' if ok else w); sys.exit(0 if ok else 1)
