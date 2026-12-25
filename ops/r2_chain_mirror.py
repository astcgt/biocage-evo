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


def explained(fields, live_record):
    """amendment 2026-12-25b: for a design that shares no signature with the batch every field must be equal, except a rank over all designs and an hp_
    column that the batch ADDED (the live record does not have it). Any other field, an hp_ column the live table already had included, is not explained."""
    return all(x in RANK_FIELDS or (x.startswith('hp_') and isinstance(live_record, dict) and x not in live_record) for x in fields)


def differs(a, b):
    """the top-level fields in which two records differ (a record that is not a dict is compared whole)"""
    if isinstance(a, dict) and isinstance(b, dict): return sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    return [] if a == b else ['(record)']


def tables_now(b): return {t: sha(os.path.join(mevo(b), t)) for t in TABLES if os.path.exists(os.path.join(mevo(b), t))}


def diff(b):
    m = mevo(b); ids = set(batch_ids(b)); sh = shared_signature(b); out = dict(time=now(), batch=b, shared_signature=sh, tables={}); stop = []
    rd_ = os.path.join(odir(b), 'run_done.json')
    if not os.path.exists(rd_) or json.load(open(rd_))['tables'] != tables_now(b): print('diff refused: no run has ended, or the mirror tables are not the tables the last ended run left'); return 2
    for t in TABLES:
        fl, fm = os.path.join(EVO, t), os.path.join(m, t)
        if not (os.path.exists(fl) and os.path.exists(fm)): out['tables'][t] = dict(missing=True); continue
        L, M = by_design(fl), by_design(fm); rows = []
        for p in sorted(set(L) | set(M)):
            if p in ids: continue
            k = differs(L.get(p), M.get(p)) if p in L and p in M else ['(only in the live table)' if p in L else '(only in the mirror table)']
            if k: rows.append(dict(design=p, fields=k, cause=(f'shares its design signature with {sh[p]} of the batch (pooled evidence / replicate rules of the chain)' if p in sh else
                                                              ('a rank over all designs, or an hp_ column that the batch added' if explained(k, L.get(p)) else 'NOT EXPLAINED'))))
        ml, mm = meta_of(fl), meta_of(fm)                      # the table's header record is listed, never dropped (it holds counts over all designs)
        md = ([dict(field=x, live=str(ml.get(x))[:160], mirror=str(mm.get(x))[:160]) for x in sorted(set(ml) | set(mm)) if ml.get(x) != mm.get(x)] if isinstance(ml, dict) and isinstance(mm, dict)
              else ([] if ml == mm else [dict(field='(header record)', live=str(ml)[:160], mirror=str(mm)[:160])]))
        out['tables'][t] = dict(designs_outside=len([p for p in L if p not in ids]), designs_of_the_batch_in_the_mirror=len([p for p in M if p in ids]), differing=rows, header_record_differs=md)
        stop += [f"{t}: {r['design']} {r['fields'][:4]}" for r in rows if r['cause'] == 'NOT EXPLAINED']
    out['passed'] = not stop; out['not_explained'] = stop
    out['tables_sha256_mirror'] = {t: sha(os.path.join(m, t)) for t in TABLES if os.path.exists(os.path.join(m, t))}
    dump(out, os.path.join(odir(b), 'outside_diff.json'))
    for t in ('results/method/fric/verdicts.json', 'results/method/mu_req_field.csv', 'results/method/split/verdict_classes_merged.json'):
        if os.path.exists(os.path.join(m, t)): shutil.copy2(os.path.join(m, t), os.path.join(odir(b), os.path.basename(t)))
    for t, v in out['tables'].items(): print(f"{t}: " + ('missing' if v.get('missing') else f"outside {v['designs_outside']}, batch rows {v['designs_of_the_batch_in_the_mirror']}, differing {[(r['design'], r['cause'][:22]) for r in v['differing']][:8]}, header fields that differ {[x['field'] for x in v['header_record_differs']][:8]}"))
    print('diff', 'PASSED' if not stop else f'FAILED: {stop[:6]}'); return 0 if not stop else 1


def score(b, label=None):
    """label 'provisional' (amendment 2026-12-25c): the score files go to work/round2/<batch>/score_provisional/ and the tables that were read to
    results/round2/chain_<batch>/provisional/; the regular files of the batch and its score marker are not written."""
    m = mevo(b); f = os.path.join(odir(b), 'outside_diff.json')
    if not os.path.exists(f): sys.exit('refused: run `diff` first')
    D = json.load(open(f))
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
    """the rule of `diff` for a design outside the batch, on made-up records (no mirror, no table)"""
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
