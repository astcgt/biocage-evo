"""Re-read the whole-run tied caches (results/method/e05/<set>__<dir>.json, results/method/e04_rot/<set>__<dir>.json) whose file is OLDER than
its read program (methods/e05_compression.py, methods/e04_dislocation.py), PI pending item 34 (c) (2026-12-13, applied under the standing
authorisation, revocable): "a read-out is read again when the read program is newer than the cache".

stage:   python ops/reread_tied_cache.py stage [workers]   fresh read of every stale file into results/method/reread_stage/<e05|e04_rot>/ (live caches untouched);
                                                           a file whose source run has no case.xplt is listed as 'source_gone'
status:  python ops/reread_tied_cache.py status            counts: stale, staged, source gone, errors
install: python ops/reread_tied_cache.py install <backup_dir>   copies the staged files over the live caches (the replaced files go to <backup_dir>);
                                                           a stale file whose source is gone is moved to <backup_dir>/source_gone/ (the verdict chain must not take an unreadable old read-out)
install_split <backup_dir>      stale split-window caches <- the fresh reads of ops/split_cache_recheck.py (same programs); the replaced files go to <backup_dir>/split/
retire_old_format <backup_dir>  old-format duplicates results/method/e04_rot/<dir>.json (a <set>__<dir>.json of the same run exists) are moved to <backup_dir>/old_format/
"""
import os, sys, glob, json, shutil, subprocess, time
from concurrent.futures import ThreadPoolExecutor
E = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = os.path.join(os.path.dirname(E), 'biocage_simulation_test_oct2026', 'human_study', 'al_v2') + '/'
STAGE = os.path.join(E, 'results/method/reread_stage')
PROG = dict(e05=('methods/e05_compression.py', 2400), e04_rot=('methods/e04_dislocation.py', 1500))
SKIP = ('best_by_design.json', 'failed_runs_lastJ.json', 'by_design.json', 'verdict_lists.json')


def stale():
    out = []
    for sub, (prog, to) in PROG.items():
        tp = os.path.getmtime(os.path.join(E, prog))
        for f in sorted(glob.glob(os.path.join(E, 'results/method', sub, '*.json'))):
            b = os.path.basename(f)
            if b in SKIP or '__' not in b: continue
            if os.path.getmtime(f) < tp: out.append((sub, b, R + b.split('__')[0] + '/' + '__'.join(b.split('__')[1:])[:-5]))
    return out


def one(job):
    sub, b, case = job; prog, to = PROG[sub]; o = os.path.join(STAGE, sub, b)
    if os.path.exists(o): return 'staged'
    if not os.path.exists(os.path.join(case, 'case.xplt')): return 'source_gone'
    r = subprocess.run(['timeout', str(to), sys.executable, os.path.join(E, prog), case, o + '.tmp'], capture_output=True, text=True, env=dict(os.environ, OMP_NUM_THREADS='2'))
    if r.returncode or not os.path.exists(o + '.tmp'):
        open(o + '.err', 'w').write(r.stderr[-3000:]); return 'error'
    os.replace(o + '.tmp', o); return 'staged'


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'status'; jobs = stale()
    for sub in PROG: os.makedirs(os.path.join(STAGE, sub), exist_ok=True)
    if cmd == 'stage':
        with ThreadPoolExecutor(int(sys.argv[2]) if len(sys.argv) > 2 else 3) as ex: res = list(ex.map(one, jobs))
        print(time.strftime('%m-%d %H:%M'), 'REREAD STAGE DONE', {k: res.count(k) for k in sorted(set(res))}, flush=True)
    elif cmd == 'status':
        st = [('staged' if os.path.exists(os.path.join(STAGE, s, b)) else ('error' if os.path.exists(os.path.join(STAGE, s, b + '.err')) else ('source_gone' if not os.path.exists(os.path.join(c, 'case.xplt')) else 'todo'))) for s, b, c in jobs]
        print(len(jobs), 'stale;', {k: st.count(k) for k in sorted(set(st))})
    elif cmd == 'install':
        bk = sys.argv[2]; n = g = 0
        for sub, b, case in jobs:
            live = os.path.join(E, 'results/method', sub, b); new = os.path.join(STAGE, sub, b)
            if os.path.exists(new):
                os.makedirs(os.path.join(bk, sub), exist_ok=True); shutil.copy2(live, os.path.join(bk, sub, b)); shutil.copyfile(new, live); n += 1
            elif not os.path.exists(os.path.join(case, 'case.xplt')):
                os.makedirs(os.path.join(bk, 'source_gone', sub), exist_ok=True); shutil.move(live, os.path.join(bk, 'source_gone', sub, b)); g += 1
        print(f'installed {n}, retired (source gone) {g}, left stale {len(stale())}')
    elif cmd == 'install_split':
        # split-window caches (results/method/split/*.e04.json, *.e05.json): take the fresh reads of ops/split_cache_recheck.py (results/method/numconv/split_cache_fresh/,
        # written by the current read programs) for every stale live file; the rest is read again by collect_split.py itself (its own freshness rule).
        bk = sys.argv[2]; FR = os.path.join(E, 'results/method/numconv/split_cache_fresh'); SP = os.path.join(E, 'results/method/split'); n = skip = 0
        for new in sorted(glob.glob(os.path.join(FR, '*.e0[45].json'))):
            st, dd, wn = os.path.basename(new).split('__'); tag = wn.split('.')[1]; prog = PROG['e05' if tag == 'e05' else 'e04_rot'][0]
            if not st.startswith('physio_rot_split') or not wn.startswith('w_'): continue
            live = os.path.join(SP, ('' if st == 'physio_rot_split2' else st + '__') + dd + '__' + wn[2:]); tp = os.path.getmtime(os.path.join(E, prog))
            if not os.path.exists(live) or os.path.getmtime(live) >= tp or os.path.getmtime(new) < tp: skip += 1; continue
            os.makedirs(os.path.join(bk, 'split'), exist_ok=True); shutil.copy2(live, os.path.join(bk, 'split', os.path.basename(live))); shutil.copyfile(new, live); n += 1
        print(f'split caches: installed {n} fresh reads, skipped {skip} (already fresh, no live file, or the fresh read is older than the program)')
    elif cmd == 'retire_old_format':
        # results/method/e04_rot/<dir>.json (2026-10-29, old folder name inside): duplicates of <set>__<dir>.json of the same run; moved to the backup, not read again
        bk = sys.argv[2]; d = os.path.join(E, 'results/method/e04_rot'); n = 0
        for f in sorted(glob.glob(os.path.join(d, '*.json'))):
            b = os.path.basename(f)
            if b in SKIP or '__' in b: continue
            tw = glob.glob(os.path.join(d, '*__' + b))
            if len(tw) == 1 and json.load(open(tw[0])).get('case', '').rstrip('/').endswith('/' + b[:-5]):
                os.makedirs(os.path.join(bk, 'old_format', 'e04_rot'), exist_ok=True); shutil.move(f, os.path.join(bk, 'old_format', 'e04_rot', b)); n += 1
            else: print('kept (no single twin of the same run):', b)
        print(f'retired {n} old-format duplicates')
    else: sys.exit(__doc__)
