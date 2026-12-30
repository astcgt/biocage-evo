#!/usr/bin/env python3
"""Round 2, rehearsal of three ideation paths (registration: results/round2/prereg_amendment_2026-12-30b.json; PI 2026-12-30).
Three ideator kinds get the same task, the same rules S1-S10, the same model tier and, inside a row, the same cue. They differ in the PATH to the idea:
  lay_medium     told nothing. The ideator of round 1.
  bold_why_not   told ONE lesson line chosen by code, and asked to step off it: "since <what the line says>, why not boldly try <...>?". That sentence is
                 a field of its answer; code takes it out before anybody else reads the idea.
  world_model    finds two files in its folder: every lesson line of the table the batch took (results.txt) and the concept file its own kind left one
                 idea before (world_model.json, empty at the first idea). It revises the concepts (each one cites line numbers), proposes an idea
                 from one concept and writes an experiment that could prove that concept wrong. One process after the other: the concept file goes on.

Picture: three pupils, one exam sheet, one hint word. The first works from the sheet alone. The second also gets one line from last year's marked papers
and must write "since this, why not that". The third gets the whole file of marked papers and his own notebook of last week, rewrites the notebook,
answers from one page of it and says which test would show that page wrong. Nobody sees a neighbour's desk.

What the rehearsal checks (no test, no comparison of how good the ideas are; the PI 2026-12-30: with no first results a test is hard now, only confirm
that the paths are isolated and different):
  isolated     the rule of ops/r2_ideation.py isolation on every ideator and tagger process (session logs)
  differ       by construction, read from the files of the run: what each kind's task text held, what was in its folder at the start, what was passed on
  form         every idea of a new kind holds what its path asks (the sentence; the concept file with known line numbers, the experiment)
The tags of the ideas are listed per kind and per row as a description. Nothing is built and no solver runs.

The two new kinds are NOT in IDEATOR_KINDS of ops/r2_ideation.py: a real batch does not get them. The batch of this program is a TEST batch.

usage:
  python ops/r2_kind_paths.py init <batch> [<rows> [<first cue>]]   configure the test batch (refused when the registration is not committed as it stands)
  python ops/r2_kind_paths.py run <batch> [<table>]                 take the lessons table, ideators, tagger, isolation, read; goes on from finished steps
                                                                     (no session needed: tmux new -d -s r2path_<batch> "python ops/r2_kind_paths.py run <batch> r1_f")
  python ops/r2_kind_paths.py read <batch>                          the registered read (work/round2/<batch>/kind_paths/read.json), written once
  python ops/r2_kind_paths.py selftest                              stand-in role program (ops/r2_kind_paths_stub.py), no language model
"""
import os, sys, json, glob, re, shutil, hashlib
import numpy as np

EVO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(EVO, 'ops'))
import r2_ideation as I
import r2_learn as R
from r2_kind_pair import committed

AMEND = 'results/round2/prereg_amendment_2026-12-30b.json'
AMEND_OF = {'kindpath_b_1230': 'results/round2/prereg_amendment_2026-12-30c.json'}      # the one repeat after a sentence was added to the two new task texts (no file outside the folder); every other batch: AMEND
OWN_FOLDER = 'Do not write any file outside your working directory either'
KINDS = [dict(name='lay_medium', prompt='naive', tier='medium', gets='the task text and the cue, nothing else'),
         dict(name='bold_why_not', prompt='naive_bold', tier='medium', line=True, gets='one lesson line chosen by code (row n gets line n of the order the batch took)'),
         dict(name='world_model', prompt='naive_world', tier='medium', table=True, gets='two files: every lesson line of the table the batch took, and the concept file its own kind left one idea before')]
ROWS = 5; FIRST_CUE = 22      # the cue order of seed 4401; the test batch kindpair_1230 used cues 1..22 of it, this rehearsal takes the next ones
SEED = 4401
STD = ('analogy', 'mechanism_one_sentence', 'description', 'sketch', 'expected_weak_point')      # the fields of an idea of round 1: what the tagger (and, in a real batch, the senior and the mentor) may read
EMPTY = dict(concepts=[], changes='')
EXP_KEYS = ('concept', 'hypothesis', 'two_versions', 'predicted', 'refuted_if')


def bdir(b): return os.path.join(EVO, 'work/round2', b)
def rd(p): return json.load(open(p))
def rule_lines(t): return [l for l in t.splitlines() if re.match(r'- S\d+：', l)]


def init(b, rows=ROWS, first=FIRST_CUE, check=True):
    import r2_round as RR
    am = AMEND_OF.get(b, AMEND); h = committed(am) if check else 'self-test: no check'
    if not h: sys.exit(f'refused: {am} is not committed as it stands. The rule is registered and committed before the batch is configured.')
    cues = [I.CUES[i] for i in np.random.default_rng(SEED).permutation(len(I.CUES))][first:first + rows]
    if len(cues) < rows: sys.exit(f'{rows} rows from cue {first + 1} on: the cue list ends before')
    A = dict(n_naive=len(KINDS) * rows, lot_n=0, min_new=0, per_tag_cap=2, replacements_max=0, seed=SEED, cues=[c for c in cues for _ in KINDS],
             iso_root=os.path.join(os.path.dirname(EVO), 'r2_isolation'), models=dict(I.ROLE_TIER), ideator_kinds=[dict(k) for k in KINDS])
    kp = dict(rows=rows, kinds=[k['name'] for k in KINDS], registration=am, registration_sha256=I.sha_file(os.path.join(EVO, am)) if check else None, registration_commit=h,
              what='rehearsal of three ideation paths: ideators and tagger only; no senior, no mentor, no design, no solver run; the ideator step is the one of ops/r2_kind_paths.py')
    return RR.init(b, 2, test=True, over=dict(arm_B=A, kind_paths=kp))


def cfg(b):
    C = rd(os.path.join(bdir(b), 'config.json'))
    if not (C.get('test') and C.get('kind_paths')): sys.exit(f'batch {b} is not a test batch of this program (configure it with `python ops/r2_kind_paths.py init {b}`)')
    return C


def form_of(k, idea, d, line_ids):
    """does the answer hold what the path of its kind asks? -> (record, concept file or None, experiment or None)"""
    if k.get('line'):
        s = idea.get('since_why_not'); ok = isinstance(s, str) and '既然' in s and '為何不' in s
        return dict(ok=ok, since_why_not=s if isinstance(s, str) else None), None, None
    if not k.get('table'): return dict(ok=True), None, None
    why = []; W = X = None
    try:
        W = rd(os.path.join(d, 'world_model.json')); cs = W['concepts']; ids = [c['id'] for c in cs]
        if not cs: why.append('no concept in world_model.json')
        if any(not (isinstance(c.get('concept'), str) and c['concept'].strip()) for c in cs): why.append('a concept without its sentence')
        unknown = sorted({str(x) for c in cs for x in (c.get('based_on') or []) if x not in line_ids})
        if unknown: why.append(f'a concept cites a line number that results.txt does not hold: {unknown[:5]}')
        if any(not c.get('based_on') for c in cs): why.append('a concept that cites no line')
        if idea.get('from_concept') not in ids: why.append('from_concept of the idea names no concept of the file')
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e: why.append(f'world_model.json: {str(e)[:120]}'); W = None
    try:
        X = rd(os.path.join(d, 'experiment.json'))
        if any(not (isinstance(X.get(x), str) and X[x].strip()) for x in EXP_KEYS): why.append('experiment.json: a field is missing or empty')
        elif W and X['concept'] not in [c['id'] for c in W['concepts']]: why.append('the experiment names no concept of the file')
    except (OSError, ValueError, AttributeError) as e: why.append(f'experiment.json: {str(e)[:120]}'); X = None
    return dict(ok=not why, why_not=why, concepts=len(W['concepts']) if W else None, from_concept=idea.get('from_concept')), W, X


def ideate(b):
    C = cfg(b); B = os.path.join(bdir(b), 'B'); K = C['arm_B']['ideator_kinds']; n = C['arm_B']['n_naive']; cues = C['arm_B']['cues']; LT = I.lessons_taken(b)
    if not (LT and LT.get('lines')): sys.exit(f'batch {b} has taken no lessons table with lines: `python ops/r2_kind_paths.py run {b} <table>`')
    lines = sorted(LT['lines'], key=lambda x: x['id']); line_ids = {x['id'] for x in lines}
    results = ''.join(f"{x['id']}  {' '.join(x['text'].split())}\n" for x in lines)

    def one(i, prev=None):
        iid = f'I-{i + 1:02d}'; mf = os.path.join(B, 'ideas', iid + '.meta.json')
        if os.path.exists(mf): return rd(mf)
        k = K[i % len(K)]; row = i // len(K); d = I.iso_dir(C, 'naive_' + iid); p = I.prompt_of(k['prompt'], common=False).replace('{ANALOGY}', cues[i]); les = None
        if k.get('line'): les = LT['lines'][row % len(LT['lines'])]; p = p.replace('{LESSON}', les['text'])
        if k.get('table'): open(os.path.join(d, 'results.txt'), 'w').write(results); I.dump(prev[1] if prev else EMPTY, os.path.join(d, 'world_model.json'))
        if '{LESSON}' in p or '{ANALOGY}' in p: raise SystemExit(f"{iid}: a placeholder is left in the task text of kind {k['name']}: refused")
        before = {f: I.sha_file(os.path.join(d, f)) for f in sorted(os.listdir(d))}
        rec = I.agent('naive', p, d, k['tier'], os.path.join(bdir(b), 'sessions', f'naive_{iid}.jsonl'))
        rec.update(idea_id=iid, row=row + 1, cue=cues[i], ideator_kind=k['name'], tier=k['tier'], prompt_file=f"roles/prompts/{k['prompt']}.md", task_text_sha256=hashlib.sha256(p.encode()).hexdigest(),
                   folder_before=before, folder_listing_after=sorted(os.listdir(d)))
        if les: rec.update(lesson_id=les['id'], lesson_type=les['type'], lessons_sha256=LT['lessons_sha256'])
        if k.get('table'): rec.update(concept_file_from=prev[0] if prev else None, lessons_sha256=LT['lessons_sha256'])
        try:
            idea = rd(os.path.join(d, 'idea.json'))
            if not isinstance(idea, dict): raise ValueError('idea.json is not an object')
            std = {x: idea[x] for x in STD if x in idea}; extra = {x: v for x, v in idea.items() if x not in STD}      # the same cut for every kind: only the fields of round 1 go on
            I.dump(std, os.path.join(B, 'ideas', iid + '.json')); rec['idea_sha256'] = I.sha_file(os.path.join(B, 'ideas', iid + '.json')); rec['fields_kept_apart'] = sorted(extra)
            if extra: I.dump(extra, os.path.join(B, 'ideas_apart', iid + '.json'))
            rec['clue_words_in_idea'] = I.clue_echo(std); rec['form'], W, X = form_of(k, idea, d, line_ids)
            if W is not None: I.dump(W, os.path.join(B, 'world_model', iid + '.json')); rec['concept_file_sha256'] = I.sha_file(os.path.join(B, 'world_model', iid + '.json'))
            if X is not None: I.dump(X, os.path.join(B, 'experiments', iid + '.json'))
        except (OSError, ValueError) as e: rec['no_idea'] = str(e)[:200]
        I.dump(rec, mf); return rec

    def chain():      # the world-model kind: one process after the other, each one starts from the concept file of the one before (the last one that could be read)
        prev = None; out = []
        for i in range(n):
            if not K[i % len(K)].get('table'): continue
            r = one(i, prev); out.append(r); f = os.path.join(B, 'world_model', r['idea_id'] + '.json')
            if os.path.exists(f): prev = (r['idea_id'], rd(f))
        return out
    out = I.pool([chain] + [(lambda i=i: [one(i)]) for i in range(n) if not K[i % len(K)].get('table')]); out = [r for o in out for r in o]
    print(f"ideators: {len(out)} records, {sum(1 for r in out if 'idea_sha256' in r)} wrote an idea"); return out


def run(b, table=None):
    C = cfg(b); kp = C['kind_paths']; out = os.path.join(bdir(b), 'kind_paths', 'read.json')
    if os.path.exists(out): print(f'{os.path.relpath(out, EVO)} exists: the read is written once'); return rd(out)
    if kp.get('registration_sha256') and I.sha_file(os.path.join(EVO, kp['registration'])) != kp['registration_sha256']: sys.exit(f"refused: {kp['registration']} is not the file the batch was configured under")
    if not os.path.exists(os.path.join(bdir(b), 'learn', 'lessons_taken.json')):
        if not table: sys.exit('name the lessons table to take (the batch has taken none)')
        R.take(b, table)
    ideate(b); I.tag(b, 'ideas'); I.isolation(b)
    return read(b)


def read(b):
    C = cfg(b); kp = C['kind_paths']; B = os.path.join(bdir(b), 'B'); out = os.path.join(bdir(b), 'kind_paths', 'read.json'); n = kp['rows']; names = kp['kinds']
    if os.path.exists(out): print(f'{os.path.relpath(out, EVO)} exists: the read is written once'); return rd(out)
    M = {os.path.basename(f)[:4]: rd(f) for f in glob.glob(os.path.join(B, 'ideas/I-*.meta.json'))}; T = {os.path.basename(f)[:4]: rd(f) for f in glob.glob(os.path.join(B, 'tags/I-??.json'))}
    if len(M) != len(names) * n: sys.exit(f'{len(M)} ideator records, {len(names) * n} expected: the ideator step has not ended')
    if not os.path.exists(os.path.join(B, 'isolation.json')): sys.exit('no B/isolation.json: the isolation step has not run')
    iso = rd(os.path.join(B, 'isolation.json')); LT = I.lessons_taken(b); L = rd(os.path.join(EVO, LT['lessons'])); crowded = {I.norm_tag(t) for t in L['crowded_tags']}
    texts = {x['id']: x['text'] for x in LT['lines']}; P = {i: open(os.path.join(bdir(b), 'sessions', f'naive_{i}.jsonl.prompt.txt')).read() for i in M}
    held = {i: sorted(k for k, t in texts.items() if t in P[i]) for i in M}; ids = [f'I-{j + 1:02d}' for j in range(len(names) * n)]; of = lambda name: [i for i in ids if M[i]['ideator_kind'] == name]
    lay, bold, wm = of('lay_medium'), of('bold_why_not'), of('world_model'); res_sha = {M[i]['folder_before'].get('results.txt') for i in wm}
    c = {}
    c['every_row_has_one_idea_of_each_kind_and_one_cue'] = all([M[ids[3 * r + j]]['ideator_kind'] for j in range(3)] == names and len({M[ids[3 * r + j]]['cue'] for j in range(3)}) == 1 for r in range(n))
    c['the_three_task_texts_of_a_row_are_three_texts'] = all(len({M[ids[3 * r + j]]['task_text_sha256'] for j in range(3)}) == 3 for r in range(n))
    c['the_rules_S1_to_S10_are_the_same_lines_in_every_task_text'] = len({tuple(rule_lines(P[i])) for i in ids}) == 1 and len(rule_lines(P[ids[0]])) == 10
    c['one_model_tier_for_every_ideator'] = len({M[i]['tier'] for i in ids}) == 1
    c['the_task_text_of_the_one_told_nothing_holds_no_lesson_line_and_no_clue_word'] = all(not held[i] and not [w for w in I.CLUE_WORDS if w.lower() in P[i].lower()] for i in lay)
    c['the_bold_task_text_holds_its_one_line_and_each_row_another_line'] = all(held[i] == [M[i].get('lesson_id')] for i in bold) and len({M[i].get('lesson_id') for i in bold}) == len(bold)
    c['the_world_model_task_text_holds_no_lesson_line'] = all(not held[i] for i in wm)
    c['folders_of_the_first_two_kinds_were_empty_at_the_start'] = all(M[i]['folder_before'] == {} for i in lay + bold)
    c['a_world_model_folder_held_the_two_files_and_nothing_else_at_the_start'] = all(sorted(M[i]['folder_before']) == ['results.txt', 'world_model.json'] for i in wm) and len(res_sha) == 1
    passed = []; prev = None; wf = os.path.join(B, 'world_model')
    for i in wm:      # what was passed on: the concept file of the idea before of the SAME kind (the last one that could be read), or the empty file
        want = I.sha_file(os.path.join(wf, prev + '.json')) if prev else hashlib.sha256((json.dumps(EMPTY, indent=1, ensure_ascii=False)).encode()).hexdigest()
        passed.append(M[i]['folder_before'].get('world_model.json') == want and M[i].get('concept_file_from') == prev)
        if os.path.exists(os.path.join(wf, i + '.json')): prev = i
    c['a_world_model_process_got_the_concept_file_of_its_own_kind_and_no_other_output'] = all(passed)
    c['only_the_fields_of_round_1_went_to_the_tagger'] = all(set(rd(os.path.join(B, 'ideas', i + '.json'))) <= set(STD) for i in ids if 'idea_sha256' in M[i])
    c['every_folder_is_outside_both_repositories'] = all(r['outside_repositories'] for r in iso['rows'])
    form = {name: dict(ideas=len(of(name)), written=sum('idea_sha256' in M[i] for i in of(name)), follow_the_form=sum(bool((M[i].get('form') or {}).get('ok')) for i in of(name)),
                       not_followed=[dict(idea_id=i, why=(M[i].get('form') or {}).get('why_not') or M[i].get('no_idea') or 'the sentence is missing') for i in of(name) if not (M[i].get('form') or {}).get('ok')]) for name in names}
    tag = lambda i: I.norm_tag((T.get(i) or {}).get('tag')) or None

    def kind(name):
        tg = {}
        for i in of(name): tg[tag(i)] = tg.get(tag(i), 0) + 1
        return dict(ideas=len(of(name)), tags=dict(sorted(((str(k), v) for k, v in tg.items()), key=lambda kv: -kv[1])), distinct_tags=len([k for k in tg if k]), outside_the_crowded_tag=sum(bool(tag(i)) and tag(i) not in crowded for i in of(name)),
                    ideas_that_hold_a_clue_word=[i for i in of(name) if M[i].get('clue_words_in_idea')])
    rows = [dict(row=r + 1, cue=M[ids[3 * r]]['cue'], line_of_the_bold_one=M[ids[3 * r + 1]].get('lesson_id'), ideas={M[i]['ideator_kind']: dict(idea_id=i, tag=tag(i), mechanism=(rd(os.path.join(B, 'ideas', i + '.json')).get('mechanism_one_sentence') if 'idea_sha256' in M[i] else None))
                                                                                                          for i in ids[3 * r:3 * r + 3]}) for r in range(n)]
    for r in rows: r['distinct_tags_in_the_row'] = len({v['tag'] for v in r['ideas'].values() if v['tag']})
    steps = []
    for i in wm:
        f = os.path.join(wf, i + '.json'); W = rd(f) if os.path.exists(f) else None; x = os.path.join(B, 'experiments', i + '.json')
        steps.append(dict(idea_id=i, started_from=M[i].get('concept_file_from'), concepts=len(W['concepts']) if W else None, status=[cc.get('status') for cc in W['concepts']] if W else None,
                          lines_cited=len({y for cc in W['concepts'] for y in (cc.get('based_on') or [])}) if W else None, changes=(W.get('changes') if W else None), experiment=rd(x) if os.path.exists(x) else None))
    bad = [dict(process=r['process'], role=r.get('role'), violations=r['violations']) for r in iso['failed']]
    v = dict(isolated='yes' if iso['passed'] else 'no', paths_differ_by_construction='yes' if all(c.values()) else 'no', new_kinds_follow_their_form='yes' if all(form[x]['follow_the_form'] == form[x]['ideas'] for x in names) else 'no')
    res = dict(batch=b, written=I.now(), registration=kp['registration'], registration_sha256=kp.get('registration_sha256'), lessons_table=LT['lessons'], lessons_sha256=LT['lessons_sha256'], rows_registered=n, kinds=C['arm_B']['ideator_kinds'],
               verdict=dict(v, read='confirmed' if set(v.values()) == {'yes'} else 'not confirmed', rule='confirmed = isolated and paths differ by construction and the new kinds follow their form; else not confirmed, with the part that failed'),
               isolation=dict(processes=iso['processes'], clean=iso['ok'], findings=bad, rule=iso['rule']), construction=c, form=form,
               description=dict(note='no test and no claim on any of these: a handful of ideas a kind', by_kind={x: kind(x) for x in names}, rows=rows, concept_file_step_by_step=steps, bold_sentences={i: (M[i].get('form') or {}).get('since_why_not') for i in bold}),
               says_nothing_on='whether one path gives better or more varied ideas than another: nothing was built, no solver ran, and the tag is the label of one small-model process per idea. '
                               'The words "verify" and "again and again" of the world-model path are not shown here: an experiment is written, none is run, and the concept file meets no new result between two ideas.')
    os.makedirs(os.path.dirname(out), exist_ok=True); json.dump(res, open(out, 'w'), indent=1, ensure_ascii=False)
    print(f"read: isolated {v['isolated']} ({iso['ok']} of {iso['processes']} processes clean), paths differ by construction {v['paths_differ_by_construction']}, form {v['new_kinds_follow_their_form']}: {res['verdict']['read']}"); return res


def selftest():
    import tempfile
    c = {}; b = '_selftest_kind_paths'; ld = os.path.join(EVO, 'results/round2/learn', b); tmp = tempfile.mkdtemp(prefix='r2_path_'); keep = os.environ.get('R2_AGENT_STUB')
    shutil.rmtree(bdir(b), ignore_errors=True); shutil.rmtree(ld, ignore_errors=True)
    try:
        PF = {k['name']: open(os.path.join(EVO, 'roles/prompts', k['prompt'] + '.md')).read() for k in KINDS}
        c['the_three_task_text_files_share_the_rule_lines_and_differ_in_the_path'] = (len({tuple(rule_lines(t)) for t in PF.values()}) == 1 and len(rule_lines(PF['lay_medium'])) == 10 and all('{ANALOGY}' in t for t in PF.values())
                                                                                     and [('{LESSON}' in PF[x], 'since_why_not' in PF[x], 'world_model.json' in PF[x]) for x in PF] == [(0, 0, 0), (1, 1, 0), (0, 0, 1)])
        c['the_two_new_task_texts_keep_helper_files_in_the_own_folder'] = [OWN_FOLDER in PF[x] for x in PF] == [False, True, True] and all(os.path.exists(os.path.join(EVO, f)) for f in AMEND_OF.values())
        c['a_real_batch_does_not_get_the_new_kinds'] = [k['name'] for k in I.IDEATOR_KINDS] == ['lay_medium', 'lay_large', 'lay_medium_no_slope', 'lay_medium_one_lesson'] and next(k for k in I.IDEATOR_KINDS if k['name'] == 'lay_medium')['prompt'] == KINDS[0]['prompt']
        C = init(b, rows=3, check=False); A = C['arm_B']
        c['configuration_is_a_test_batch_of_rows_with_one_cue_a_row'] = (C['test'] and [k['name'] for k in A['ideator_kinds']] == [k['name'] for k in KINDS] and A['n_naive'] == 9 and A['replacements_max'] == 0 and A['cues'][0::3] == A['cues'][1::3] == A['cues'][2::3]
                                                                         and len(set(A['cues'])) == 3 and not set(A['cues']) & set([I.CUES[i] for i in np.random.default_rng(SEED).permutation(len(I.CUES))][:22]))
        Cf = rd(os.path.join(bdir(b), 'config.json')); Cf['arm_B']['iso_root'] = tmp; json.dump(Cf, open(os.path.join(bdir(b), 'config.json'), 'w'), indent=1)
        os.environ['R2_AGENT_STUB'] = os.path.join(EVO, 'ops/r2_kind_paths_stub.py')
        try: run(b); c['no_ideator_starts_before_a_lessons_table_is_taken'] = False
        except SystemExit: c['no_ideator_starts_before_a_lessons_table_is_taken'] = not glob.glob(os.path.join(bdir(b), 'B/ideas/*'))
        os.makedirs(ld); json.dump(dict(crowded_tags=['wedge self-locking'], untried_tags=['conforming seat']), open(os.path.join(ld, 'lessons.json'), 'w')); open(os.path.join(ld, 'lessons.md'), 'w').write('made-up page\n')
        LN = [dict(id='untried-01', type='untried', text='線索甲'), dict(id='rule-01', type='rule', text='線索乙'), dict(id='crowded-01', type='crowded', text='線索丙')]
        tk = dict(lessons=os.path.relpath(os.path.join(ld, 'lessons.json'), EVO), lessons_sha256=I.sha_file(os.path.join(ld, 'lessons.json')), page=os.path.relpath(os.path.join(ld, 'lessons.md'), EVO), page_sha256=I.sha_file(os.path.join(ld, 'lessons.md')), lines=LN)
        os.makedirs(os.path.join(bdir(b), 'learn')); json.dump(tk, open(os.path.join(bdir(b), 'learn/lessons_taken.json'), 'w'))
        try: read(b); c['the_read_waits_for_the_ideator_step'] = False
        except SystemExit: c['the_read_waits_for_the_ideator_step'] = True
        r = run(b); B = os.path.join(bdir(b), 'B')
        c['main_path_on_stand_ins_is_confirmed'] = r['verdict'] == dict(r['verdict'], isolated='yes', paths_differ_by_construction='yes', new_kinds_follow_their_form='yes', read='confirmed') and all(r['construction'].values()) and r['isolation']['clean'] == 18
        P = [open(os.path.join(bdir(b), 'sessions', f'naive_I-{i:02d}.jsonl.prompt.txt')).read() for i in range(1, 10)]
        c['only_the_bold_idea_of_a_row_holds_a_line_in_its_task_text'] = [('線索甲' in x, '線索乙' in x, '線索丙' in x) for x in P] == [(0, 0, 0), (1, 0, 0), (0, 0, 0), (0, 0, 0), (0, 1, 0), (0, 0, 0), (0, 0, 0), (0, 0, 1), (0, 0, 0)]
        fo = lambda i: os.path.join(tmp, b, f'naive_I-{i:02d}')
        c['only_the_world_model_folder_holds_the_results_and_they_hold_every_line'] = ([os.path.exists(os.path.join(fo(i), 'results.txt')) for i in range(1, 10)] == [False, False, True] * 3
                                                                                      and open(os.path.join(fo(3), 'results.txt')).read() == 'crowded-01  線索丙\nrule-01  線索乙\nuntried-01  線索甲\n')
        st = r['description']['concept_file_step_by_step']; c['the_concept_file_goes_from_one_world_model_idea_to_the_next'] = [(s['started_from'], s['concepts']) for s in st] == [(None, 1), ('I-03', 2), ('I-06', 3)]
        tx = [open(f).read() for f in sorted(glob.glob(os.path.join(tmp, b, 'tag_idea_I-*', 'text.txt')))]
        c['the_tagger_sees_neither_the_sentence_nor_the_concept'] = (len(tx) == 9 and not any('since_why_not' in t or 'from_concept' in t or '既然' in t for t in tx) and rd(os.path.join(B, 'ideas_apart/I-02.json')) == dict(since_why_not='既然甲，為何不大膽試試乙？')
                                                                     and rd(os.path.join(B, 'ideas_apart/I-03.json')) == dict(from_concept='C1') and not os.path.exists(os.path.join(B, 'ideas_apart/I-01.json')))
        d = r['description']; c['description_lists_tags_by_kind_and_by_row'] = (d['by_kind']['lay_medium']['ideas'] == 3 and [x['distinct_tags_in_the_row'] for x in d['rows']] == [3, 3, 3] and d['rows'][1]['line_of_the_bold_one'] == 'rule-01'
                                                                                and set(d['bold_sentences']) == {'I-02', 'I-05', 'I-08'})
        w1 = os.path.getmtime(os.path.join(bdir(b), 'kind_paths/read.json')); read(b); run(b); c['the_read_is_written_once'] = os.path.getmtime(os.path.join(bdir(b), 'kind_paths/read.json')) == w1

        def again(change):
            os.remove(os.path.join(bdir(b), 'kind_paths/read.json')); keepf = {f: open(f).read() for f in glob.glob(os.path.join(B, 'ideas/*.json')) + [os.path.join(B, 'isolation.json')]}
            change(); out = read(b)
            for f, t in keepf.items(): open(f, 'w').write(t)
            return out
        def ch(i, fn):
            def go():
                m = rd(os.path.join(B, f'ideas/{i}.meta.json')); fn(m); json.dump(m, open(os.path.join(B, f'ideas/{i}.meta.json'), 'w'))
            return go
        r2 = again(ch('I-05', lambda m: m['form'].update(ok=False))); c['a_bold_idea_without_its_sentence_is_not_confirmed'] = (r2['verdict']['new_kinds_follow_their_form'], r2['verdict']['read'], r2['form']['bold_why_not']['follow_the_form']) == ('no', 'not confirmed', 2)
        r3 = again(ch('I-01', lambda m: m['folder_before'].update({'results.txt': 'x'}))); c['a_file_in_the_folder_of_the_one_told_nothing_is_found'] = r3['verdict']['paths_differ_by_construction'] == 'no' and not r3['construction']['folders_of_the_first_two_kinds_were_empty_at_the_start']
        r4 = again(ch('I-06', lambda m: m['folder_before'].update({'world_model.json': 'x'}))); c['a_concept_file_that_is_not_the_one_before_is_found'] = not r4['construction']['a_world_model_process_got_the_concept_file_of_its_own_kind_and_no_other_output']
        def iso_bad():
            x = rd(os.path.join(B, 'isolation.json')); x['passed'] = False; x['ok'] -= 1; x['failed'] = [dict(process='naive_I-07.jsonl', role='naive', violations=['Read: path /etc/hosts'])]; json.dump(x, open(os.path.join(B, 'isolation.json'), 'w'))
        r5 = again(iso_bad); c['a_process_that_is_not_isolated_is_not_confirmed_and_is_listed'] = (r5['verdict']['isolated'], r5['verdict']['read']) == ('no', 'not confirmed') and r5['isolation']['findings'][0]['violations'] == ['Read: path /etc/hosts']
        ids3 = {'rule-01'}; wd = os.path.join(tmp, 'form'); os.makedirs(wd); k3 = KINDS[2]
        def f3(W, X, idea):
            json.dump(W, open(os.path.join(wd, 'world_model.json'), 'w')); json.dump(X, open(os.path.join(wd, 'experiment.json'), 'w')); return form_of(k3, idea, wd, ids3)[0]
        X0 = dict(concept='C1', hypothesis='a', two_versions='b', predicted='c', refuted_if='d'); W0 = dict(concepts=[dict(id='C1', concept='x', based_on=['rule-01'])])
        c['form_of_the_world_model_path'] = (f3(W0, X0, dict(from_concept='C1'))['ok'] and not f3(dict(concepts=[dict(id='C1', concept='x', based_on=['rule-99'])]), X0, dict(from_concept='C1'))['ok'] and not f3(W0, X0, dict(from_concept='C9'))['ok']
                                             and not f3(W0, dict(X0, refuted_if=''), dict(from_concept='C1'))['ok'] and not f3(dict(concepts=[]), X0, dict(from_concept='C1'))['ok'] and not f3(dict(concepts=[dict(id='C1', concept='x', based_on=[])]), X0, dict(from_concept='C1'))['ok']
                                             and not f3(W0, dict(X0, concept='C2'), dict(from_concept='C1'))['ok'] and not form_of(KINDS[1], dict(since_why_not='為何不'), wd, ids3)[0]['ok'] and form_of(KINDS[1], dict(since_why_not='既然甲，為何不乙'), wd, ids3)[0]['ok'])
        c['a_batch_of_another_program_is_refused'] = False
        try: cfg('kindpair_1230')
        except SystemExit: c['a_batch_of_another_program_is_refused'] = True
        c['the_registration_file_is_checked_by_git'] = committed('ops/no_such_file_of_this_test.py') is None
    finally:
        shutil.rmtree(bdir(b), ignore_errors=True); shutil.rmtree(ld, ignore_errors=True); shutil.rmtree(tmp, ignore_errors=True)
        if keep is None: os.environ.pop('R2_AGENT_STUB', None)
        else: os.environ['R2_AGENT_STUB'] = keep
    ok = all(c.values()); json.dump(dict(written=I.now(), passed=ok, checks=c), open(os.path.join(EVO, 'results/round2/kind_paths_selftest.json'), 'w'), indent=1)
    print(json.dumps(c, indent=1)); print('selftest', 'passed' if ok else 'NOT PASSED', f'({sum(c.values())} of {len(c)})'); return ok


if __name__ == '__main__':
    a = sys.argv[1:]; step = a[0] if a else ''
    if step == 'selftest': sys.exit(0 if selftest() else 1)
    if len(a) < 2 or step not in ('init', 'run', 'read'): print(__doc__); sys.exit(2)
    if step == 'init': init(a[1], *(int(x) for x in a[2:4]))
    elif step == 'run': run(a[1], a[2] if len(a) > 2 else None)
    else: read(a[1])
