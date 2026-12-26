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

  marks   per case and tied window: the pass the value comes from, target reached or not, pass-b run ended or not; cards "not settled"
          (amendment 2026-12-25c) -> results/round2/chain_<batch>/tied_marks.json
`diff` is refused (exit 2) unless a `run` has ended and the mirror tables are the ones it left. `score provisional` stores the score apart.
`diff` lists the header record (_meta / meta) of every table when it differs. One user of the mirror at a time: run, diff, marks and score take a
lock on <mirror>/mirror.lock and wait for it (R2_MIRROR_LOCK_HELD=1 in the environment: the caller holds it over several steps).
To build again (a new patch line): remove the mirror folder by hand, then `build`.

usage: python ops/r2_chain_mirror.py <batch> build | run [workers] | diff | marks | score [provisional] | status      |      python ops/r2_chain_mirror.py selftest"""
import csv, glob, hashlib, json, os, re, shutil, subprocess, sys, time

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
    ('ops/e07_batch.py', "        if r.returncode: open(o[:-5] + '.err', 'w').write(r.stderr[-3000:]); return None\n",      # amendment 2026-12-25c: the one line that is not a set line
     "        if r.returncode: open(o[:-5] + '.err', 'w').write(r.stderr[-3000:]); return None\n"
     "        if not os.path.exists(o): open(o[:-5] + '.nofaces', 'w').write(r.stdout[-600:]); return None   # a cage of one material has no material interface: the read method writes no file\n"),
    ('ops/collect_split.py', "SETS = ('physio_rot_split2', 'physio_rot_split3', 'physio_rot_split4')", f"SETS = ('physio_rot_split2', 'physio_rot_split3', 'physio_rot_split4', '{TS}', '{TS}_b', '{TS}_c')"),
    ('ops/collect_split.py', "ORDER = ('physio_rot_split4',", f"ORDER = ('{TS}_c', '{TS}_b', '{TS}', 'physio_rot_split4',"),
]
TABLES = ('results/method/fric/verdicts.json', 'results/method/fric/compare.json', 'results/method/fric/e07_verdicts.json', 'results/method/fric/compression_under_friction.json',
          'results/method/split/best_by_design_merged.json', 'results/method/split/comp_by_design_merged.json', 'results/method/split/verdict_classes_merged.json',
          'results/method/mu_req_field.csv', 'results/method/slipout/slipout_sheet.json')
RANK_FIELDS = {'shear_rank'}          # a rank over all designs: it moves when designs are added. NOT screening_rank of the slip-out sheet: that is the design's own tied value (audit D-20261225-9)
COPY = ('ops', 'methods', 'common', 'config.json', 'results/method', 'results/round2')
DIFF_RULE = '2026-12-25e'      # version of the difference check; `score` refuses a difference list made by another version (audit addendum 2026-12-25a: a list made before a correction must be made again)
HEADER = ('_meta', 'meta')
ALL_DESIGNS_KEYS = {           # top-level keys of a table that are a count or a statistic over ALL designs, or a list cut by such a statistic: they move when designs are added. Listed, never a stop.
    'results/method/fric/compression_under_friction.json': ('time', 'n_windows', 'n_errors', 'n_designs', 'friction_minus_tied', 'false_fail_candidates'),
}                              # false_fail_candidates: ops/fric_compression.py cuts that list with the smallest friction-minus-tied difference over all designs. Any other top-level key must be equal for the designs outside the batch.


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
        if t.count(new) == 1 and (t.count(old) == 0 or old in new):          # 2026-12-26, PI pending item 98 option A: the main line put the ten lines into the official programs; the mirror then holds them already
            done.append(dict(file=f, old=old, new=new, state='already in the official program')); continue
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


def lock(b):
    """one user of the mirror at a time (audit D-20261225-16): a second run, diff, marks or score waits here until the first has ended. The caller keeps the returned file open."""
    import fcntl
    f = open(os.path.join(mdir(b), 'mirror.lock'), 'w'); fcntl.flock(f, fcntl.LOCK_EX); return f


def run(b, workers='3'):
    m = mevo(b); log = os.path.join(odir(b), 'run.log'); os.makedirs(odir(b), exist_ok=True)
    if os.path.exists(os.path.join(odir(b), 'run_done.json')): os.remove(os.path.join(odir(b), 'run_done.json'))     # a stopped run leaves no done file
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


def meta_of(path):
    """the table's own header record (_meta / meta), or None"""
    if path.endswith('.csv'): return None
    j = json.load(open(path))
    return (j.get('_meta') if j.get('_meta') is not None else j.get('meta')) if isinstance(j, dict) else None


def top_level(path):
    """the top-level content of a dict table beside its per-design records and its header record: {key: value}; {} for a table that is itself {design: record}, a list, or a csv"""
    if path.endswith('.csv'): return {}
    j = json.load(open(path))
    if not isinstance(j, dict): return {}
    c = 'classes' if isinstance(j.get('classes'), dict) else ('rows' if isinstance(j.get('rows'), list) else ('designs' if isinstance(j.get('designs'), dict) else None))
    return {k: v for k, v in j.items() if k != c and k not in HEADER} if c else {}


def outside_part(v, drop):
    """the part of a top-level value that belongs to designs not in `drop`: a list of design ids, a list of records with a design, or a dict keyed by design ids (order kept); any other value whole"""
    isid = lambda x: isinstance(x, str) and re.fullmatch(r'p\d{3,}', x) is not None
    if isinstance(v, list) and v and all(isid(x) for x in v): return [x for x in v if x not in drop]
    if isinstance(v, list) and v and all(isinstance(x, dict) and 'design' in x for x in v): return [x for x in v if x['design'] not in drop]
    if isinstance(v, dict) and v and all(isid(k) for k in v): return {k: x for k, x in v.items() if k not in drop}
    return v


def top_cause(t, key, a, b, ids, shared):
    """why a top-level key of table t differs between the live value a and the mirror value b (amendment 2026-12-25b, made exact in 2026-12-25e)"""
    if outside_part(a, ids) == outside_part(b, ids): return 'rows of the batch only'
    if outside_part(a, ids | shared) == outside_part(b, ids | shared): return 'only designs that share a design signature with a case of the batch (pooled by ops/collect_split.py)'
    if key in ALL_DESIGNS_KEYS.get(t, ()): return 'a count or a statistic over all designs, or a list cut by one'
    return 'NOT EXPLAINED'


def outside_ids(v, drop, acc=None):
    """design ids outside `drop` that a top-level value names anywhere (for the difference list: which outside designs enter or leave a list; no value is printed)"""
    acc = set() if acc is None else acc
    if isinstance(v, str):
        if re.fullmatch(r'p\d{3,}', v) and v not in drop: acc.add(v)
    elif isinstance(v, dict):
        for k, x in v.items(): outside_ids(k, drop, acc); outside_ids(x, drop, acc)
    elif isinstance(v, list):
        for x in v: outside_ids(x, drop, acc)
    return acc


def explained(fields, live_record):
    """amendment 2026-12-25b: for a design that shares no signature with the batch every field must be equal, except a rank over all designs and an hp_
    column that the batch ADDED (the live record does not have it). Any other field, an hp_ column the live table already had included, is not explained."""
    return all(x in RANK_FIELDS or (x.startswith('hp_') and isinstance(live_record, dict) and x not in live_record) for x in fields)


def differs(a, b):
    """the top-level fields in which two records differ (a record that is not a dict is compared whole)"""
    if isinstance(a, dict) and isinstance(b, dict): return sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    return [] if a == b else ['(record)']


def tables_now(b): return {t: sha(os.path.join(mevo(b), t)) for t in TABLES if os.path.exists(os.path.join(mevo(b), t))}


def diff_tables(live_root, mirror_root, ids, sh):
    """the difference check on the tables under two folders -> ({table: record}, [stops]). ids = designs of the batch, sh = {archive design: batch case with the same design signature}"""
    tables = {}; stop = []; ids = set(ids); shared = set(sh)
    for t in TABLES:
        fl, fm = os.path.join(live_root, t), os.path.join(mirror_root, t)
        if not (os.path.exists(fl) and os.path.exists(fm)):      # a table that is not there cannot be compared: a stop, not a pass (audit addendum 2026-12-25a)
            tables[t] = dict(missing=True); stop.append(f"{t}: table missing in the {'live repository' if not os.path.exists(fl) else 'mirror'}"); continue
        L, M = by_design(fl), by_design(fm); rows = []
        for p in sorted(set(L) | set(M)):
            if p in ids: continue
            k = differs(L.get(p), M.get(p)) if p in L and p in M else ['(only in the live table)' if p in L else '(only in the mirror table)']
            if k: rows.append(dict(design=p, fields=k, cause=(f'shares its design signature with {sh[p]} of the batch (pooled by ops/collect_split.py)' if p in sh else
                                                              ('a rank over all designs, or an hp_ column that the batch added' if explained(k, L.get(p)) else 'NOT EXPLAINED'))))
        ml, mm = meta_of(fl), meta_of(fm)                      # the table's header record is listed, never dropped (it holds counts over all designs)
        md = ([dict(field=x, live=str(ml.get(x))[:160], mirror=str(mm.get(x))[:160]) for x in sorted(set(ml) | set(mm)) if ml.get(x) != mm.get(x)] if isinstance(ml, dict) and isinstance(mm, dict)
              else ([] if ml == mm else [dict(field='(header record)', live=str(ml)[:160], mirror=str(mm)[:160])]))
        tl, tm = top_level(fl), top_level(fm); top = []        # top-level content beside the per-design records (two tables have it and no header record): compared too
        for k in sorted(set(tl) | set(tm)):
            if tl.get(k) == tm.get(k) and (k in tl) == (k in tm): continue
            c = top_cause(t, k, tl.get(k), tm.get(k), ids, shared) if k in tl and k in tm else 'NOT EXPLAINED'; a, b = outside_ids(tl.get(k), ids), outside_ids(tm.get(k), ids)
            top.append(dict(key=k, cause=c, outside_designs_only_in_the_mirror_value=sorted(b - a), outside_designs_only_in_the_live_value=sorted(a - b)))
        tables[t] = dict(designs_outside=len([p for p in L if p not in ids]), designs_of_the_batch_in_the_mirror=len([p for p in M if p in ids]), differing=rows, header_record_differs=md, top_level_differs=top)
        stop += [f"{t}: {r['design']} {r['fields'][:4]}" for r in rows if r['cause'] == 'NOT EXPLAINED'] + [f"{t}: top-level key {x['key']}" for x in top if x['cause'] == 'NOT EXPLAINED']
    return tables, stop


def diff(b):
    m = mevo(b); out = dict(time=now(), batch=b, rule=DIFF_RULE, shared_signature=shared_signature(b))
    rd_ = os.path.join(odir(b), 'run_done.json')
    if not os.path.exists(rd_) or json.load(open(rd_))['tables'] != tables_now(b): print('diff refused: no run has ended, or the mirror tables are not the tables the last ended run left'); return 2
    out['tables'], stop = diff_tables(EVO, m, batch_ids(b), out['shared_signature'])
    out['passed'] = not stop; out['not_explained'] = stop
    out['tables_sha256_mirror'] = {t: sha(os.path.join(m, t)) for t in TABLES if os.path.exists(os.path.join(m, t))}
    dump(out, os.path.join(odir(b), 'outside_diff.json'))
    for t in ('results/method/fric/verdicts.json', 'results/method/mu_req_field.csv', 'results/method/split/verdict_classes_merged.json'):
        if os.path.exists(os.path.join(m, t)): shutil.copy2(os.path.join(m, t), os.path.join(odir(b), os.path.basename(t)))
    for t, v in out['tables'].items():
        print(f"{t}: " + ('MISSING' if v.get('missing') else f"outside {v['designs_outside']}, batch rows {v['designs_of_the_batch_in_the_mirror']}, differing {len(v['differing'])} {[(r['design'], r['cause'][:22]) for r in v['differing']][:6]}, "
                          f"header fields that differ {[x['field'] for x in v['header_record_differs']][:8]}, top-level keys that differ {[(x['key'], x['cause'][:30], x['outside_designs_only_in_the_mirror_value'][:6], x['outside_designs_only_in_the_live_value'][:6]) for x in v['top_level_differs']]}"))
    print('diff', 'PASSED' if not stop else f'FAILED: {stop[:6]}'); return 0 if not stop else 1


def score(b, label=None):
    """label 'provisional' (amendment 2026-12-25c): the score files go to work/round2/<batch>/score_provisional/ and the tables that were read to
    results/round2/chain_<batch>/provisional/; the regular files of the batch and its score marker are not written."""
    m = mevo(b); f = os.path.join(odir(b), 'outside_diff.json')
    if not os.path.exists(f): sys.exit('refused: run `diff` first')
    D = json.load(open(f))
    if D.get('rule') != DIFF_RULE: sys.exit(f'refused: the difference list was made by another version of the check ({D.get("rule")}, now {DIFF_RULE}); run `diff` again')
    if not D['passed'] or D['tables_sha256_mirror'] != {t: sha(os.path.join(m, t)) for t in TABLES if os.path.exists(os.path.join(m, t))}: sys.exit('refused: `diff` did not pass for the mirror tables as they are now')
    sync_batch(b); q = subprocess.run([sys.executable, 'ops/r2_round.py', 'score', b], cwd=m, capture_output=True, text=True); print(q.stdout[-3000:] + q.stderr[-1500:])
    if q.returncode: sys.exit(q.returncode)
    prov = label == 'provisional'; dst = os.path.join(EVO, 'work/round2', b, 'score_provisional') if prov else os.path.join(EVO, 'work/round2', b)
    for x in ('novelty.json', 'cards_scored.json', 'arms.json') + (() if prov else ('markers/score.done',)):
        s = os.path.join(m, 'work/round2', b, x)
        if os.path.exists(s): os.makedirs(os.path.dirname(os.path.join(dst, x)), exist_ok=True); shutil.copy2(s, os.path.join(dst, x))
    if prov:
        for t in ('verdicts.json', 'mu_req_field.csv', 'verdict_classes_merged.json', 'tied_marks.json', 'outside_diff.json'):
            if os.path.exists(os.path.join(odir(b), t)): os.makedirs(os.path.join(odir(b), 'provisional'), exist_ok=True); shutil.copy2(os.path.join(odir(b), t), os.path.join(odir(b), 'provisional', t))
    dump(dict(time=now(), batch=b, label=label or 'final', read_from='the mirror tables (results/round2/chain_%s/)' % b, commit=git('rev-parse', 'HEAD'), tables_sha256=D['tables_sha256_mirror']),
         os.path.join(odir(b), 'score_source_provisional.json' if prov else 'score_source.json'))


def marks(b):
    """per case of the batch and tied window: the pass the chain took its value from, whether the window reached the target moment, and whether a window that
    the retarget list of pass b names has an ended pass-b run (amendment 2026-12-25c, points c and d) -> results/round2/chain_<batch>/tied_marks.json"""
    m = mevo(b); C = json.load(open(os.path.join(EVO, 'work/round2', b, 'config.json'))); ts = C['sets']['tied_split']; al = os.path.join(PLAT, 'human_study/al_v2')
    best = json.load(open(os.path.join(m, 'results/method/split/best_by_design_merged.json'))); T = json.load(open(os.path.join(EVO, 'work/round2', b, 'designs.json')))['designs']
    ended = lambda log: os.path.exists(log) and any(k in open(log, errors='ignore').read()[-4000:] for k in ('N O R M A L', 'E R R O R'))
    need = {}
    for pas in ('b', 'c'):
        f = os.path.join(EVO, 'work/round2', b, 'retarget', f'need_{pas}.json')
        for r in (json.load(open(f))['rows'] if os.path.exists(f) else []): need.setdefault(r['case'], {})[pas] = sorted(r['need'])
    pass_of = lambda src: next((k for k, sfx in (('c', ts + '_c/'), ('b', ts + '_b/'), ('1', ts + '/')) if (src or '').startswith(sfx)), 'other: ' + str(src))
    cases = {}
    for d in T:
        for h, p in d['case_ids'].items():
            w = {wn: dict(value_from_pass=pass_of(r.get('source')), target_reached=r.get('target_reached')) for wn, r in (best.get(p) or {}).items() if isinstance(r, dict) and 'source' in r}
            open_b = [wn for wn in need.get(p, {}).get('b', []) if not any(ended(x) for x in glob.glob(os.path.join(al, ts + '_b', p + '*', 'w_' + wn, 'case.log')))]
            cases[p] = dict(design=d['design'], arm=d['arm'], height=h, windows=w, listed_for_pass_b=need.get(p, {}).get('b', []), listed_for_pass_c=need.get(p, {}).get('c'),
                            pass_b_not_ended=open_b, short_of_target=sorted(wn for wn, x in w.items() if x['target_reached'] is False))
    by = {d['design']: d for d in T}; cards = []
    for d in T:
        if d['design'] + 't' in by:
            ps = [d['case_ids'].get('0.5')] + list(by[d['design'] + 't']['case_ids'].values())
            cards.append(dict(design=d['design'], twin=d['design'] + 't', cases=ps, not_settled=any(cases[p]['pass_b_not_ended'] for p in ps if p in cases),
                              pass_b_listed={p: bool(cases[p]['listed_for_pass_b']) for p in ps if p in cases}))
    out = dict(time=now(), batch=b, retarget_done=os.path.exists(os.path.join(EVO, 'work/round2', b, 'retarget', 'final.json')), cases=cases, cards=cards,
               counts=dict(cases=len(cases), cases_with_a_window_short_of_target=sum(bool(c['short_of_target']) for c in cases.values()),
                           cases_with_pass_b_not_ended=sum(bool(c['pass_b_not_ended']) for c in cases.values()), cards_not_settled=sum(c['not_settled'] for c in cards)))
    dump(out, os.path.join(odir(b), 'tied_marks.json')); print(json.dumps(out['counts']))


def selftest():
    """the rule of `diff`: first the field rule on made-up records, then the whole check (diff_tables) on stand-in tables in the layouts of the real ones"""
    live = dict(design='p001', mu_req_max='0.12', shear_rank='7', hp_E_soft='5.15', screening_rank=dict(value=0.12))
    T = [('a rank over all designs is explained', ['shear_rank'], live, True),
         ('the tied value record of the slip-out sheet is NOT a rank', ['screening_rank'], live, False),
         ('an hp_ column that the live table did not have is explained', ['hp_new_gene'], live, True),
         ('an hp_ column that the live table already had is NOT explained', ['hp_E_soft'], live, False),
         ('a rank together with a value field is NOT explained', ['shear_rank', 'mu_req_max'], live, False),
         ('a record that is not a dict and differs is NOT explained', ['(record)'], [dict(set='x')], False),
         ('a design only in one table is NOT explained', ['(only in the mirror table)'], None, False)]
    rows = [dict(check=n, got=explained(k, r), want=w, ok=explained(k, r) == w) for n, k, r, w in T]
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        f = os.path.join(d, 't.json'); json.dump(dict(_meta=dict(n=149), rows=[]), open(f, 'w')); g = os.path.join(d, 'u.json'); json.dump(dict(meta=dict(n=170), designs={}), open(g, 'w'))
        rows.append(dict(check='the header record of a table is read (_meta and meta)', got=[meta_of(f), meta_of(g)], want=[dict(n=149), dict(n=170)], ok=meta_of(f) == dict(n=149) and meta_of(g) == dict(n=170)))
    # the whole check (diff_tables) on stand-in tables in the layouts of the real ones: batch = p900, p901; p002 shares a signature with p901; p001, p003, p004 are outside
    def stand_in(root, mirror, **ch):
        w = lambda rel, o: (os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True), json.dump(o, open(os.path.join(root, rel), 'w')))
        old_ = ['p001', 'p002', 'p003', 'p004']; ids_ = old_ + (['p900', 'p901'] if mirror else []); pooled = mirror and 'p002'
        rec = lambda p: dict(verdict='holds', value=(2.0 if p == pooled else 1.0))
        w('results/method/fric/verdicts.json', dict({p: rec(p) for p in ids_ if p != 'p004'}, _meta=dict(generated='m' if mirror else 'l')))
        w('results/method/fric/compare.json', [dict(design=p, window='flexion', set='s') for p in ids_ if p != 'p004'])
        w('results/method/fric/e07_verdicts.json', dict(meta=dict(metric='x'), designs={p: dict(flag=False) for p in ids_ if p != 'p004'}))
        cand = [dict(design='p004', cls='c')] + ([dict(design='p003', cls='c')] if mirror else [])
        w('results/method/fric/compression_under_friction.json', dict(time='m' if mirror else 'l', rule='r', limits=dict(sustained=1), n_windows=len(ids_), n_errors=0, n_designs=len(ids_), pass_list=dict(n=1, holds=['p001']),
          friction_minus_tied=dict(min=-0.5 if mirror else 0.1), all_designs_not_holding=ch.get('not_holding', ['p003'] + (['p900'] if mirror else [])), false_fail_candidates=dict(margin_sustained=-0.5 if mirror else 0.1, candidates=cand),
          designs={p: rec(p) for p in ids_ if p != 'p004'}, windows=[dict(design=p, window='flexion', sustained=(0.3 if p == pooled else 0.2)) for p in ids_ if p != 'p004']))
        w('results/method/split/best_by_design_merged.json', {p: rec(p) for p in ids_}); w('results/method/split/comp_by_design_merged.json', {p: rec(p) for p in ids_})
        w('results/method/split/verdict_classes_merged.json', dict(classes={'PASS': ['p001'], 'DESIGN/x': ['p002', 'p003', 'p004'] + (['p900', 'p901'] if mirror else [])}, pass_scope_note='n', rejected_windows={},
          friction_grey=ch.get('grey', ['p003']), shear_ranking=[dict(design=p, v=len(p)) for p in (['p900'] if mirror else []) + ch.get('order', ['p003', 'p001', 'p002'])]))      # a record of the ranking list holds the design's own values, no position
        w('results/method/slipout/slipout_sheet.json', dict(_meta=dict(n=len(ids_)), rows=[dict(design=p, **rec(p)) for p in ids_]))
        with open(os.path.join(root, 'results/method/mu_req_field.csv'), 'w') as fh: fh.write('design,mu_req_max,shear_rank\n' + ''.join(f'{p},0.1,{i + (2 if mirror else 0)}\n' for i, p in enumerate(old_)) + ('p900,0.2,0\np901,0.2,1\n' if mirror else ''))
    def case(name, want_pass, want_stop='', drop=None, **ch):
        with tempfile.TemporaryDirectory() as d:
            lv, mr = os.path.join(d, 'live'), os.path.join(d, 'mirror'); stand_in(lv, False); stand_in(mr, True, **ch)
            if drop: os.remove(os.path.join(mr, drop))
            tb, st = diff_tables(lv, mr, ['p900', 'p901'], {'p002': 'p901'}); ok = (not st) == want_pass and (want_pass or any(want_stop in x for x in st))
            rows.append(dict(check=name, got=st[:3], want='pass' if want_pass else f'stop naming {want_stop}', ok=ok)); return tb
    tb = case('whole check on stand-in tables: batch rows, the shared-signature design, ranks, counts and the cut list pass', True)
    cu = {x['key']: x for x in tb['results/method/fric/compression_under_friction.json']['top_level_differs']}
    rows.append(dict(check='the list cut by a statistic over all designs is LISTED with the outside design that entered it', got=cu.get('false_fail_candidates'), want='p003 named', ok=cu.get('false_fail_candidates', {}).get('outside_designs_only_in_the_mirror_value') == ['p003'] and cu['false_fail_candidates']['cause'].startswith('a count')))
    rows.append(dict(check='a top-level list that differs by batch rows only, and one that differs by the shared-signature design only, are told apart', got=[cu.get('all_designs_not_holding', {}).get('cause'), cu.get('windows', {}).get('cause')], want='batch only / shared signature',
                     ok=cu.get('all_designs_not_holding', {}).get('cause') == 'rows of the batch only' and cu.get('windows', {}).get('cause', '').startswith('only designs that share')))
    case('a table missing in the mirror stops the check', False, 'table missing in the mirror', drop='results/method/fric/verdicts.json')
    case('an outside design that enters a top-level list of the class table stops the check', False, 'top-level key friction_grey', grey=['p003', 'p001'])
    case('an outside design that leaves a top-level list which is not a statistic over all designs stops the check', False, 'top-level key all_designs_not_holding', not_holding=['p900'])
    case('outside designs in another order in the ranking list of the class table stop the check', False, 'top-level key shear_ranking', order=['p001', 'p003', 'p002'])
    res = dict(time=now(), program='ops/r2_chain_mirror.py', checks=rows, passed=sum(r['ok'] for r in rows), of=len(rows)); res['pass'] = res['passed'] == res['of']
    dump(res, os.path.join(EVO, 'results/round2/mirror_selftest.json'))
    for r in rows: print(('PASS ' if r['ok'] else 'FAIL ') + r['check'])
    print(f"{res['passed']} of {res['of']}"); return res['pass']


if __name__ == '__main__':
    if sys.argv[1:2] == ['selftest']: sys.exit(0 if selftest() else 1)
    if len(sys.argv) < 3 or sys.argv[2] not in ('build', 'run', 'diff', 'marks', 'score', 'status'): sys.exit(__doc__.split('usage:')[1])
    b, c = sys.argv[1], sys.argv[2]
    _lk = lock(b) if c in ('run', 'diff', 'marks', 'score') and os.path.exists(mdir(b)) and not os.environ.get('R2_MIRROR_LOCK_HELD') else None      # R2_MIRROR_LOCK_HELD: the caller (ops/r2_finish.py) holds the lock over several steps
    if c == 'build': build(b)
    elif c == 'run': run(b, sys.argv[3] if len(sys.argv) > 3 else '3')
    elif c == 'diff': sys.exit(diff(b))
    elif c == 'marks': marks(b)
    elif c == 'score': score(b, sys.argv[3] if len(sys.argv) > 3 else None)
    else: print(dict(mirror=os.path.exists(mevo(b)), build=os.path.exists(os.path.join(odir(b), 'build.json')), run_done=os.path.exists(os.path.join(odir(b), 'run_done.json')), shared_signature=shared_signature(b)))
