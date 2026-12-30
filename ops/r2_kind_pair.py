#!/usr/bin/env python3
"""Round 2, ideas-only test of two ideator kinds (registration: results/round2/prereg_amendment_2026-12-30a.json; PI 2026-12-30).
Question: does an ideator that is told ONE fact of earlier rounds (kind lay_medium_one_lesson) propose another mechanism than the same ideator that is told
nothing (kind lay_medium)? The two kinds differ in the lesson lines of the task text only: same model tier, same task text, and in this test the same cue.

Picture: two pupils get the same exam sheet and the same hint word. One of them also gets one line from last year's marked papers. A clerk who does not
know who is who files every answer under a method name. The program counts how often the pair lands under the method that was already overused.

What runs: ideator processes and tagger processes only (ops/r2_ideation.py naive, tag, isolation). No senior, no mentor, no design, no solver run.
The batch is a TEST batch: it takes no case id, its ideas enter no real batch, and a lessons table made from it cannot be taken by a real batch.
The read is one program step, written once. It makes a statement on WHAT is proposed (a mechanism label given by a blind tagger), never on whether a
design is better: nothing is built here.

usage:
  python ops/r2_kind_pair.py init <batch>               configure the test batch (refused when the registration is not committed, or was changed after)
  python ops/r2_kind_pair.py run <batch> [<table>]      take the lessons table, ideators, tagger, isolation, read; goes on from finished steps
                                                         (no session needed: tmux new -d -s r2pair_<batch> "python ops/r2_kind_pair.py run <batch> r1_f")
  python ops/r2_kind_pair.py read <batch>               the registered read (work/round2/<batch>/kind_pair/read.json), written once
  python ops/r2_kind_pair.py selftest                   stand-in role program, no language model
"""
import os, sys, json, glob, subprocess, shutil, hashlib
from math import comb
import numpy as np

EVO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(EVO, 'ops'))
import r2_ideation as I
import r2_learn as R

AMEND = 'results/round2/prereg_amendment_2026-12-30a.json'
PAIR = ('lay_medium', R.INFORMED_KIND)      # the ignorant kind first: idea 2k+1 is told nothing, idea 2k+2 gets line k+1 of the order the batch took
N_PAIRS = 22                                # one pair per line of the lessons table r1_f (22 lines): every line is used once
SEED = 4401                                 # order of the cues and of the lines; not the seed of a round (2000 + round number), so the test is no early copy of a real batch
ALPHA = 0.05


def bdir(b): return os.path.join(EVO, 'work/round2', b)
def rd(p): return json.load(open(p))
def sha_file(p): return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def sign_p(b, c):
    """one-sided exact sign test on the discordant pairs: chance of at least b of b + c when each is a fair coin. No discordant pair gives 1.0."""
    n = b + c
    return 1.0 if n == 0 else sum(comb(n, k) for k in range(b, n + 1)) / 2 ** n


def committed(path):
    """the commit that holds the file as it is now, or None (not tracked, or changed since its last commit)"""
    g = lambda *a: subprocess.run(['git', '-C', EVO] + list(a), capture_output=True, text=True)
    h = g('log', '-1', '--format=%H %cI', '--', path).stdout.strip()
    return h if h and g('diff', '--quiet', 'HEAD', '--', path).returncode == 0 and g('diff', '--cached', '--quiet', '--', path).returncode == 0 else None


def init(b, pairs=N_PAIRS, check=True):
    import r2_round as RR
    h = committed(AMEND) if check else 'self-test: no check'
    if not h: sys.exit(f'refused: {AMEND} is not committed as it stands. The rule is registered and committed before the batch is configured.')
    K = [dict(next(k for k in I.IDEATOR_KINDS if k['name'] == n)) for n in PAIR]
    cues = [I.CUES[i] for i in np.random.default_rng(SEED).permutation(len(I.CUES))][:pairs]
    A = dict(n_naive=2 * pairs, lot_n=0, min_new=0, per_tag_cap=2, replacements_max=0, seed=SEED, cues=[c for c in cues for _ in PAIR],
             iso_root=os.path.join(os.path.dirname(EVO), 'r2_isolation'), models=dict(I.ROLE_TIER), ideator_kinds=K)
    kp = dict(pairs=pairs, kinds=list(PAIR), registration=AMEND, registration_sha256=sha_file(os.path.join(EVO, AMEND)) if check else None, registration_commit=h,
              what='ideas-only test of two ideator kinds: ideators and tagger only; no senior, no mentor, no design, no solver run')
    return RR.init(b, 2, test=True, over=dict(arm_B=A, kind_pair=kp))


def cfg(b):
    C = rd(os.path.join(bdir(b), 'config.json'))
    if not (C.get('test') and C.get('kind_pair')): sys.exit(f'batch {b} is not a test batch of this program (configure it with `python ops/r2_kind_pair.py init {b}`)')
    return C


def run(b, table=None):
    C = cfg(b); kp = C['kind_pair']; out = os.path.join(bdir(b), 'kind_pair', 'read.json')
    if os.path.exists(out): print(f'{os.path.relpath(out, EVO)} exists: the read is written once'); return rd(out)
    if kp.get('registration_sha256') and sha_file(os.path.join(EVO, kp['registration'])) != kp['registration_sha256']: sys.exit(f"refused: {kp['registration']} is not the file the batch was configured under")
    if not os.path.exists(os.path.join(bdir(b), 'learn', 'lessons_taken.json')):
        if not table: sys.exit('name the lessons table to take (the batch has taken none)')
        R.take(b, table)
    LT = I.lessons_taken(b)
    if len(LT['lines']) != kp['pairs']: sys.exit(f"refused before the first ideator: the table has {len(LT['lines'])} lines and the batch has {kp['pairs']} pairs (every line is used once)")
    I.naive(b); I.tag(b, 'ideas'); I.isolation(b)
    return read(b)


def read(b):
    C = cfg(b); kp = C['kind_pair']; B = os.path.join(bdir(b), 'B'); out = os.path.join(bdir(b), 'kind_pair', 'read.json'); n = kp['pairs']
    if os.path.exists(out): print(f'{os.path.relpath(out, EVO)} exists: the read is written once'); return rd(out)
    M = {os.path.basename(f)[:4]: rd(f) for f in glob.glob(os.path.join(B, 'ideas/I-*.meta.json'))}
    T = {os.path.basename(f)[:4]: rd(f) for f in glob.glob(os.path.join(B, 'tags/I-??.json'))}
    if len(M) != 2 * n: sys.exit(f'{len(M)} ideator records, {2 * n} expected: the ideator step has not ended')
    if not os.path.exists(os.path.join(B, 'isolation.json')): sys.exit('no B/isolation.json: the isolation step has not run')
    iso = rd(os.path.join(B, 'isolation.json')); dirty = sorted({r['process'].split('_')[-1][:4] for r in iso['failed'] if r.get('role') in ('naive', 'tagger')})
    LT = I.lessons_taken(b); L = rd(os.path.join(EVO, LT['lessons'])); crowded = {I.norm_tag(t) for t in L['crowded_tags']}; untried = {I.norm_tag(t) for t in L['untried_tags']}
    if not crowded: sys.exit('the lessons table names no crowded tag: the registered measure has no meaning for it')
    line = {x['id']: x for x in LT['lines']}

    def idea(i):
        m = M[i]; t = I.norm_tag((T.get(i) or {}).get('tag')); why = []
        if 'idea_sha256' not in m: why.append('no idea written')
        if i in dirty: why.append('ideator or tagger process not isolated')
        if 'idea_sha256' in m and not t: why.append('no tag')
        r = dict(idea_id=i, kind=m['ideator_kind'], cue=m['cue'], tag=t or None, not_valid=why, outside_the_crowded_tag=bool(t) and t not in crowded, untried_tag=t in untried, new_tag=bool(t) and t not in I.TAGS)
        if m.get('lesson_id'):
            src = (line.get(m['lesson_id']) or {}).get('source', {}).get('tag')
            r.update(lesson_id=m['lesson_id'], lesson_type=m['lesson_type'], clue_words_in_idea=m.get('clue_words_in_idea') or [], tag_named_by_the_line=src, idea_has_the_tag_of_the_line=bool(src) and t == I.norm_tag(src))
        return r
    rows = []
    for k in range(n):
        g, f = idea(f'I-{2 * k + 1:02d}'), idea(f'I-{2 * k + 2:02d}')
        if (g['kind'], f['kind']) != PAIR or g['cue'] != f['cue'] or not f.get('lesson_id') or g.get('lesson_id'): sys.exit(f'pair {k + 1}: not one idea of each kind with one cue; the batch is not the registered design')
        rows.append(dict(pair=k + 1, cue=g['cue'], ignorant=g, informed=f, valid=not g['not_valid'] and not f['not_valid']))

    def count(P):
        bb = sum(p['informed']['outside_the_crowded_tag'] and not p['ignorant']['outside_the_crowded_tag'] for p in P); cc = sum(p['ignorant']['outside_the_crowded_tag'] and not p['informed']['outside_the_crowded_tag'] for p in P)
        return dict(pairs=len(P), informed_outside_only=bb, ignorant_outside_only=cc, both_outside=sum(p['informed']['outside_the_crowded_tag'] and p['ignorant']['outside_the_crowded_tag'] for p in P),
                    both_in_the_crowded_tag=sum(not p['informed']['outside_the_crowded_tag'] and not p['ignorant']['outside_the_crowded_tag'] for p in P), p_one_sided=round(sign_p(bb, cc), 4))

    def kind(P, who):
        X = [p[who] for p in P]; tg = {}
        for x in X: tg[x['tag']] = tg.get(x['tag'], 0) + 1
        return dict(ideas=len(X), outside_the_crowded_tag=sum(x['outside_the_crowded_tag'] for x in X), distinct_tags=len(tg), tags=dict(sorted(tg.items(), key=lambda kv: -kv[1])), ideas_with_an_untried_tag=sum(x['untried_tag'] for x in X),
                    ideas_with_a_tag_outside_the_list=sum(x['new_tag'] for x in X), kept_by_a_cap_of_2_inside_the_kind=sum(min(v, C['arm_B']['per_tag_cap']) for v in tg.values()))
    V = [p for p in rows if p['valid']]; prim = count(V); echo = [p['pair'] for p in V if p['informed']['clue_words_in_idea']]; by = {}
    for p in V:
        t = by.setdefault(p['informed']['lesson_type'], dict(pairs=0, informed_outside=0, ignorant_outside=0, line_names_a_tag=0, idea_has_the_tag_of_the_line=0))
        t['pairs'] += 1; t['informed_outside'] += p['informed']['outside_the_crowded_tag']; t['ignorant_outside'] += p['ignorant']['outside_the_crowded_tag']
        t['line_names_a_tag'] += bool(p['informed']['tag_named_by_the_line']); t['idea_has_the_tag_of_the_line'] += p['informed']['idea_has_the_tag_of_the_line']
    res = dict(batch=b, written=I.now(), registration=kp['registration'], registration_sha256=kp.get('registration_sha256'), lessons_table=LT['lessons'], lessons_sha256=LT['lessons_sha256'], crowded_tags=sorted(crowded),
               pairs_registered=n, pairs_valid=len(V), pairs_not_valid=[dict(pair=p['pair'], ignorant=p['ignorant']['not_valid'], informed=p['informed']['not_valid']) for p in rows if not p['valid']],
               primary=dict(prim, measure='an idea counts when its mechanism tag is not a crowded tag of the lessons table the batch took; pairs share the cue', test='exact sign test on the discordant pairs, one-sided (informed more often outside)', level=ALPHA,
                            read='difference shown' if prim['p_one_sided'] < ALPHA else 'no difference shown at this number of pairs'),
               descriptive=dict(note='no test and no claim on any of these', ignorant=kind(V, 'ignorant'), informed=kind(V, 'informed'), informed_by_line_type=by,
                                informed_ideas_that_repeat_a_clue_word=dict(pairs=echo, note='counted in the primary measure (the measure is taken before the drop a real batch makes at the cap)'),
                                primary_counted_again_without_those_pairs=count([p for p in V if p['pair'] not in echo])),
               isolation=dict(processes=iso['processes'], clean=iso['ok'], ideas_dropped=dirty), rows=rows,
               says_nothing_on='whether a design built from an idea is better: no design was built and no solver ran. The tag is the label of one small-model process per idea.')
    os.makedirs(os.path.dirname(out), exist_ok=True); json.dump(res, open(out, 'w'), indent=1, ensure_ascii=False)
    print(f"read: {len(V)} of {n} pairs valid; informed outside only {prim['informed_outside_only']}, ignorant outside only {prim['ignorant_outside_only']}, one-sided p {prim['p_one_sided']}: {res['primary']['read']}"); return res


def selftest():
    import tempfile
    c = {}; b = '_selftest_kind_pair'; ld = os.path.join(EVO, 'results/round2/learn', b); tmp = tempfile.mkdtemp(prefix='r2_pair_'); keep = os.environ.get('R2_AGENT_STUB')
    shutil.rmtree(bdir(b), ignore_errors=True); shutil.rmtree(ld, ignore_errors=True)
    try:
        c['sign_test_values'] = (sign_p(0, 0), sign_p(5, 0), round(sign_p(4, 0), 4), round(sign_p(9, 1), 4), round(sign_p(8, 2), 4), sign_p(1, 1)) == (1.0, 1 / 32, 0.0625, 0.0107, 0.0547, 0.75)
        C = init(b, pairs=3, check=False); A = C['arm_B']
        c['configuration_is_a_test_batch_of_pairs_with_one_cue_a_pair'] = (C['test'] and [k['name'] for k in A['ideator_kinds']] == list(PAIR) and A['n_naive'] == 6 and A['replacements_max'] == 0
                                                                      and A['cues'][0::2] == A['cues'][1::2] and len(set(A['cues'])) == 3 and not A['ideator_kinds'][0].get('lesson') and A['ideator_kinds'][1].get('lesson'))
        Cf = rd(os.path.join(bdir(b), 'config.json')); Cf['arm_B']['iso_root'] = tmp; json.dump(Cf, open(os.path.join(bdir(b), 'config.json'), 'w'), indent=1)
        os.makedirs(ld); json.dump(dict(crowded_tags=['wedge self-locking'], untried_tags=['conforming seat']), open(os.path.join(ld, 'lessons.json'), 'w')); open(os.path.join(ld, 'lessons.md'), 'w').write('made-up page\n')
        LN = [dict(id='untried-01', type='untried', text='線索甲', source=dict(tag='conforming seat')), dict(id='rule-01', type='rule', text='線索乙', source={}), dict(id='crowded-01', type='crowded', text='線索丙', source=dict(tag='wedge self-locking'))]
        tk = dict(lessons=os.path.relpath(os.path.join(ld, 'lessons.json'), EVO), lessons_sha256=sha_file(os.path.join(ld, 'lessons.json')), page=os.path.relpath(os.path.join(ld, 'lessons.md'), EVO), page_sha256=sha_file(os.path.join(ld, 'lessons.md')), lines=LN[:2])
        os.makedirs(os.path.join(bdir(b), 'learn')); json.dump(tk, open(os.path.join(bdir(b), 'learn/lessons_taken.json'), 'w'))
        os.environ['R2_AGENT_STUB'] = os.path.join(EVO, 'ops/r2_agent_stub.py')
        try: run(b); c['a_table_with_another_number_of_lines_is_refused_before_the_first_ideator'] = False
        except SystemExit: c['a_table_with_another_number_of_lines_is_refused_before_the_first_ideator'] = not glob.glob(os.path.join(bdir(b), 'B/ideas/*'))
        tk['lines'] = LN; json.dump(tk, open(os.path.join(bdir(b), 'learn/lessons_taken.json'), 'w'))
        try: read(b); c['the_read_waits_for_the_ideator_step'] = False
        except SystemExit: c['the_read_waits_for_the_ideator_step'] = True
        r = run(b); p = r['primary']      # the stand-in gives the ideas 1..6 the tags wedge, seat, elastic, wedge, seat, elastic: pair 1 informed outside only, pair 2 ignorant outside only, pair 3 both outside
        c['main_path_on_stand_ins_counts_the_pairs'] = (r['pairs_valid'] == 3 and (p['informed_outside_only'], p['ignorant_outside_only'], p['both_outside'], p['both_in_the_crowded_tag']) == (1, 1, 1, 0) and p['p_one_sided'] == 0.75
                                                        and p['read'] == 'no difference shown at this number of pairs')
        P = [open(os.path.join(bdir(b), 'sessions', f'naive_I-{i:02d}.jsonl.prompt.txt')).read() for i in range(1, 7)]
        c['only_the_informed_idea_of_a_pair_holds_a_line_and_each_pair_another_one'] = [('線索甲' in x, '線索乙' in x, '線索丙' in x) for x in P] == [(0, 0, 0), (1, 0, 0), (0, 0, 0), (0, 1, 0), (0, 0, 0), (0, 0, 1)]
        d = r['descriptive']; c['descriptive_counts'] = (d['ignorant']['distinct_tags'] == 3 and d['informed']['tags'] == {'conforming seat': 1, 'wedge self-locking': 1, 'elastic expansion preload': 1} and d['informed']['ideas_with_an_untried_tag'] == 1
                                                         and d['informed_by_line_type']['untried'] == dict(pairs=1, informed_outside=1, ignorant_outside=0, line_names_a_tag=1, idea_has_the_tag_of_the_line=1))
        w1 = os.path.getmtime(os.path.join(bdir(b), 'kind_pair/read.json')); read(b); run(b); c['the_read_is_written_once'] = os.path.getmtime(os.path.join(bdir(b), 'kind_pair/read.json')) == w1
        # a pair leaves the count when an idea has no tag, was not written, or its process was not isolated; a clue word does not take a pair out
        os.remove(os.path.join(bdir(b), 'kind_pair/read.json')); B = os.path.join(bdir(b), 'B')
        t = rd(os.path.join(B, 'tags/I-01.json')); t['tag'] = None; json.dump(t, open(os.path.join(B, 'tags/I-01.json'), 'w'))
        m = rd(os.path.join(B, 'ideas/I-04.meta.json')); m['clue_words_in_idea'] = ['模擬']; json.dump(m, open(os.path.join(B, 'ideas/I-04.meta.json'), 'w'))
        iso = rd(os.path.join(B, 'isolation.json')); iso['failed'] = [dict(process='naive_I-06.jsonl', role='naive')]; json.dump(iso, open(os.path.join(B, 'isolation.json'), 'w'))
        r2 = read(b); q = r2['primary']
        c['pairs_without_a_tag_or_not_isolated_leave_the_count_and_are_listed'] = (r2['pairs_valid'] == 1 and [x['pair'] for x in r2['pairs_not_valid']] == [1, 3] and (q['informed_outside_only'], q['ignorant_outside_only']) == (0, 1)
                                                                                 and r2['pairs_not_valid'][0]['ignorant'] == ['no tag'] and r2['pairs_not_valid'][1]['informed'] == ['ideator or tagger process not isolated'])
        c['a_clue_word_keeps_the_pair_and_is_counted_apart'] = r2['descriptive']['informed_ideas_that_repeat_a_clue_word']['pairs'] == [2] and r2['descriptive']['primary_counted_again_without_those_pairs']['pairs'] == 0
        c['a_batch_of_another_program_is_refused'] = False
        try: cfg('r1')
        except SystemExit: c['a_batch_of_another_program_is_refused'] = True
        c['the_registration_file_is_checked_by_git'] = committed('ops/no_such_file_of_this_test.py') is None
        c['the_real_table_has_one_line_a_pair'] = len(rd(os.path.join(EVO, 'results/round2/learn/r1_f/lines.json'))['lines']) == N_PAIRS <= len(I.CUES)
    finally:
        shutil.rmtree(bdir(b), ignore_errors=True); shutil.rmtree(ld, ignore_errors=True); shutil.rmtree(tmp, ignore_errors=True)
        if keep is None: os.environ.pop('R2_AGENT_STUB', None)
        else: os.environ['R2_AGENT_STUB'] = keep
    ok = all(c.values()); json.dump(dict(written=I.now(), passed=ok, checks=c), open(os.path.join(EVO, 'results/round2/kind_pair_selftest.json'), 'w'), indent=1)
    print(json.dumps(c, indent=1)); print('selftest', 'passed' if ok else 'NOT PASSED', f'({sum(c.values())} of {len(c)})'); return ok


if __name__ == '__main__':
    a = sys.argv[1:]; step = a[0] if a else ''
    if step == 'selftest': sys.exit(0 if selftest() else 1)
    if len(a) < 2 or step not in ('init', 'run', 'read'): print(__doc__); sys.exit(2)
    if step == 'init': init(a[1])
    elif step == 'run': run(a[1], a[2] if len(a) > 2 else None)
    else: read(a[1])
