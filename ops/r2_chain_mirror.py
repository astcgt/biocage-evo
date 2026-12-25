#!/usr/bin/env python
"""Round 2: run the verdict chain for a batch in a MIRROR of this repository (registration amendment results/round2/prereg_amendment_2026-12-25b.json).

Why a mirror: the registered class of a design is its final class under the verdict chain in force. The chain programs name their run sets in the
source, so the round-2 sets must be added. The live result tables (results/method/) are the production record of the archive designs; adding
round 2 there can change the record of archive designs that share a design signature with a round-2 replicate. This program therefore leaves the
live programs and the live tables alone: it copies them, adds the round-2 sets to the copy by the patch below, runs the chain there, and lists
every difference for designs outside the batch.

  build   copy ops/, methods/, common/, config.json, results/method/, results/round2/ and the batch folder into <parent>/r2_chain_mirror_<batch>/biocage-evo
          (times kept, so the chain's "read-out older than its read program" tests behave as in the live tree), link the platform repository beside
          it, apply PATCH (each old text must occur exactly once), record the commit, the patch and the live state in results/round2/chain_<batch>/build.json.
          Refused when the live chain tables differ from the commit (a difference could then not be put down to round 2).
  run     in the mirror: fric_compare.py, e07_batch.py, replicate_agreement.py (the live record's sets + the round-2 window set), verdict_chain.sh.
          Incremental (stored read-outs are kept): run it again after more runs have ended. Log results/round2/chain_<batch>/run.log (appended).
  diff    live tables against mirror tables for every design outside the batch -> results/round2/chain_<batch>/outside_diff.json; copies the mirror's
          verdicts.json, mu_req_field.csv, verdict_classes_merged.json there. Exit 1 when a design that shares no signature with the batch differs
          in a field that is not a rank or a count over all designs.
  score   copy this line's round programs (ops/r2_*.py, alloc_case_ids.py) and the batch folder's tracked inputs into the mirror again, run
          `r2_round.py score <batch>` there (it reads the mirror tables), and copy novelty.json, cards_scored.json, arms.json and the score marker back
          into the batch folder unchanged. Refused unless `diff` has passed for the tables as they are now.
It starts no solver and edits no file of the live chain.

usage: python ops/r2_chain_mirror.py <batch> build | run [workers] | diff | score | status"""
import csv, glob, hashlib, json, os, shutil, subprocess, sys, time

EVO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLAT = os.path.join(os.path.dirname(EVO), 'biocage_simulation_test_oct2026')
INS, WIN, TS = 'pilot_mu03_r2G', 'pilot_mu03_r2GrN', 'r2_tied_split'
PATCH = [   # (file, old text, new text): old must occur exactly once in the file of the commit
    ('ops/fric_compare.py', "'pilot_mu03rN', 'pilot_mu03GrN', 'pilot_mu03r', 'pilot_mu03Gr')   # physio_relG (PI 2026-11-10, issue 2 option a)",
     f"'pilot_mu03rN', 'pilot_mu03GrN', 'pilot_mu03r', 'pilot_mu03Gr', '{WIN}')   # physio_relG (PI 2026-11-10, issue 2 option a)"),
    ('ops/fric_compare.py', "MU03_SETS = ('pilot_mu03rN', 'pilot_mu03GrN', 'pilot_mu03r', 'pilot_mu03Gr')", f"MU03_SETS = ('pilot_mu03rN', 'pilot_mu03GrN', 'pilot_mu03r', 'pilot_mu03Gr', '{WIN}')"),
    ('ops/fric_compare.py', "NEWTON_SETS = ('pilot_mu03rN', 'pilot_mu03GrN');", f"NEWTON_SETS = ('pilot_mu03rN', 'pilot_mu03GrN', '{WIN}');"),
    ('ops/fric_compare.py', "PROCESS['pilot_mu03r'] = PROCESS['physio_fric5'];",
     f"PROCESS['{WIN}'] = PROCESS['physio_relG']; WINDOW_LAW['{WIN}'] = 'stick memory (patch 6+7)'; WINDOW_DRIVE['{WIN}'] = WINDOW_DRIVE['physio_fric5r']; PROCESS['pilot_mu03r'] = PROCESS['physio_fric5'];"),
    ('ops/fric_compare.py', "'pilot_mu03rN', 'pilot_mu03GrN', 'pilot_mu03r', 'pilot_mu03Gr')   # stick-memory-law sets", f"'pilot_mu03rN', 'pilot_mu03GrN', 'pilot_mu03r', 'pilot_mu03Gr', '{WIN}')   # stick-memory-law sets"),
    ('ops/e07_batch.py', "'pilot_g56Grdt', 'pilot_g56Gr', 'pilot_rel49Gr'); RANK", f"'pilot_g56Grdt', 'pilot_g56Gr', 'pilot_rel49Gr', '{WIN}'); RANK"),
    ('ops/e07_batch.py', "'pilot_mu03Gr', 'pilot_g56Grdt', 'pilot_g56Gr', 'pilot_rel49Gr') else 'absolute rigid joint", f"'pilot_mu03Gr', 'pilot_g56Grdt', 'pilot_g56Gr', 'pilot_rel49Gr', '{WIN}') else 'absolute rigid joint"),
    ('ops/collect_split.py', "SETS = ('physio_rot_split2', 'physio_rot_split3', 'physio_rot_split4')", f"SETS = ('physio_rot_split2', 'physio_rot_split3', 'physio_rot_split4', '{TS}', '{TS}_b', '{TS}_c')"),
    ('ops/collect_split.py', "ORDER = ('physio_rot_split4',", f"ORDER = ('{TS}_c', '{TS}_b', '{TS}', 'physio_rot_split4',"),
]
TABLES = ('results/method/fric/verdicts.json', 'results/method/fric/compare.json', 'results/method/fric/e07_verdicts.json', 'results/method/fric/compression_under_friction.json',
          'results/method/split/best_by_design_merged.json', 'results/method/split/comp_by_design_merged.json', 'results/method/split/verdict_classes_merged.json',
          'results/method/mu_req_field.csv', 'results/method/slipout/slipout_sheet.json')
RANK_FIELDS = {'shear_rank', 'screening_rank'}          # a rank over all designs: it moves when designs are added
COPY = ('ops', 'methods', 'common', 'config.json', 'results/method', 'results/round2')


def mdir(b): return os.path.join(os.path.dirname(EVO), f'r2_chain_mirror_{b}')
def mevo(b): return os.path.join(mdir(b), 'biocage-evo')
def odir(b): return os.path.join(EVO, 'results/round2', f'chain_{b}')
def now(): return time.strftime('%Y-%m-%d %H:%M:%S')
def sha(p): return hashlib.sha256(open(p, 'rb').read()).hexdigest()
def git(*a): return subprocess.run(['git'] + list(a), cwd=EVO, capture_output=True, text=True).stdout.strip()
def dump(o, p): os.makedirs(os.path.dirname(p), exist_ok=True); json.dump(o, open(p, 'w'), indent=1, ensure_ascii=False)


def batch_ids(b):
    T = json.load(open(os.path.join(EVO, 'work/round2', b, 'designs.json')))
    return sorted({p for d in T['designs'] for p in d['case_ids'].values()})


def shared_signature(b):
    """designs outside the batch whose design signature (collect_split.py signature()) equals that of a case of the batch, with the case"""
    AL = os.path.join(PLAT, 'human_study/al_v2'); key = ('E_hard', 'E_soft', 'theta', 'sig_hard', 'sig_soft', 'nu_soft', 'cage_mat'); ids = set(batch_ids(b)); sig = {}
    for f in sorted(glob.glob(os.path.join(AL, '*/p[0-9][0-9][0-9]*/case.json'))):
        q = os.path.basename(os.path.dirname(f))[:4]
        if q in sig or 'invalid' in f or 'degr' in f: continue
        try: p = json.load(open(f)).get('params', {})
        except ValueError: continue
        sig[q] = json.dumps([os.path.basename(p.get('cage_npz', '')), *(p.get(k) for k in key)], sort_keys=True)
    mine = {sig[q]: q for q in ids if q in sig}
    return {q: mine[s] for q, s in sig.items() if q not in ids and s in mine}


def build(b):
    m = mevo(b)
    if os.path.exists(mdir(b)): sys.exit(f'{mdir(b)} exists: build was already run (remove the folder by hand to build again)')
    dirty = git('status', '--porcelain', '--', 'results/method', 'ops/fric_compare.py', 'ops/e07_batch.py', 'ops/collect_split.py', 'ops/replicate_agreement.py', 'ops/verdict_chain.sh', 'methods', 'common')
    if dirty: sys.exit('refused: the live chain programs or tables differ from the commit:\n' + dirty[:800])
    os.makedirs(m)
    for c in COPY:
        os.makedirs(os.path.dirname(os.path.join(m, c)), exist_ok=True)
        subprocess.run(['cp', '-a', os.path.join(EVO, c), os.path.join(m, c)], check=True)
    os.makedirs(os.path.join(m, 'work/round2')); sync_batch(b)
    os.symlink(PLAT, os.path.join(mdir(b), 'biocage_simulation_test_oct2026'))
    done = []
    for f, old, new in PATCH:
        p = os.path.join(m, f); t = open(p).read(); st = os.stat(p)
        if t.count(old) != 1: sys.exit(f'patch refused: {f}: the old text occurs {t.count(old)} times: {old[:80]}')
        open(p, 'w').write(t.replace(old, new)); os.utime(p, (st.st_atime, st.st_mtime))          # the file time is kept: a patched program must not make every stored read-out look old
        done.append(dict(file=f, old=old, new=new))
    dump(dict(time=now(), batch=b, mirror=mdir(b), commit=git('rev-parse', 'HEAD'), live_tables_equal_commit=True, patch=done,
              program_sha256_live={f: sha(os.path.join(EVO, f)) for f in sorted({x[0] for x in PATCH})}, program_sha256_mirror={f: sha(os.path.join(m, f)) for f in sorted({x[0] for x in PATCH})},
              table_sha256_live={t: sha(os.path.join(EVO, t)) for t in TABLES if os.path.exists(os.path.join(EVO, t))}), os.path.join(odir(b), 'build.json'))
    print(f'mirror built: {m}; {len(done)} patch lines; record {os.path.relpath(odir(b), EVO)}/build.json')


def sync_batch(b):
    """this line's round programs and the batch folder (without role sessions and harness logs) into the mirror again"""
    m = mevo(b)
    for f in sorted(glob.glob(os.path.join(EVO, 'ops/r2_*.py'))) + [os.path.join(EVO, 'ops/alloc_case_ids.py')]: shutil.copy2(f, os.path.join(m, 'ops', os.path.basename(f)))
    subprocess.run(['rsync', '-a', '--delete', '--exclude', 'sessions', '--exclude', 'autopilot', '--exclude', 'retarget', '--exclude', '*.log', '--exclude', '*.out',
                    os.path.join(EVO, 'work/round2', b) + '/', os.path.join(m, 'work/round2', b) + '/'], check=True)
    subprocess.run(['rsync', '-a', os.path.join(EVO, 'results/round2') + '/', os.path.join(m, 'results/round2') + '/'], check=True)


def run(b, workers='3'):
    m = mevo(b); log = os.path.join(odir(b), 'run.log'); os.makedirs(odir(b), exist_ok=True)
    live_sets = json.load(open(os.path.join(EVO, 'results/method/fric/replicate_agreement.json')))['sets']
    steps = [[sys.executable, 'ops/fric_compare.py', workers], [sys.executable, 'ops/e07_batch.py', workers], [sys.executable, 'ops/replicate_agreement.py'] + list(live_sets) + [WIN], ['bash', 'ops/verdict_chain.sh', workers]]
    with open(log, 'a') as L:
        L.write(f'{now()} RUN START batch {b} workers {workers}\n'); L.flush()
        for s in steps:
            t0 = time.time(); q = subprocess.run(s, cwd=m, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            L.write(f'{now()} {" ".join(s[1:3])} rc {q.returncode} {time.time() - t0:.0f} s\n' + '\n'.join('    ' + x[:300] for x in q.stdout.splitlines()[-12:]) + '\n'); L.flush()
            if q.returncode: L.write(f'{now()} RUN STOPPED rc {q.returncode}\n'); print(f'stopped at {" ".join(s[1:3])} rc {q.returncode}; see {log}'); sys.exit(1)
        L.write(f'{now()} RUN DONE\n')
    dump(dict(time=now(), tables={t: sha(os.path.join(m, t)) for t in TABLES if os.path.exists(os.path.join(m, t))}), os.path.join(odir(b), 'run_done.json')); print('run done')


def by_design(path):
    """{design: record} of one chain table, whatever its layout"""
    if path.endswith('.csv'): return {r['design']: r for r in csv.DictReader(open(path))}
    j = json.load(open(path))
    if isinstance(j, list):
        out = {}
        for r in j: out.setdefault(r['design'], []).append(r)
        return out
    if 'classes' in j and isinstance(j['classes'], dict): return {p: c for c, ps in j['classes'].items() for p in ps}
    if 'rows' in j and isinstance(j['rows'], list): return {r['design']: r for r in j['rows']}
    if 'designs' in j and isinstance(j['designs'], dict): return j['designs']
    return {k: v for k, v in j.items() if not k.startswith('_')}


def differs(a, b):
    """the top-level fields in which two records differ (a record that is not a dict is compared whole)"""
    if isinstance(a, dict) and isinstance(b, dict): return sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    return [] if a == b else ['(record)']


def diff(b):
    m = mevo(b); ids = set(batch_ids(b)); sh = shared_signature(b); out = dict(time=now(), batch=b, shared_signature=sh, tables={}); stop = []
    for t in TABLES:
        fl, fm = os.path.join(EVO, t), os.path.join(m, t)
        if not (os.path.exists(fl) and os.path.exists(fm)): out['tables'][t] = dict(missing=True); continue
        L, M = by_design(fl), by_design(fm); rows = []
        for p in sorted(set(L) | set(M)):
            if p in ids: continue
            k = differs(L.get(p), M.get(p)) if p in L and p in M else ['(only in the live table)' if p in L else '(only in the mirror table)']
            if k: rows.append(dict(design=p, fields=k, cause=(f'shares its design signature with {sh[p]} of the batch (pooled evidence / replicate rules of the chain)' if p in sh else
                                                              ('a rank or a count over all designs' if all(x in RANK_FIELDS or x.startswith('hp_') for x in k) else 'NOT EXPLAINED'))))
        out['tables'][t] = dict(designs_outside=len([p for p in L if p not in ids]), designs_of_the_batch_in_the_mirror=len([p for p in M if p in ids]), differing=rows)
        stop += [f"{t}: {r['design']} {r['fields'][:4]}" for r in rows if r['cause'] == 'NOT EXPLAINED']
    out['passed'] = not stop; out['not_explained'] = stop
    out['tables_sha256_mirror'] = {t: sha(os.path.join(m, t)) for t in TABLES if os.path.exists(os.path.join(m, t))}
    dump(out, os.path.join(odir(b), 'outside_diff.json'))
    for t in ('results/method/fric/verdicts.json', 'results/method/mu_req_field.csv', 'results/method/split/verdict_classes_merged.json'):
        if os.path.exists(os.path.join(m, t)): shutil.copy2(os.path.join(m, t), os.path.join(odir(b), os.path.basename(t)))
    for t, v in out['tables'].items(): print(f"{t}: " + ('missing' if v.get('missing') else f"outside {v['designs_outside']}, batch rows {v['designs_of_the_batch_in_the_mirror']}, differing {[(r['design'], r['cause'][:22]) for r in v['differing']][:8]}"))
    print('diff', 'PASSED' if not stop else f'FAILED: {stop[:6]}'); return 0 if not stop else 1


def score(b):
    m = mevo(b); f = os.path.join(odir(b), 'outside_diff.json')
    if not os.path.exists(f): sys.exit('refused: run `diff` first')
    D = json.load(open(f))
    if not D['passed'] or D['tables_sha256_mirror'] != {t: sha(os.path.join(m, t)) for t in TABLES if os.path.exists(os.path.join(m, t))}: sys.exit('refused: `diff` did not pass for the mirror tables as they are now')
    sync_batch(b); q = subprocess.run([sys.executable, 'ops/r2_round.py', 'score', b], cwd=m, capture_output=True, text=True); print(q.stdout[-3000:] + q.stderr[-1500:])
    if q.returncode: sys.exit(q.returncode)
    for x in ('novelty.json', 'cards_scored.json', 'arms.json', 'markers/score.done'):
        s = os.path.join(m, 'work/round2', b, x)
        if os.path.exists(s): shutil.copy2(s, os.path.join(EVO, 'work/round2', b, x))
    dump(dict(time=now(), batch=b, read_from='the mirror tables (results/round2/chain_%s/)' % b, commit=git('rev-parse', 'HEAD'), tables_sha256=D['tables_sha256_mirror']), os.path.join(odir(b), 'score_source.json'))


if __name__ == '__main__':
    if len(sys.argv) < 3 or sys.argv[2] not in ('build', 'run', 'diff', 'score', 'status'): sys.exit(__doc__.split('usage:')[1])
    b, c = sys.argv[1], sys.argv[2]
    if c == 'build': build(b)
    elif c == 'run': run(b, sys.argv[3] if len(sys.argv) > 3 else '3')
    elif c == 'diff': sys.exit(diff(b))
    elif c == 'score': score(b)
    else: print(dict(mirror=os.path.exists(mevo(b)), build=os.path.exists(os.path.join(odir(b), 'build.json')), run_done=os.path.exists(os.path.join(odir(b), 'run_done.json')), shared_signature=shared_signature(b)))
