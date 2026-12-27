"""Round driver of the design evolution, round 2 (docs/ROUND2_ARCHITECTURE.md; results/round2/prereg.json and amendments; PI 2026-12-23).
One batch = one round. Every step writes a marker in work/round2/<batch>/markers/ and is skipped when its marker exists, so a
round that stops (usage limit, restart) goes on from the last finished step with the same command.

  init <batch> --round N     the frozen configuration of the round: set names, heights, seeds, cues, models, material genes of grammar designs
  arm-a                      arm A: ops/propose_round.py recomputed (needs h37 R23 PASS, friction coefficient 0.3)
  arm-r                      arm R: random grammar draws until N build at BOTH heights (refusals counted), no language model
  arm-b                      arm B + audit lane: ops/r2_ideation.py (naive -> tagger -> cap -> senior -> mentor -> compile -> lot -> audit)
  merge                      one proposal file for the round, with the SHA-256 of every source file (proposal provenance)
  ids                        case ids pNNN: ops/alloc_case_ids.py (the only place that hands them out)
  designs                    design.json per design (ops/r2_eval.py) + the round's design table designs.json
  build                      decks: tied screening (every design, twins included) and friction (every design but the twins), platform runner h63
  refresh                    h24 again for built cases whose preflight went stale before their start (a launch fingerprint file changed)
  pump [--go] [--max N]      lanes: tied screening first, friction after it; one lane per design; starts what fits (free cores, a card without a
                             process, order 3 5 4 1 6, never 0 or 2). Without --go it prints the plan. Call it again to start the next lanes.
  gpufe [--go]               the same window decks on gpufe (I/O check and screening study only: restriction R04, never a verdict input)
  read                       evaluation records of every finished window (ops/r2_eval.py read; backend febio_cudss)
  score                      program judges: novelty, experiment cards, arm metrics (ops/r2_score.py)
  check                      process checks of the round: proposal provenance, cards stamped before the first start, isolation of the naive / tagger processes
  status                     markers, lanes, counts
  selftest                   plumbing test of the steps above with a stand-in role program and a private id table (no deck, no run)

usage: python ops/r2_round.py <step> <batch> [options]      |      python ops/r2_round.py selftest
The verdict (class of a design) is NOT made here: it comes from the platform's verdict chain after the round's sets are added to its
set lists (the 11 lines the platform runner prints with `plan`). `score arms` reads the chain's tables and nothing else.
"""
import os, sys, json, glob, time, hashlib, subprocess, shutil, argparse, re
import numpy as np

EVO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(EVO, 'ops'))
PLAT = os.path.join(os.path.dirname(EVO), 'biocage_simulation_test_oct2026')
AL = 'human_study/al_v2'; H63 = os.path.join(PLAT, 'scripts/5_compute/h63_new_design_runner.py')
GPU_ORDER, GPU_NEVER, QUOTA = [3, 5, 4, 1, 6], [0, 2], 32                # account rule: a card without a process first, in this order; cards 0 and 2 never; 32 cores
ARM_TURN = ('R', 'B', 'A', 'audit')                                      # lane order: one design of each arm in turn (no arm gets the cards first)


def bdir(b): return os.path.join(EVO, 'work/round2', b)
def now(): return time.strftime('%Y-%m-%dT%H:%M:%S')
def rd(p): return json.load(open(p))
def sha_file(p): return hashlib.sha256(open(p, 'rb').read()).hexdigest()
def rel(p): return os.path.relpath(p, EVO)


def dump(obj, path):
    os.makedirs(os.path.dirname(path), exist_ok=True); tmp = path + '.tmp'
    json.dump(obj, open(tmp, 'w'), indent=1, ensure_ascii=False); os.replace(tmp, path); return path


def done(b, step): return os.path.exists(os.path.join(bdir(b), 'markers', step + '.done'))
def mark(b, step, **kw): dump(dict(step=step, time=now(), **kw), os.path.join(bdir(b), 'markers', step + '.done'))
def cfg(b): return rd(os.path.join(bdir(b), 'config.json'))
def need(b, *steps):
    miss = [s for s in steps if not done(b, s)]
    if miss: sys.exit(f'step(s) not finished yet: {", ".join(miss)}')


def no_test(C, step):
    if C.get('test'): sys.exit(f'{step}: batch {C["batch"]} is a test batch (plumbing only): it takes no id from the round table, builds no deck in the round sets and starts no lane')


# ---- init ------------------------------------------------------------------------------------------------------------------------------
def grammar_genes():
    """material genes of a grammar design (arms B, R, audit lane). The grammar fixes the SHAPE and the material MAP; the two stiffness values and
    theta are not part of a specification, and no record fixes them. Rule used: the medians over the baseline archive, the same for every grammar
    design of the round, so that the arms B and R differ in shape and map only. (授權自行決定 2026-12-23; listed for the PI in PI_PENDING_DECISIONS.)"""
    import surrogate_fit as S
    rows, _, _ = S.load(); med = lambda k: float(np.median([float(r[k]) for r in rows]))
    return dict(E_hard=round(med('hp_E_hard'), 1), E_soft=round(med('hp_E_soft'), 2), theta=round(med('hp_theta'), 3), rule='medians of the baseline archive (149 designs); the same for every grammar design', decided_by='implementer; signed by the PI 2026-12-23 (platform pending item 85 (b))')


def init(b, rnd, test=False, over=None):
    import r2_ideation as I
    f = os.path.join(bdir(b), 'config.json')
    if os.path.exists(f): sys.exit(f'{rel(f)} exists: a round is configured once')
    if not re.match(r'^[A-Za-z0-9_.-]+$', b): sys.exit('batch: letters, digits, _ . - only')
    seed = 2000 + int(rnd); cues = [I.CUES[i] for i in np.random.default_rng(seed).permutation(len(I.CUES))]
    C = dict(batch=b, round=int(rnd), created=now(), test=bool(test), heights=dict(reference=0.8, loosened=0.5),
             sets=dict(insertion='pilot_mu03_r2G', tied_prerun='r2_tied_prerun', tied_split='r2_tied_split'), windows='extension flexion',
             base_family='axial_mix', grammar_genes=grammar_genes(),
             arm_A=dict(n_candidates=4000, seed=int(rnd)), arm_R=dict(n=7, seed=seed),
             arm_B=dict(n_naive=14, lot_n=7, min_new=3, per_tag_cap=2, replacements_max=4, seed=seed, cues=cues, iso_root=os.path.join(os.path.dirname(EVO), 'r2_isolation'),
                        models=dict(I.ROLE_TIER)),      # tier label of each role's model; the model name of a tier is in the local file roles/role_runner.local.json (not tracked)
             lanes=dict(max_alive=5, gpu_order=GPU_ORDER, gpu_never=GPU_NEVER),
             not_fixed_by_the_preregistration=['models of the roles', 'analogy cues and their order', 'seeds (2000 + round number)', 'material genes of grammar designs', 'base family of the lattice (axial_mix)'])
    if int(rnd) >= 2: C['arm_B'].update(ideator_kinds=I.IDEATOR_KINDS, n_naive=5 * len(I.IDEATOR_KINDS))      # PI 2026-12-23 item 87, amendment 2026-12-23d: three kinds of ideator, 5 ideas each; amendment 2026-12-28a: a fourth kind (one lesson line), 20 ideas; round 1 had the first kind only
    C['sets']['window'] = C['sets']['insertion'] + 'rN'; C.update(over or {}); dump(C, f); mark(b, 'init', config_sha256=sha_file(f)); print(f'configured {rel(f)}'); return C


# ---- arms ------------------------------------------------------------------------------------------------------------------------------
def arm_a(b):
    C = cfg(b); out = os.path.join(bdir(b), 'A')
    q = next((c for c in rd(os.path.join(PLAT, 'human_study/qa/QA_STATUS.json'))['checks'] if c['id'].startswith('R23')), {})
    if q.get('status') != 'PASS': sys.exit(f"arm A needs the estimator validation current (h37 R23): {q.get('status')} {q.get('message')}")
    r = subprocess.run([sys.executable, os.path.join(EVO, 'ops/propose_round.py'), out, str(C['arm_A']['n_candidates']), str(C['arm_A']['seed'])], cwd=EVO, capture_output=True, text=True,
                       env=dict(os.environ, OMP_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2', MKL_NUM_THREADS='2'))
    if r.returncode: sys.exit('propose_round failed: ' + r.stderr.strip()[-600:])
    P = rd(os.path.join(out, 'proposals.json'))
    if abs(float(P['meta']['mu_real']) - 0.3) > 1e-9: sys.exit(f"propose_round used friction coefficient {P['meta']['mu_real']}, not 0.3 (amendment 2026-11-22a)")
    mark(b, 'arm-a', proposals=len(P['proposals']), runs=P['meta']['runs'], r23=q.get('message'), stdout=r.stdout.strip()[-300:]); print(f"arm A: {len(P['proposals'])} proposals, {P['meta']['runs']} runs")


def arm_r(b):
    import grammar_random as R, r2_ideation as I
    C = cfg(b); out = os.path.join(bdir(b), 'R'); rng = np.random.default_rng(C['arm_R']['seed']); n = C['arm_R']['n']; hr, hl = C['heights']['reference'], C['heights']['loosened']
    base = f"human_study/al/meshes/cage_A_{C['base_family']}_d{hr:.3f}.npz"; rows, tried, fails = [], 0, {}; tmpd = os.path.join(out, 'tmp'); two = [dict(height_mm=hr, role='reference: the verdict is read here'), dict(height_mm=hl, role='loosened: fixation without relying on the squeeze force')]
    while len(rows) < n and tried < 50 * n:
        tried += 1; spec = R.draw(rng, base); name = f'R-{len(rows) + 1:02d}'; spec['name'] = name; sf = os.path.join(tmpd, 'spec.json'); dump(spec, sf); res = I.compile_both(sf, name, tmpd, C)
        if all(v['built'] for v in res.values()):
            sf2 = dump(spec, os.path.join(out, 'specs', name + '.spec.json'))
            for f in glob.glob(os.path.join(tmpd, name + '_d*')): os.makedirs(os.path.join(out, 'compiled'), exist_ok=True); shutil.move(f, os.path.join(out, 'compiled', os.path.basename(f)))
            rows.append(dict(id=name, arm='R', kind='design', source='random grammar', why=f"random draw from the Design Grammar, seed {C['arm_R']['seed']}, draw number {tried}", spec_file=sf2, base_family=C['base_family'], runs=two))
        else:
            for h, v in res.items():
                for k in (v['failed'] if isinstance(v['failed'], list) else ['error']): fails[f'{k} at {h} mm'] = fails.get(f'{k} at {h} mm', 0) + 1
    shutil.rmtree(tmpd, ignore_errors=True)
    dump(dict(meta=dict(arm='R', batch=b, created=now(), seed=C['arm_R']['seed'], built=len(rows), tried=tried, refused=tried - len(rows), refusal_reasons=fails,
                        rule='a draw counts when the compiler accepts it at BOTH heights; refused draws are discarded and counted'), proposals=rows), os.path.join(out, 'proposals.json'))
    mark(b, 'arm-r', built=len(rows), tried=tried); print(f'arm R: {len(rows)} designs from {tried} draws ({tried - len(rows)} refused)')


def arm_b(b):
    import r2_ideation as I
    iso = I.run_all(b); P = rd(os.path.join(bdir(b), 'B/proposals.json'))['proposals']; mark(b, 'arm-b', proposals=len(P), isolation_passed=iso['passed'])


def merge(b):
    C = cfg(b); rows, src = [], {}
    for arm in ('A', 'R', 'B'):
        f = os.path.join(bdir(b), arm, 'proposals.json')
        if not os.path.exists(f): sys.exit(f'arm {arm} has no proposal file ({rel(f)})')
        src[rel(f)] = sha_file(f)
        for p in rd(f)['proposals']:
            p = dict(p); p.setdefault('arm', arm); p.setdefault('kind', 'replicate' if p.get('source') == 'replicate' else 'design')
            if p.get('spec_file'): p['spec_sha256'] = sha_file(p['spec_file'])
            rows.append(p)
    ids = [p['id'] for p in rows]
    if len(set(ids)) != len(ids): sys.exit('two proposals share a label')
    f = dump(dict(meta=dict(batch=b, created=now(), sources=src, config_sha256=sha_file(os.path.join(bdir(b), 'config.json')), counts={a: sum(p['arm'] == a for p in rows) for a in ('A', 'R', 'B', 'audit')},
                            runs=sum(len(p['runs']) for p in rows)), proposals=rows), os.path.join(bdir(b), 'proposals_all.json'))
    mark(b, 'merge', proposals=len(rows), sha256=sha_file(f)); print(f"merge: {len(rows)} proposals, {sum(len(p['runs']) for p in rows)} case ids needed")


def ids(b, table=None):
    import alloc_case_ids as A
    if table: A.TABLE = table
    else: no_test(cfg(b), 'ids')
    f = os.path.join(bdir(b), 'proposals_all.json'); T = A.load_table(); new = A.allocate(rd(f)['proposals'], b, T, A.used_on_disk())
    for r in new: r['proposals'] = rel(f)
    T['rows'] += new; dump(T, A.TABLE); mark(b, 'ids', new=len(new), first=new[0]['id'] if new else None, last=new[-1]['id'] if new else None, table=rel(A.TABLE)); print(f'ids: {len(new)} new case ids')


def designs(b, table=None):
    import r2_eval as E
    if table: E.CASE_IDS = table
    C = cfg(b); f = os.path.join(bdir(b), 'proposals_all.json'); g = {k: C['grammar_genes'][k] for k in ('E_hard', 'E_soft', 'theta')}; files = E.designs(f, b, os.path.join(bdir(b), 'designs'), g); rows = []
    for p, df in zip(rd(f)['proposals'], files):
        D = rd(df); comp = {'R': os.path.join(bdir(b), 'R/compiled', p['id']), 'B': os.path.join(bdir(b), 'B/compiled', p.get('idea_id', '') + ('t' if p['kind'] == 'twin' else '')), 'audit': os.path.join(bdir(b), 'B/compiled', 'AU-01')}.get(p['arm'])
        rows.append(dict(design=p['id'], arm=p['arm'], kind=p['kind'], twin_of=p.get('twin_of'), idea_id=p.get('idea_id'), case_ids=D['case_ids'], design_file=df, spec_sha256=p.get('spec_sha256'),
                         mesh={h: f'{comp}_d{h}.npz' for h in D['case_ids'] if comp and os.path.exists(f'{comp}_d{h}.npz')}, built=None))
    dump(dict(batch=b, written=now(), designs=rows), os.path.join(bdir(b), 'designs.json')); mark(b, 'designs', designs=len(rows)); print(f'designs: {len(rows)} design files')


def build(b):
    import r2_eval as E
    C = cfg(b); no_test(C, 'build'); f = os.path.join(bdir(b), 'designs.json'); T = rd(f)
    for d in T['designs']:
        m = os.path.join(bdir(b), 'markers', f"build_{d['design']}.json")
        if os.path.exists(m): continue
        r = dict(design=d['design'], time=now()); r['tied'] = E.build(d['design_file'], C['sets']['tied_prerun'], tied_stage='tied_prerun')
        if d['kind'] != 'twin': r['friction'] = E.build(d['design_file'], C['sets']['insertion'])
        r['ready'] = all(v['returncode'] == 0 for k, v in r.items() if k in ('tied', 'friction')); dump(r, m); d['built'] = r['ready']; dump(T, f)
        print(d['design'], 'ready' if r['ready'] else 'NOT ready: ' + ' | '.join((v['tail'] or ['?'])[-1][:160] for k, v in r.items() if k in ('tied', 'friction') and v['returncode']), flush=True)
    n = sum(bool(d['built']) for d in T['designs'])
    if n == len(T['designs']): mark(b, 'build', ready=n)
    print(f"build: {n} of {len(T['designs'])} designs ready to launch")


def refresh(b):
    """h24 again on every built case that has not started and whose preflight is no longer current (a launch fingerprint file changed, e.g. a class
    was added to current_settings.json). The deck is not rebuilt; a case that now fails the gate is listed."""
    C = cfg(b); T = rd(os.path.join(bdir(b), 'designs.json')); sys.path.insert(0, os.path.join(PLAT, 'scripts/5_compute')); import h24_preflight as H
    out = []
    for d in T['designs']:
        for st in [C['sets']['tied_prerun']] + ([] if d['kind'] == 'twin' else [C['sets']['insertion']]):
            for p in d['case_ids'].values():
                cd = os.path.join(PLAT, AL, st, p)
                if not os.path.exists(os.path.join(cd, 'case.feb')) or glob.glob(cd + '_gpu*') or H.valid(cd): continue
                r = H.check(cd); out.append(dict(case=f'{st}/{p}', ok=r['ok'], errors=r['errors'][:3])); print(f'{st}/{p}', 'OK' if r['ok'] else 'FAIL ' + str(r['errors'][:2]), flush=True)
    dump(dict(time=now(), refreshed=out), os.path.join(bdir(b), 'refresh_last.json')); print(f"refresh: {len(out)} preflights renewed, {sum(not r['ok'] for r in out)} fail")


# ---- lanes -----------------------------------------------------------------------------------------------------------------------------
def gpus():
    """[(index, processes, utilisation %, free MiB)] from nvidia-smi"""
    q = lambda a: subprocess.run(['nvidia-smi'] + a, capture_output=True, text=True).stdout.strip().splitlines()
    apps = [l.split(',')[0].strip() for l in q(['--query-compute-apps=gpu_uuid', '--format=csv,noheader'])]; out = []
    for l in q(['--query-gpu=index,uuid,utilization.gpu,memory.used,memory.total', '--format=csv,noheader,nounits']):
        i, u, ut, mu, mt = [x.strip() for x in l.split(',')]; out.append((int(i), apps.count(u), int(ut), int(mt) - int(mu)))
    return out


def cards_owned(b=None):
    """cards that belong to a lane even when no process sits on them at this moment (a lane between two runs, or waiting for cores):
    tmux sessions named ..._gpuN, records of the shared scheduler with a card and a live process, and the round's own lanes (lanes/<session>.json)"""
    own = set(); S = sessions()
    for s_ in S:
        m = re.search(r'_gpu(\d)$', s_)
        if m: own.add(int(m.group(1)))
    for f in glob.glob(os.path.join(os.environ.get('GPUSCHED_STATE', os.path.expanduser('~/.local/state/gpusched')), 'run', '*.json')):
        try:
            d = rd(f); os.kill(int(d['pid']), 0)
            if d.get('gpu') is not None: own.add(int(d['gpu']))
        except Exception: pass
    for f in glob.glob(os.path.join(EVO, 'work/round2', '*', 'lanes', '*.json')):
        try:
            if os.path.basename(f)[:-5] in S: own.add(int(rd(f)['gpu']))
        except Exception: pass
    return own


def gpu_pick(taken=(), share=False, need_mib=10500):
    """a card for one lane, or None (= wait). FEBio lane: a card with no process AND no owner (see cards_owned), in the order 3 5 4 1 6.
    share=True (gpufe: 2 threads, a small part of the card): if no such card, a card of the order at <= 25 % use with enough free memory."""
    G = {g[0]: g for g in gpus()}; own = cards_owned()
    for i in GPU_ORDER:
        if i in G and i not in taken and i not in own and i not in GPU_NEVER and G[i][1] == 0: return i
    if share:
        for i in sorted((i for i in GPU_ORDER if i in G and i not in taken and G[i][2] <= 25 and G[i][3] >= need_mib), key=lambda i: G[i][2]): return i
    return None


def cores_used():
    r = subprocess.run(['bash', 'scripts/5_compute/wait_quota.sh', '--count'], cwd=PLAT, capture_output=True, text=True); m = re.search(r'\d+', r.stdout); return int(m.group()) if m else QUOTA


def sessions(): return [l.split(':')[0] for l in subprocess.run(['tmux', 'ls'], capture_output=True, text=True).stdout.splitlines()]


def lane_state(C, d, root=None):
    """tied / friction state of one design from the run folders and the tmux sessions: todo | running | ended | partly
    partly = no lane session, and of the design's cases with a deck one has started and another never started (a refused start). The platform runner answers
    NOT READY for such a design (one start per case), so the driver cannot start its lane again: `pump` prints the lane command for a start by hand.
    These states read the FIRST stage only (`ended` = every first-stage case with a deck has started and no lane session is alive); what a lane has left in its
    second stage is given by lane_rest."""
    ids_ = list(d['case_ids'].values()); S = sessions(); out = {}; R = root or os.path.join(PLAT, AL)
    for kind, st in (('tied', C['sets']['tied_prerun']), ('friction', C['sets']['insertion'])):
        if kind == 'friction' and d['kind'] == 'twin': out[kind] = 'none'; continue
        sess = f"r2{'t' if kind == 'tied' else 'f'}_{st}_{ids_[0]}"; deck = [p for p in ids_ if os.path.exists(os.path.join(R, st, p, 'case.feb'))]
        n = sum(1 for p in deck if glob.glob(os.path.join(R, st, p + '_gpu*', 'started_at*')))      # a folder without started_at was made by a refused start
        out[kind] = 'running' if sess in S else 'todo' if n == 0 else 'ended' if n == len(deck) else 'partly'
    return out


def lane_rest(C, d, st=None, root=None):
    """Per lane kind, the cases of one design that the NEXT start of its lane would still run although the first stage has begun: the gaps of run_gaps
    that a lane closes by itself (GAP_STATES 'lane'), taken only when no lane session is alive and the first stage is not `todo`. This covers a refused
    start in the first stage (lane_state `partly`) and in the second stage (tied split case, window case not built, window; audit finding D-20261223-88:
    lane_state reads the first stage only and answers `ended` there). The list comes from run_gaps, so pump and the score guard cannot disagree."""
    st = st or lane_state(C, d, root); out = dict(tied=[], friction=[])
    for x in run_gaps(C, dict(designs=[d]), root):
        k = 'tied' if x['kind'].startswith('tied') else 'friction'
        if GAP_STATES[x['state']] == 'lane' and st[k] in ('ended', 'partly'): out[k].append(x)
    return out


def lane_plan(st, rest):
    """(the lane kind the driver starts itself or None, the lane kinds that need a start by hand) for one design"""
    return ('tied' if st['tied'] == 'todo' else 'friction' if st['tied'] == 'ended' and st['friction'] == 'todo' else None), [k for k in ('tied', 'friction') if rest[k]]


def lanes_left(C, d, root=None):
    st = lane_state(C, d, root); rest = lane_rest(C, d, st, root); return sum(1 for k in ('tied', 'friction') if st[k] == 'todo' or rest[k])


def lane_order(T):
    by = {a: [d for d in T['designs'] if d['arm'] == a] for a in ARM_TURN}; out = []
    while any(by.values()):
        for a in ARM_TURN:
            if by[a]: out.append(by[a].pop(0))
    return out


def pump(b, go=False, max_alive=None):
    C = cfg(b); no_test(C, 'pump'); need(b, 'build'); T = rd(os.path.join(bdir(b), 'designs.json')); alive = [s for s in sessions() if s.startswith(('r2t_', 'r2f_'))]; cap = max_alive or C['lanes']['max_alive']; taken, plan = [], []; used = cores_used()
    for d in lane_order(T):
        st = lane_state(C, d); kind, parts = lane_plan(st, lane_rest(C, d, st))
        for part in parts:      # a case of this design is left for the next start of its lane, and the driver cannot start that lane (the platform runner refuses a design with a started case): the lane is started by hand; it skips ended cases and runs the others
            q = subprocess.run([sys.executable, H63, 'launch', d['design_file'], '--set', C['sets']['tied_prerun' if part == 'tied' else 'insertion']] + (['--stage', 'tied_prerun', '--split', C['sets']['tied_split']] if part == 'tied' else []), cwd=PLAT, capture_output=True, text=True)
            lane = next((l.split(':', 1)[1].strip() for l in q.stdout.splitlines() if l.startswith('lane command:')), '(the platform runner printed no lane command)')
            plan.append(dict(design=d['design'], arm=d['arm'], lane=part, threads=4 if part == 'tied' else 6, waits='a case of this design never started, or a second-stage case was not built, while another case has run: start the lane by hand, with a card number in place of <GPU>: ' + lane))
        if not kind: continue
        th = 4 if kind == 'tied' else 6; row = dict(design=d['design'], arm=d['arm'], lane=kind, threads=th)
        cmd = [sys.executable, H63, 'launch', d['design_file'], '--set', C['sets']['tied_prerun' if kind == 'tied' else 'insertion']] + (['--stage', 'tied_prerun', '--split', C['sets']['tied_split']] if kind == 'tied' else [])
        if len(alive) + len(taken) >= cap: row['waits'] = f'{cap} lanes alive'
        elif used + th > QUOTA: row['waits'] = f'cores: {used} of {QUOTA} in use, the lane needs {th}'
        else:
            g = gpu_pick(taken)
            if g is None: row['waits'] = 'no card without a process'
            else:
                row['gpu'] = g; cmd += ['--gpu', str(g)]
                # the platform runner checks readiness and PRINTS the lane command (its `launch` is print-only: PI 2026-12-11 item 43 U3); the lane is started here
                q = subprocess.run(cmd, cwd=PLAT, capture_output=True, text=True); lane = next((l.split(':', 1)[1].split() for l in q.stdout.splitlines() if l.startswith('lane command:')), None)
                if q.returncode != 3 or not lane: row['waits'] = 'not ready: ' + '; '.join(l[11:] for l in q.stdout.splitlines() if l.startswith('NOT READY: '))[:300]; row.pop('gpu'); plan.append(row); continue
                row['lane_command'] = ' '.join(lane)
                if go:
                    q = subprocess.run(lane, cwd=PLAT, capture_output=True, text=True, env=dict(os.environ, R2_WINDOWS=C['windows'])); row['started'] = q.returncode == 0; row['output'] = (q.stdout + q.stderr).strip().splitlines()[-3:]
                    if q.returncode: plan.append(row); continue
                    ids_ = list(d['case_ids'].values()); st_ = C['sets']['tied_prerun' if kind == 'tied' else 'insertion']      # the card of the lane, for the next call (a lane that waits for cores has no process on its card)
                    dump(dict(gpu=g, design=d['design'], lane=kind, started=now()), os.path.join(bdir(b), 'lanes', f"r2{'t' if kind == 'tied' else 'f'}_{st_}_{ids_[0]}.json"))
                taken.append(g); used += th
        row['command'] = ' '.join(cmd[1:]); plan.append(row)
    left = sum(lanes_left(C, d) for d in T['designs'])
    dump(dict(time=now(), go=go, alive=alive, cores_in_use=used, plan=plan, lanes_not_started_yet=left), os.path.join(bdir(b), 'pump_last.json'))
    for r in plan: print(f"{r['design']:7s} {r['lane']:8s} " + (f"GPU {r['gpu']} " + ('STARTED' if r.get('started') else 'start FAILED' if go else 'would start') if 'gpu' in r else 'waits: ' + r['waits']))
    print(f"pump: {len(alive)} lanes alive, {sum('gpu' in r for r in plan)} {'started' if go else 'startable'} now, {left} lane steps not started yet"); return plan


def window_dirs(C, T):
    for d in T['designs']:
        if d['kind'] == 'twin': continue
        for h, p in d['case_ids'].items(): yield d, h, p, os.path.join(PLAT, AL, C['sets']['window'], p)


def gpufe(b, go=False):
    C = cfg(b); T = rd(os.path.join(bdir(b), 'designs.json')); items = [f"{AL}/{C['sets']['window']}/{p}:{w}" for d, h, p, W in window_dirs(C, T) for w in C['windows'].split() if os.path.exists(os.path.join(W, f'w_{w}', 'case.feb'))
                                                                     and not os.path.exists(os.path.join(bdir(b), 'markers', f'gpufe_{p}_{w}.started'))]
    if not items: print('gpufe: no window deck without a gpufe start (the window decks exist after the insertion of the friction lane)'); return
    g = gpu_pick(share=True, need_mib=8000); sess = f'r2g_{b}'; cmd = ['bash', os.path.join(EVO, 'ops/r2_start.sh'), sess, '2', 'gpufe', 'bash', os.path.join(EVO, 'ops/r2_gpufe_lane.sh'), str(g), b] + items
    print('gpufe lane (I/O check and screening study only, restriction R04):\n  ' + ' '.join(cmd))
    if go and g is not None and sess not in sessions(): print(subprocess.run(cmd, cwd=PLAT, capture_output=True, text=True).stdout.strip())
    elif go: print('not started: ' + ('no card' if g is None else f'session {sess} is alive'))


def read(b):
    import r2_eval as E
    C = cfg(b); T = rd(os.path.join(bdir(b), 'designs.json')); rows = []
    for d, h, p, W in window_dirs(C, T):
        for w in C['windows'].split():
            res = os.path.join(W, 'resources.json' if w == 'extension' else f'resources_{w}.json'); out = os.path.join(EVO, 'results/round2/eval', b, f'{p}_{w}_febio_cudss.json')
            if not os.path.exists(res): rows.append(dict(design=d['design'], case=p, height=h, window=w, status='not finished')); continue
            if not os.path.exists(out) or rd(out).get('status') in ('read_error', 'not_finished'):      # the window run lives in <case>/w_<window>; the case folder itself holds the insertion run
                E.read(os.path.join(W, f'w_{w}'), 'febio_cudss', p, w, b, design=d['design'], height=float(h), solver_record=res)
            r = rd(out); rows.append(dict(design=d['design'], arm=d['arm'], case=p, height=h, window=w, status=r['status'], screen=(r.get('screen') or {}).get('label'), record=rel(out)))
    dump(dict(time=now(), rows=rows, note='evaluation records are read-outs for the round table; the class of a design comes from the verdict chain'), os.path.join(bdir(b), 'readout.json'))
    print(f"read: {sum(r['status'] != 'not finished' for r in rows)} of {len(rows)} windows read")


# every state run_gaps can give, and who closes it. The score step refuses on each of them.
#   lane      the next start of the design's lane runs or builds the case (pump starts the lane, or prints its command for a start by hand: lane_rest)
#   build     the first-stage deck is missing: the build step of that design again (its marker markers/build_<design>.json removed by hand)
#   decision  started and no end record: running, or interrupted; an interrupted case is not rerun and needs a recorded decision before the score
GAP_STATES = {'never started': 'lane', 'tied split deck not built': 'lane', 'window case not built': 'lane', 'window never started': 'lane',
              'first-stage deck missing': 'build', 'no end record (running or interrupted)': 'decision', 'window without end record (running or interrupted)': 'decision'}


def run_gaps(C, T, root=None):
    """Cases of the batch with no run to an end (and cases whose first-stage deck is missing). None of these states is a property of the design, so the score step refuses while one exists
    (round-2 amendment 2026-12-23c; audit finding D-20261223-66: a case that never started is not a case that cannot be solved).
      never started          no started_at in any run folder (the case starter refused the start, no idle cores, or no lane has taken the case yet)
      no end record          started; neither a resources file nor a marker of the time limit (still running, or interrupted)
      window case not built  the insertion ended normally and its window case does not exist
      tied split deck not built  the tied first stage ended (normally, or with a solver error but with C3pot.txt and physio_schedule.json, from which the lane builds
                             the second stage) and the second-stage deck does not exist; a first stage that left neither file is an outcome of the design
      window never started / window without end record
      first-stage deck missing   a case id of the design has no deck in the tied first-stage set, or (not a twin) in the insertion set: without this state
                                 such a case would be read as "no pass" of its design (audit finding D-20261223-88, third point)
    A stopped or failed insertion with an end record is NOT a gap: it is the design's outcome 'not computable'."""
    R = root or os.path.join(PLAT, AL); out = []
    def one(st, p, kind):
        if not os.path.exists(os.path.join(R, st, p, 'case.feb')):
            if kind in ('tied prerun', 'insertion'): out.append(dict(case=p, set=st, kind=kind, state='first-stage deck missing'))
            return None
        runs = sorted(glob.glob(os.path.join(R, st, p + '_gpu*')))
        if not any(glob.glob(os.path.join(r, 'started_at*')) for r in runs): out.append(dict(case=p, set=st, kind=kind, state='never started')); return None
        ended = [r for r in runs if any(os.path.exists(os.path.join(r, f)) for f in ('resources.json', 'TIME_CAP_insertion', 'LIMIT_after_insertion_end'))]
        if not ended: out.append(dict(case=p, set=st, kind=kind, state='no end record (running or interrupted)')); return None
        return ended[0]
    for d in T['designs']:
        for h, p in d['case_ids'].items():
            rt = one(C['sets']['tied_prerun'], p, 'tied prerun'); one(C['sets']['tied_split'], p, 'tied split'); lt = os.path.join(rt, 'case.log') if rt else ''
            # the lane builds the second stage from an ended first stage whether it ended normally or with a solver error (the usual end of the moment-driven run): what
            # counts is that the run left C3pot.txt and physio_schedule.json, which the amplitude rule reads (audit findings D-20261223-72 and D-20261224-43)
            feeds = bool(rt) and ((os.path.exists(lt) and 'N O R M A L   T E R M I N A T I O N' in open(lt, errors='ignore').read()[-4000:]) or all(os.path.exists(os.path.join(rt, f)) for f in ('C3pot.txt', 'physio_schedule.json')))
            if feeds and not os.path.exists(os.path.join(R, C['sets']['tied_split'], p, 'case.feb')):
                out.append(dict(case=p, set=C['sets']['tied_split'], kind='tied split', state='tied split deck not built'))
            if d['kind'] == 'twin': continue
            r = one(C['sets']['insertion'], p, 'insertion'); lg = os.path.join(r, 'case.log') if r else ''
            if not r or os.path.exists(os.path.join(r, 'TIME_CAP_insertion')) or not os.path.exists(lg) or 'N O R M A L   T E R M I N A T I O N' not in open(lg, errors='ignore').read()[-4000:]: continue
            W = os.path.join(R, C['sets']['window'], p)
            if not os.path.exists(os.path.join(W, 'preflight.json')): out.append(dict(case=p, set=C['sets']['window'], kind='window', state='window case not built')); continue
            for w in C['windows'].split():
                sfx = '' if w == 'extension' else '_' + w
                if not os.path.exists(os.path.join(W, 'started_at' + sfx)): out.append(dict(case=p, set=C['sets']['window'], kind='window ' + w, state='window never started'))
                elif not os.path.exists(os.path.join(W, f'resources{sfx}.json')) and not os.path.exists(os.path.join(W, 'TIME_CAP_' + w)): out.append(dict(case=p, set=C['sets']['window'], kind='window ' + w, state='window without end record (running or interrupted)'))
    return out


def score(b):
    import r2_score as S
    if done(b, 'score'): sys.exit(f'score refused: batch {b} has its final score (markers/score.done); a stored score is never computed again (amendments 2026-12-28c and 2026-12-28f). A provisional score leaves no marker in the batch folder, so the final score after it is not refused.')
    g = run_gaps(cfg(b), rd(os.path.join(bdir(b), 'designs.json')))
    if g:
        dump(dict(time=now(), gaps=g, note='the score step was refused: these cases have no run to an end (or no first-stage deck); that is not an outcome of the design', who_closes_which_state=GAP_STATES), os.path.join(bdir(b), 'run_gaps.json'))
        sys.exit(f"score refused: {len(g)} case(s) of batch {b} have no run to an end ({', '.join(sorted({x['state'] for x in g}))}); list in {rel(os.path.join(bdir(b), 'run_gaps.json'))}. "
                 'Who closes which state (GAP_STATES): a case that never started, a second-stage deck or window case that was not built, a window that never started = the next start of the lane of that design; `pump` starts '
                 'that lane itself only for a design with no started case, for every other design it PRINTS the lane command for a start by hand and starts nothing. A missing first-stage deck = the build step of that design again. '
                 'A case with no end record is running or was interrupted: an interrupted case is not rerun and needs a recorded decision before it is scored.')
    n = S.novelty(b); c = S.cards(b); a = S.arms([b]); mark(b, 'score', novelty=sum(bool(d.get('new')) for d in n['designs']), cards=c['counts'], primary=a['primary'])
    print(json.dumps(dict(new_designs=sum(bool(d.get('new')) for d in n['designs']), cards=c['counts'], primary=a['primary'], claim_allowed=a['claim_allowed']), indent=1))


# ---- process checks ----------------------------------------------------------------------------------------------------------------------
def check(b, table=None):
    import alloc_case_ids as A, r2_score as S
    if table: A.TABLE = table
    C = cfg(b); bd = bdir(b); out = {}; P = rd(os.path.join(bd, 'proposals_all.json')); rows = [r for r in A.load_table()['rows'] if r['batch'] == b]; T = rd(os.path.join(bd, 'designs.json'))
    # proposal provenance: every case id of the batch comes from a proposal of the merged file; the merged file comes from the arms' files as they are; no specification changed after the merge
    prop = {p['id']: p for p in P['proposals']}; x = []
    x += [f"case id {r['id']}: design {r['design']} is not in the merged proposal file" for r in rows if r['design'] not in prop]
    x += [f'source {f} changed after the merge' for f, h in P['meta']['sources'].items() if not os.path.exists(os.path.join(EVO, f)) or sha_file(os.path.join(EVO, f)) != h]
    x += [f"specification of {p['id']} changed after the merge" for p in P['proposals'] if p.get('spec_file') and sha_file(p['spec_file']) != p['spec_sha256']]
    x += [f"design file of {d['design']}: case ids differ from the id table" for d in T['designs'] if sorted(d['case_ids'].values()) != sorted(r['id'] for r in rows if r['design'] == d['design'])]
    x += ['configuration changed after init'] if sha_file(os.path.join(bd, 'config.json')) != rd(os.path.join(bd, 'markers/init.done'))['config_sha256'] else []
    known = {r['id'] for r in A.load_table()['rows']}
    if not C.get('test'):
        for st in (C['sets']['insertion'], C['sets']['window'], C['sets']['tied_prerun'], C['sets']['tied_split']):
            x += [f'{st}/{os.path.basename(f)[:4]}: a case folder without a row in the id table' for f in glob.glob(os.path.join(PLAT, AL, st, 'p[0-9][0-9][0-9]')) if os.path.basename(f)[:4] not in known]
    out['proposal_provenance'] = dict(passed=not x, problems=x, case_ids=len(rows))
    # experiment cards: hash unchanged, stamped before the first start of the design and of its twin
    x = []; hf = os.path.join(bd, 'B/cards/HASHES.json'); lot = rd(os.path.join(bd, 'B/lot.json'))['kept'] if os.path.exists(os.path.join(bd, 'B/lot.json')) else []
    for k in lot:
        cf = os.path.join(bd, 'B/cards', k['idea_id'] + '.json'); sf = cf[:-5] + '.sha256'
        if not (os.path.exists(cf) and os.path.exists(sf)): x.append(f"{k['design']}: no stamped card"); continue
        if open(sf).read().split()[0] != sha_file(cf): x.append(f"{k['design']}: card changed after its stamp")
        for dn in (k['design'], k['design'] + 't'):
            d = next((q for q in T['designs'] if q['design'] == dn), None); t0 = min([t for t in (S.first_start(p) for p in (d or {}).get('case_ids', {}).values()) if t] or [None], key=lambda v: v or 0)
            if t0 and os.path.getmtime(sf) >= t0: x.append(f'{dn}: a run started before the card was stamped')
    out['cards_before_start'] = dict(passed=not x, problems=x, cards=len(lot), hashes_file=os.path.exists(hf))
    iso = rd(os.path.join(bd, 'B/isolation.json')) if os.path.exists(os.path.join(bd, 'B/isolation.json')) else dict(passed=False, failed=['no isolation record'], processes=0)
    out['naive_and_tagger_isolation'] = dict(passed=iso['passed'], processes=iso['processes'], problems=[f"{r['process']}: {r['violations']}" if isinstance(r, dict) else r for r in iso['failed']])
    out['gpufe_not_in_the_arm_table'] = dict(passed='gpufe' not in open(os.path.join(EVO, 'ops/r2_score.py')).read().split('def arms')[1].split('def selftest')[0], note='arms() reads the verdict chain tables only (restriction R04)')
    res = dict(time=now(), batch=b, passed=all(v['passed'] for v in out.values()), checks=out); dump(res, os.path.join(bd, 'checks.json'))
    for k, v in out.items(): print(('PASS ' if v['passed'] else 'FAIL ') + k + ('' if v['passed'] else ': ' + '; '.join(map(str, v.get('problems', [])))[:400]))
    return res


def status(b):
    C = cfg(b); steps = ['init', 'arm-a', 'arm-r', 'arm-b', 'merge', 'ids', 'designs', 'build', 'score']; print(f"batch {b}  round {C['round']}  sets {C['sets']['insertion']} / {C['sets']['window']} / {C['sets']['tied_prerun']} / {C['sets']['tied_split']}")
    for s in steps: print(f"  {s:8s} " + (rd(os.path.join(bdir(b), 'markers', s + '.done'))['time'] if done(b, s) else '-'))
    f = os.path.join(bdir(b), 'designs.json')
    if os.path.exists(f):
        T = rd(f); st = [lane_state(C, d) for d in T['designs']]
        for k in ('tied', 'friction'): print(f"  lanes {k:8s} " + ', '.join(f"{v} {sum(1 for s in st if s[k] == v)}" for v in ('todo', 'running', 'ended', 'partly')))
        print(f"  lanes for a start by hand (pump prints the command): {sum(len(lane_plan(s, lane_rest(C, d, s))[1]) for d, s in zip(T['designs'], st))}")
        g = run_gaps(C, T); print(f"  cases with no run to an end: {len(g)}" + (' (' + ', '.join(f"{k} {sum(1 for x in g if x['state'] == k)}" for k in sorted({x['state'] for x in g})) + ')' if g else ''))
    nxt = next((s for s in steps if not done(b, s)), None); print('  next step: ' + (nxt if nxt and nxt != 'score' else 'pump --go (until every lane has ended), then read, score, check'))


# ---- plumbing test -----------------------------------------------------------------------------------------------------------------------
def selftest():
    import tempfile, r2_ideation as I
    b = '_selftest_round'; shutil.rmtree(bdir(b), ignore_errors=True); tmp = tempfile.mkdtemp(prefix='r2_round_'); table = os.path.join(tmp, 'case_ids.json'); os.environ['R2_AGENT_STUB'] = os.path.join(EVO, 'ops/r2_agent_stub.py'); c = {}
    try:
        C = init(b, 0, test=True); C['arm_R']['n'] = 2; C['arm_B'].update(n_naive=8, lot_n=2, min_new=1, replacements_max=2, iso_root=tmp); dump(C, os.path.join(bdir(b), 'config.json')); mark(b, 'init', config_sha256=sha_file(os.path.join(bdir(b), 'config.json')))
        arm_r(b); arm_b(b)
        # arm A: a made-up file of the propose_round form (two family designs and one replicate); the real program is not run in this test
        two = [dict(height_mm=0.8, role='reference'), dict(height_mm=0.5, role='loosened')]
        dump(dict(meta=dict(mu_real=0.3, runs=5), proposals=[dict(id='A-01', source='surrogate', why='-', family='axial_mix', E_hard_MPa=800.0, E_soft_MPa=10.0, theta=0.2, runs=two), dict(id='A-02', source='exploration', why='-', family='radial_interleave', E_hard_MPa=500.0, E_soft_MPa=8.0, theta=0.4, runs=two),
                                                             dict(id='A-03', source='replicate', why='-', replicate_of='p061', family='axial_mix', E_hard_MPa=700.0, E_soft_MPa=9.0, theta=0.3, runs=[dict(height_mm=0.8, role='replicate')])]), os.path.join(bdir(b), 'A/proposals.json'))
        merge(b); ids(b, table); designs(b, table); T = rd(os.path.join(bdir(b), 'designs.json')); rows = rd(table)['rows']
        c['merge_counts'] = rd(os.path.join(bdir(b), 'proposals_all.json'))['meta']['counts'] == dict(A=3, R=2, B=4, audit=1)
        c['one_case_id_per_design_and_height'] = len(rows) == len({r['id'] for r in rows}) == 5 + 4 + 2 * 2 + 2 + 2 and all(int(r['id'][1:]) >= 150 for r in rows)
        dz = {d['design']: d for d in T['designs']}; c['twin_has_one_height_grammar_designs_have_meshes'] = list(dz['B-01t']['case_ids']) == ['0.5'] and set(dz['R-01']['mesh']) == {'0.8', '0.5'} and set(dz['B-01']['mesh']) == {'0.8', '0.5'}
        D = rd(dz['R-01']['design_file']); c['grammar_design_file'] = D['geometry']['kind'] == 'compiled' and D['genes'] == {k: C['grammar_genes'][k] for k in ('E_hard', 'E_soft', 'theta')} and rd(dz['A-03']['design_file']).get('heights_mm') == [0.8]
        try: ids(b); c['test_batch_takes_no_real_id'] = False
        except SystemExit: c['test_batch_takes_no_real_id'] = True
        c['lane_order_takes_the_arms_in_turn'] = [d['arm'] for d in lane_order(T)][:4] == ['R', 'B', 'A', 'audit']
        import r2_score as S
        nv = S.novelty(b)['designs']; c['novelty_order_R_then_B_then_audit'] = [d['arm'] for d in nv] == ['R', 'R', 'B', 'B', 'audit'] and all(d['new'] is not None for d in nv)
        cs = S.cards(b); c['cards_without_runs_are_inconclusive'] = len(cs['cards']) == 2 and cs['counts']['inconclusive'] == 2
        c['checks_pass_on_an_untouched_round'] = check(b, table)['passed']
        sf = next(p['spec_file'] for p in rd(os.path.join(bdir(b), 'proposals_all.json'))['proposals'] if p['id'] == 'R-02'); s = rd(sf); s['phi'] = s['phi'] + [dict(where=dict(op='all'), value=0.5, mode='set')]; dump(s, sf)
        r1 = check(b, table); c['check_catches_a_specification_changed_after_the_merge'] = not r1['checks']['proposal_provenance']['passed']
        cf = os.path.join(bdir(b), 'B/cards', rd(os.path.join(bdir(b), 'B/lot.json'))['kept'][0]['idea_id'] + '.json'); k = rd(cf); k['predicted_direction'] = 'higher'; dump(k, cf)
        r2 = check(b, table); c['check_catches_a_card_changed_after_its_stamp'] = r1['checks']['cards_before_start']['passed'] and not r2['checks']['cards_before_start']['passed']
        # read step: the folder given to the read-out program is <case>/w_<window> (a made-up case folder with a resources file and no result file: the record says not_finished and names that folder)
        global window_dirs
        keep = window_dirs; fake = os.path.join(tmp, 'p999'); os.makedirs(os.path.join(fake, 'w_extension')); dump(dict(normal=True, wall_s=1.0), os.path.join(fake, 'resources.json')); ev = os.path.join(EVO, 'results/round2/eval', b)
        try:
            window_dirs = lambda C, T: iter([(dict(design='R-01', arm='R'), '0.8', 'p999', fake)]); C0 = rd(os.path.join(bdir(b), 'config.json')); wins = C0['windows']; C0['windows'] = 'extension'; dump(C0, os.path.join(bdir(b), 'config.json'))
            read(b); r0 = rd(os.path.join(ev, 'p999_extension_febio_cudss.json')); c['read_step_gives_the_window_folder'] = r0['status'] == 'not_finished' and r0['provenance']['window_dir'] == os.path.join(fake, 'w_extension')
            C0['windows'] = wins; dump(C0, os.path.join(bdir(b), 'config.json'))
        finally: window_dirs = keep; shutil.rmtree(ev, ignore_errors=True)
        # cases that never started are found and stop the score step (made-up run folders; no solver)
        global run_gaps
        R = os.path.join(tmp, 'al'); Cg = dict(sets=dict(tied_prerun='tp', tied_split='ts', insertion='ins', window='win'), windows='extension flexion')
        def mk(path, text=''): os.makedirs(os.path.dirname(os.path.join(R, path)), exist_ok=True); open(os.path.join(R, path), 'w').write(text)
        ok = ' N O R M A L   T E R M I N A T I O N\n'
        mk('tp/p901/case.feb'); mk('tp/p901_gpu3/case.feb')                                                                      # refused start: folder with input copies, no started_at
        for q in ('p902', 'p903', 'p904', 'p905'): mk(f'ins/{q}/case.feb'); mk(f'ins/{q}_gpu3/started_at')
        mk('ins/p902_gpu3/resources.json'); mk('ins/p902_gpu3/case.log', ok); mk('win/p902/preflight.json'); mk('win/p902/started_at'); mk('win/p902/resources.json'); mk('win/p902/started_at_flexion'); mk('win/p902/TIME_CAP_flexion')
        mk('ins/p903_gpu3/LIMIT_after_insertion_end'); mk('ins/p903_gpu3/case.log', ok)                                           # limit after the insertion's end, window case missing
        mk('ins/p904_gpu3/TIME_CAP_insertion'); mk('ins/p904_gpu3/case.log', ' converged at time : 2.4\n')                        # not computable: an outcome, no gap
        er = ' E R R O R   T E R M I N A T I O N\n'
        for q in ('p902', 'p903', 'p904', 'p905', 'p911'): mk(f'tp/{q}/case.feb'); mk(f'tp/{q}_gpu3/started_at'); mk(f'tp/{q}_gpu3/resources.json'); mk(f'tp/{q}_gpu3/case.log', er)   # their tied first stage failed: an outcome, no gap, no second stage
        Tg = dict(designs=[dict(kind='twin', case_ids={'0.8': 'p901'}), dict(kind='design', case_ids={'0.8': 'p902', '0.5': 'p903'}), dict(kind='design', case_ids={'0.8': 'p904', '0.5': 'p905'})])
        mk('tp/p907/case.feb'); mk('tp/p907_gpu3/started_at'); mk('tp/p907_gpu3/resources.json'); mk('tp/p907_gpu3/case.log', ok)                                 # tied first stage ended normally, no second-stage deck
        mk('tp/p908/case.feb'); mk('tp/p908_gpu3/started_at'); mk('tp/p908_gpu3/resources.json'); mk('tp/p908_gpu3/case.log', ' E R R O R   T E R M I N A T I O N\n')  # failed first stage: an outcome, no gap
        Tg['designs'].append(dict(kind='twin', case_ids={'0.5': 'p907'})); Tg['designs'].append(dict(kind='twin', case_ids={'0.5': 'p908'}))
        gg = sorted((x['case'], x['state']) for x in run_gaps(Cg, Tg, R))
        c['a_case_that_never_started_is_a_gap_and_a_stopped_insertion_is_not'] = gg == [('p901', 'never started'), ('p903', 'window case not built'), ('p905', 'no end record (running or interrupted)'), ('p907', 'tied split deck not built')]
        # audit finding D-20261223-88: a refused start in the SECOND stage. p910: tied first stage ended normally, the split deck exists, its start was refused.
        # p911: insertion ended normally, the window case is built, no window started. p912: one window ended, the other started and has no end record. p913: no deck at all.
        mk('tp/p910/case.feb'); mk('tp/p910_gpu3/started_at'); mk('tp/p910_gpu3/resources.json'); mk('tp/p910_gpu3/case.log', ok); mk('ts/p910/case.feb'); mk('ts/p910_gpu3/case.feb')
        mk('ins/p911/case.feb'); mk('ins/p911_gpu3/started_at'); mk('ins/p911_gpu3/resources.json'); mk('ins/p911_gpu3/case.log', ok); mk('win/p911/preflight.json')
        mk('tp/p912/case.feb'); mk('tp/p912_gpu3/started_at'); mk('tp/p912_gpu3/resources.json'); mk('tp/p912_gpu3/case.log', er)
        mk('ins/p912/case.feb'); mk('ins/p912_gpu3/started_at'); mk('ins/p912_gpu3/resources.json'); mk('ins/p912_gpu3/case.log', ok); mk('win/p912/preflight.json'); mk('win/p912/started_at'); mk('win/p912/resources.json'); mk('win/p912/started_at_flexion')
        D2 = [dict(kind='twin', case_ids={'0.5': 'p910'}), dict(kind='design', case_ids={'0.8': 'p911'}), dict(kind='design', case_ids={'0.8': 'p912'}), dict(kind='design', case_ids={'0.8': 'p913'})]
        g2 = sorted((x['case'], x['set'], x['state']) for x in run_gaps(Cg, dict(designs=D2), R))
        c['a_refused_start_of_the_second_stage_and_a_missing_deck_are_gaps'] = g2 == [('p910', 'ts', 'never started'), ('p911', 'win', 'window never started'), ('p911', 'win', 'window never started'), ('p912', 'win', 'window without end record (running or interrupted)'), ('p913', 'ins', 'first-stage deck missing'), ('p913', 'tp', 'first-stage deck missing')]
        # audit finding D-20261224-43: the first stage of p914 ended with a solver error and left what the second stage is built from; no second-stage deck = a gap.
        # p915: the same and its second stage ran to an end = no gap. p908 (error end, nothing left for the second stage) stays an outcome.
        for q in ('p914', 'p915'): mk(f'tp/{q}/case.feb'); mk(f'tp/{q}_gpu3/started_at'); mk(f'tp/{q}_gpu3/resources.json'); mk(f'tp/{q}_gpu3/case.log', er); mk(f'tp/{q}_gpu3/C3pot.txt'); mk(f'tp/{q}_gpu3/physio_schedule.json')
        mk('ts/p915/case.feb'); mk('ts/p915_gpu3/started_at'); mk('ts/p915_gpu3/resources.json')
        g3 = sorted((x['case'], x['set'], x['state']) for x in run_gaps(Cg, dict(designs=[dict(kind='twin', case_ids={'0.8': 'p914', '0.5': 'p915'}), dict(kind='twin', case_ids={'0.5': 'p908'})]), R))
        c['an_error_ended_first_stage_that_feeds_the_second_stage_and_has_no_deck_is_a_gap'] = g3 == [('p914', 'ts', 'tied split deck not built')]
        st2 = [lane_state(Cg, d, R) for d in D2]; pl2 = [lane_plan(s_, lane_rest(Cg, d, s_, R)) for d, s_ in zip(D2, st2)]
        c['the_first_stage_states_are_unchanged_and_the_second_stage_is_for_a_start_by_hand'] = (st2[0]['tied'], st2[1]['friction'], st2[2]['friction']) == ('ended', 'ended', 'ended') and pl2[:3] == [(None, ['tied']), (None, ['friction']), (None, [])] \
            and [lanes_left(Cg, d, R) for d in D2[:3]] == [1, 1, 0]
        # the invariant: every state run_gaps gives is in the table, and every 'lane' gap of a design without a live lane is either started by the driver (todo) or listed for a start by hand
        allg = run_gaps(Cg, dict(designs=Tg['designs'] + D2), R); seen = {x['state'] for x in allg}
        def handled(d):
            s_ = lane_state(Cg, d, R); kind, parts = lane_plan(s_, lane_rest(Cg, d, s_, R))
            return all(s_[k] == 'todo' or k in parts for k in {'tied' if x['kind'].startswith('tied') else 'friction' for x in run_gaps(Cg, dict(designs=[d]), R) if GAP_STATES[x['state']] == 'lane'})
        c['every_gap_state_has_one_who_closes_it'] = seen == set(GAP_STATES) and all(handled(d) for d in Tg['designs'] + D2)
        mk('ins/p906/case.feb'); mk('ins/p906_gpu3/case.feb')                                                                    # one height started (p904), the other refused (p906)
        lsd = lambda ids: lane_state(Cg, dict(kind='design', case_ids=dict(enumerate(ids))), R)
        c['lane_state_tells_a_refused_start_from_a_start'] = lsd(['p901'])['tied'] == 'todo' and lsd(['p902', 'p903'])['friction'] == 'ended' and lsd(['p904', 'p906'])['friction'] == 'partly' and lsd(['p907'])['tied'] == 'ended' \
            and lane_plan(lsd(['p904', 'p906']), lane_rest(Cg, dict(kind='design', case_ids={0: 'p904', 1: 'p906'}), None, R))[1] == ['friction']
        c['a_batch_of_round_2_gets_five_ideas_of_every_ideator_kind'] = 'ideator_kinds' not in C['arm_B'] and (lambda C2: [k['name'] for k in C2['arm_B']['ideator_kinds']] == [k['name'] for k in I.IDEATOR_KINDS] and C2['arm_B']['n_naive'] == 5 * len(I.IDEATOR_KINDS) == 20)(init(b + '_k', 2, test=True))      # four kinds since amendment 2026-12-28a (three before)
        shutil.rmtree(bdir(b + '_k'), ignore_errors=True)
        keepg = run_gaps
        try:
            run_gaps = lambda C, T, root=None: [dict(case='p901', set='tp', kind='tied prerun', state='never started')]
            try: score(b); c['score_refuses_while_a_case_never_started'] = False
            except SystemExit: c['score_refuses_while_a_case_never_started'] = os.path.exists(os.path.join(bdir(b), 'run_gaps.json')) and not done(b, 'score')
        finally: run_gaps = keepg
        import r2_round as RR2      # the scorer imports the driver by its module name: its own entry points (cards, arms) refuse on a gap too
        keep2 = RR2.run_gaps; Cq = rd(os.path.join(bdir(b), 'config.json'))
        def refuses(f):
            try: f(); return False
            except SystemExit: return True
        try:
            RR2.run_gaps = lambda C, T, root=None: [dict(case='p901', set='tp', kind='tied prerun', state='never started')]; Cq['test'] = False; dump(Cq, os.path.join(bdir(b), 'config.json'))
            c['the_scorer_refuses_cards_and_arms_on_a_gap'] = refuses(lambda: S.cards(b)) and refuses(lambda: S.arms([b]))
            fd = os.path.join(bdir(b), 'designs.json'); os.rename(fd, fd + '.away'); RR2.run_gaps = lambda C, T, root=None: []
            try: c['the_scorer_refuses_a_batch_that_is_no_test_batch_and_has_no_designs_file'] = refuses(lambda: S.cards(b)) and refuses(lambda: S.arms([b]))
            finally: os.rename(fd + '.away', fd)
        finally: RR2.run_gaps = keep2; Cq['test'] = True; dump(Cq, os.path.join(bdir(b), 'config.json'))
        g = gpus(); k = gpu_pick(); c['gpu_pick_obeys_the_rule'] = (k is None or (k in GPU_ORDER and k not in cards_owned() and next(x for x in g if x[0] == k)[1] == 0)) and gpu_pick(taken=GPU_ORDER, share=True) is None
    finally:
        os.environ.pop('R2_AGENT_STUB', None); shutil.rmtree(tmp, ignore_errors=True); shutil.rmtree(bdir(b), ignore_errors=True)
    out = dict(written=now(), checks=c, passed=all(c.values()), note='stand-in role program, private id table, no deck built, no run started'); dump(out, os.path.join(EVO, 'results/round2/round_selftest.json')); return out


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'selftest': r = selftest(); print(json.dumps(r, indent=1)); sys.exit(0 if r['passed'] else 1)
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0]); ap.add_argument('step'); ap.add_argument('batch'); ap.add_argument('--round', type=int); ap.add_argument('--test', action='store_true')
    ap.add_argument('--go', action='store_true'); ap.add_argument('--max', type=int)
    a = ap.parse_args(); b = a.batch
    if a.step == 'init':
        if a.round is None: sys.exit('init needs --round N')
        init(b, a.round, a.test); sys.exit(0)
    if not os.path.exists(os.path.join(bdir(b), 'config.json')): sys.exit(f'batch {b} is not configured: init first')
    once = {'arm-a': (arm_a, ()), 'arm-r': (arm_r, ()), 'arm-b': (arm_b, ()), 'merge': (merge, ('arm-a', 'arm-r', 'arm-b')), 'ids': (ids, ('merge',)), 'designs': (designs, ('ids',)), 'build': (build, ('designs',))}
    if a.step in once:
        if done(b, a.step): print(f'{a.step}: finished before ({rd(os.path.join(bdir(b), "markers", a.step + ".done"))["time"]}), not run again'); sys.exit(0)
        need(b, *once[a.step][1]); once[a.step][0](b)
    elif a.step == 'pump': pump(b, a.go, a.max)
    elif a.step == 'refresh': refresh(b)
    elif a.step == 'gpufe': gpufe(b, a.go)
    elif a.step == 'read': read(b)
    elif a.step == 'score': score(b)
    elif a.step == 'check': sys.exit(0 if check(b)['passed'] else 1)
    elif a.step == 'status': status(b)
    else: print(__doc__); sys.exit(2)
