"""Round-closing step of the design evolution, round 2: what a round hands to the next round
(PI 2026-12-25 22:53; docs/ROUND2_ARCHITECTURE.md parts A, C and C6; results/round2/prereg_amendment_2026-12-28a.json, corrected by prereg_amendment_2026-12-28b.json prereg_amendment_2026-12-28c.json and prereg_amendment_2026-12-28d.json).

Everything here is computed by code from files. No language model judges an idea, a concept or a design here. Code sets the sentence patterns, the choice and the order of the lessons; a line on a refuted or confirmed card quotes one mechanism sentence written by an ideator, and the lines on untried and crowded mechanisms rest on the tagger's tags (amendment 2026-12-28f).

  lessons <name> --batches b1 [b2 ...]   the lessons table of the named batches + the newest archive rules + the state of the quick estimator
                                         -> results/round2/learn/<name>/lessons.json, lessons.md (for the mentor), lines.json (for the informed ideator kind)
       process facts (always read)       ideas per ideator kind and cue, mechanism tags, the per-tag cap, isolation drops, mentor rejections with their rule,
                                         specifications whose tag changed, compiler refusals, grammar requests, the lot, the audit lane
       result facts (only with a score)  card outcomes (design against ablation twin), novelty, the arm table. A batch WITHOUT a score marker gives no
                                         result fact: its result files are not opened. A provisional score is marked as such in every row and line.
  take <batch> <name>                    a batch takes ONE lessons table before its first ideator starts: path + SHA-256 + the order of the lesson lines
                                         -> work/round2/<batch>/learn/lessons_taken.json (ops/r2_ideation.py reads it for the informed kind and for the mentor; not in B/, the folder the senior is sent to)
  after-score <batch> [--tick S]         waits for the score markers of a batch (provisional, then final) and writes the lessons table each time; it reads
                                         nothing of the batch's results before a marker exists. STOP file: work/round2/<batch>/learn/STOP
  yield <batch>                          what each step of the idea chain of a batch handed on, per ideator kind -> work/round2/<batch>/learn/chain_yield.json
  selftest                               the rules above on made-up batches in a throw-away tree -> results/round2/learn_selftest.json

Who may see a lesson (amendment 2026-12-28a): the mentor (the whole table) and the ideator kind `lay_medium_one_lesson` (ONE line, chosen by code).
Who may not: the three ignorant ideator kinds, the tagger, the senior (its task text forbids every result newer than the pre-registration).
A lesson is a hypothesis for the next round, not a verdict: card outcomes come from at most a few pairs, and the archive rules are correlations.
Sources of the design: ExpeL (Zhao et al., AAAI 2024, arXiv 2308.10144: insights from compared failures and successes, kept with counts);
LaSR (Grayeli et al., arXiv 2409.09359: a concept library guides only a FRACTION of the search); both opened 2026-12-25.

usage: python ops/r2_learn.py lessons <name> --batches <batch> [...]  |  take <batch> <name>  |  yield <batch>  |  after-score <batch> [--tick 300]  |  selftest
"""
import os, sys, json, glob, time, hashlib, collections
import numpy as np

EVO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(EVO, 'ops'))
RULE = '2026-12-28f'
INFORMED_KIND = 'lay_medium_one_lesson'
CROWDED_MIN, CROWDED_SHARE = 3, 1.0 / 3.0            # a tag is "crowded" when at least 3 ideas and at least one third of the tagged ideas of the real batches carry it
LINE_TYPES = ('confirmed', 'refuted', 'untried', 'rule', 'crowded')      # the types take turns in this order; inside a type the order is drawn by the seed of the batch that takes the table
TAGS = ['wedge self-locking', 'posterior lip or hook', 'elastic expansion preload', 'conforming seat', 'curvature interlock', 'auxetic expansion', 'directional compliance',
        'load-path steering', 'friction area increase', 'suction or sealing']      # the taxonomy of ops/r2_ideation.py (checked in the self-test)
TAG_ZH = {'wedge self-locking': '楔形自鎖（越被往外推就卡得越緊，像門擋）', 'posterior lip or hook': '後緣擋邊或鉤（在靠後的地方做一道擋住的邊）',
          'elastic expansion preload': '彈性撐開預壓（放進去之後自己彈開，頂住上下兩塊骨頭）', 'conforming seat': '貼合座（形狀照著骨頭表面的凹凸，像坐進一個合身的座位）',
          'curvature interlock': '曲面互鎖（靠弧面和弧面互相卡住）', 'auxetic expansion': '拉脹結構（被壓的時候不往旁邊鼓出來，反而往內收緊的格子結構）',
          'directional compliance': '方向性軟硬（往某個方向很軟、往另一個方向很硬）', 'load-path steering': '引導受力路徑（讓力量只走你指定的那條路）',
          'friction area increase': '增加摩擦接觸（讓更多、更有效的面貼住骨頭）', 'suction or sealing': '吸附或密封（像吸盤那樣靠負壓或密封）'}


def bdir(b): return os.path.join(EVO, 'work/round2', b)
def now(): return time.strftime('%Y-%m-%dT%H:%M:%S')
def rd(p): return json.load(open(p))
def sha_file(p): return hashlib.sha256(open(p, 'rb').read()).hexdigest()
def tag_zh(t): return TAG_ZH.get(t, t)


def dump(obj, path):
    os.makedirs(os.path.dirname(path), exist_ok=True); tmp = path + '.tmp'
    json.dump(obj, open(tmp, 'w'), indent=1, ensure_ascii=False); os.replace(tmp, path); return path


# ---- facts of one batch ------------------------------------------------------------------------------------------------------------------
def score_state(b):
    """(label, folder of the score files) by the marker files only: 'final' | 'provisional' | None. No result file is opened here."""
    bd = bdir(b)
    if os.path.exists(os.path.join(bd, 'markers/score.done')) or os.path.exists(os.path.join(bd, 'finish/score_final.done')): return 'final', bd
    if os.path.exists(os.path.join(bd, 'finish/score_provisional.done')): return 'provisional', os.path.join(bd, 'score_provisional')
    return None, None


def process_facts(b):
    """what the idea chain of a batch did, from its own files; no result of a simulation is read"""
    bd = bdir(b); B = os.path.join(bd, 'B'); C = rd(os.path.join(bd, 'config.json')); A = C.get('arm_B', {})
    opt = lambda p, d: rd(os.path.join(B, p)) if os.path.exists(os.path.join(B, p)) else d
    cap = opt('cap.json', {}); tags = cap.get('tags', {}); dirty = set(cap.get('dropped_not_isolated', [])); ideas = []
    for f in sorted(glob.glob(os.path.join(B, 'ideas/I-*.meta.json'))):
        m = rd(f); i = m['idea_id']; idea = opt(f'ideas/{i}.json', {})
        tf = opt(f'tags/{i}.json', {})
        ideas.append(dict(idea_id=i, ideator_kind=m.get('ideator_kind', 'lay_medium'), cue=m.get('cue'), wrote_an_idea='idea_sha256' in m, tag=tags.get(i) or (None if i in dirty else (tf.get('tag') or None)),
                          dropped_not_isolated=i in dirty, lesson_type=m.get('lesson_type'), lesson_id=m.get('lesson_id'), clue_words_in_idea=m.get('clue_words_in_idea'), seconds=m.get('seconds'),
                          mechanism_one_sentence=idea.get('mechanism_one_sentence')))
    men = opt('mentor.json', {}); lot = opt('lot.json', {}); au = opt('audit.json', {})
    spec_tags = {os.path.basename(f)[:4]: rd(f).get('tag') for f in sorted(glob.glob(os.path.join(B, 'tags_spec/I-??.json')))}
    drift = [dict(idea_id=i, idea_tag=tags.get(i), specification_tag=t) for i, t in sorted(spec_tags.items()) if tags.get(i) and t and str(t).strip().lower() != str(tags[i]).strip().lower()]
    comp = opt('compiled.json', {}).get('rows', []); refused = []      # a specification (or its twin) that did not build: the failed checks of the compiler, or its error text
    for r in comp:
        for part in ('spec', 'twin'):
            for h, v in sorted((r.get(part) or {}).items()):
                if not v.get('built'): refused.append(dict(idea_id=r['idea_id'], part=part, height=h, message=str(v.get('failed'))[:300]))
    return dict(batch=b, round=C.get('round'), test=bool(C.get('test')), created=C.get('created'), n_naive=A.get('n_naive'), per_tag_cap=A.get('per_tag_cap'),
                ideator_kinds=[k['name'] for k in (A.get('ideator_kinds') or [dict(name='lay_medium')])], ideas=ideas,
                cap=dict(kept=cap.get('kept', []), over_cap=cap.get('over_cap', []), no_tag=cap.get('no_tag', []), dropped_not_isolated=sorted(dirty), dropped_clue_in_the_idea=cap.get('dropped_clue_in_the_idea', [])),
                mentor=dict(built=[x.get('idea_id') for x in men.get('built', [])], rejected=[dict(idea_id=x.get('idea_id'), rule=x.get('rule'), evidence=str(x.get('evidence', ''))[:300]) for x in men.get('rejected', [])],
                            grammar_requests=[str(g)[:300] for g in men.get('grammar_requests', [])]),
                tag_changed_by_the_rewrite=drift, compiler_refusals=refused,
                compiled=[dict(idea_id=r['idea_id'], built_both_heights=r.get('built_both_heights'), twin_built=r.get('twin_built'), mechanism_kept=r.get('mechanism_kept'), candidate=r.get('candidate'), beyond_floor=r.get('beyond_floor')) for r in comp],
                lot=dict(kept=lot.get('kept', []), not_candidates=lot.get('not_candidates', {}), not_selected_by_draw=lot.get('not_selected_by_draw', [])),
                audit_lane=dict(drawn=au.get('drawn'), built_both_heights=au.get('built_both_heights'), why=au.get('why')), senior_shown_earlier_results=senior_mark(b))


def senior_mark(b):
    """what the senior of a batch was shown of earlier results, read from its session log by the checks of the ideation program (amendment 2026-12-28e):
    a list of findings (empty = none found), or None when there is no log to read. A card of a batch with findings is a prediction made with that knowledge."""
    import r2_ideation as I
    f = os.path.join(bdir(b), 'B/senior.process.json')
    if not os.path.exists(f): return None
    log = os.path.join(EVO, rd(f).get('log') or ''); keep = I.EVO
    if not os.path.isfile(log): return None
    try: I.EVO = EVO; return I.senior_blind(log) + I.senior_shown(log, b)
    finally: I.EVO = keep


def request_head(g):
    """the head phrase of a grammar request: the text before the first ':' or '(' in lower case, spaces made single. No meaning is judged: two requests are
    the same row only when their head phrases are the same text."""
    import re
    return re.sub(r'\s+', ' ', re.split(r'[:(]', str(g), maxsplit=1)[0]).strip().lower()


def mu_table(b):
    """the required-friction table the score of a batch read: the mirror of the batch when there is one, else the official table -> (path, rows by case)"""
    import csv
    for f in (os.path.join(EVO, 'results/round2', 'chain_' + b, 'mu_req_field.csv'), os.path.join(EVO, 'results/method/mu_req_field.csv')):
        if os.path.exists(f): return os.path.relpath(f, EVO), {r['design']: r for r in csv.DictReader(open(f))}
    return None, {}


def card_certain(c, T):
    """Is the sign of a card's difference decided? The table marks a case as a LOWER BOUND when one of its six windows did not reach its evaluation moment:
    the true value is that number or more. "The design needs MORE friction than the twin" is then decided only when the twin's value is exact, and
    "the design needs LESS" only when the design's value is exact. certain: True | False | None (inconclusive card, or no number)."""
    tr = lambda p: str((T.get(p) or {}).get('lower_bound', '')).strip().lower() in ('true', '1'); nr = lambda p: sorted(k[len('reached_'):] for k, v in (T.get(p) or {}).items() if k.startswith('reached_') and str(v).strip().lower() == 'false')
    lbd = bool(c['lower_bound']) if c.get('lower_bound') is not None else tr(c.get('case')); lbt = bool(c['lower_bound_twin']) if c.get('lower_bound_twin') is not None else tr(c.get('twin_case')); d = c.get('difference')
    cell = lambda p: str((T.get(p) or {}).get('lower_bound', '')).strip().lower() in ('true', '1', 'false', '0')
    known = (c.get('lower_bound') is not None and c.get('lower_bound_twin') is not None) or (cell(c.get('case')) and cell(c.get('twin_case')))      # no mark to read = not decided; a row without the column, or an empty cell, is no mark (amendment 2026-12-28f)
    certain = None if (d is None or c.get('outcome') not in ('confirmed', 'refuted')) else (False if not known else (not lbt if d > 0 else not lbd))
    st = lambda p: (str((T.get(p) or {}).get('source') or '').split('/')[0] or None); sd, s2 = st(c.get('case')), st(c.get('twin_case'))      # the screening set a case's row comes from (first part of the source column); the pre-registration asks for the same screening pass for design and twin
    return dict(lower_bound=lbd, lower_bound_twin=lbt, windows_not_reached=nr(c.get('case')), windows_not_reached_twin=nr(c.get('twin_case')), certain=certain, lower_bound_marks_found=bool(known),
                screening_set=sd, screening_set_twin=s2, same_screening_set=(sd == s2) if (sd and s2) else None)


def result_facts(b):
    """card outcomes, novelty and the arm table of a batch, ONLY when a score marker exists; else {'score': None} and no file is opened"""
    label, d = score_state(b)
    if label is None: return dict(score=None, why='no score marker: the results of this batch are not read')
    opt = lambda p: rd(os.path.join(d, p)) if os.path.exists(os.path.join(d, p)) else None
    cs, nv, ar = opt('cards_scored.json'), opt('novelty.json'), opt('arms.json')
    short = (opt('retarget/final.json') or {}).get('still_short', []); tf, MT = mu_table(b)
    cards = [dict(dict(design=c.get('design'), idea_id=c.get('idea_id'), predicted_direction=c.get('predicted_direction'), case=c.get('case'), twin_case=c.get('twin_case'), mu_req=c.get('mu_req'), mu_req_twin=c.get('mu_req_twin'),
                       difference=c.get('difference'), floor=c.get('floor'), outcome=c.get('outcome'), why=c.get('why')), **card_certain(c, MT)) for c in (cs or {}).get('cards', [])]
    ds = (opt('designs.json') or {}).get('designs', []); case_ids = sorted(v for x in ds for v in (x.get('case_ids') or {}).values())
    nov = [dict(design=x.get('design'), arm=x.get('arm'), distance_to_archive=x.get('distance_to_archive'), new=x.get('new')) for x in (nv or {}).get('designs', (nv or {}).get('rows', []))]
    return dict(score=label, score_files=os.path.relpath(d, EVO), cards=cards, card_counts=(cs or {}).get('counts'), novelty=nov, novelty_floor=(nv or {}).get('novelty_floor'), windows_still_short_after_the_retarget_passes=short, lower_bound_marks_from=tf, case_ids=case_ids,
                per_arm=(ar or {}).get('per_arm'), files_missing=[n for n, v in (('cards_scored.json', cs), ('novelty.json', nv), ('arms.json', ar)) if v is None])


def chain_yield(b):
    """how many ideas each step of the idea chain of a batch handed on, per ideator kind (from the chain's own files; no result of a simulation is read)
    -> work/round2/<batch>/learn/chain_yield.json. The measures (1) to (4) of amendment 2026-12-28a for one batch; descriptive only."""
    P = process_facts(b); bd = bdir(b); B = os.path.join(bd, 'B'); opt = lambda p, d: rd(os.path.join(B, p)) if os.path.exists(os.path.join(B, p)) else d
    LT = rd(os.path.join(bd, 'learn/lessons_taken.json')) if os.path.exists(os.path.join(bd, 'learn/lessons_taken.json')) else None
    crowded = set(rd(os.path.join(EVO, LT['lessons']))['crowded_tags']) if LT else set()
    cards = opt('cards/HASHES.json', {}).get('cards', {}); built = set(P['mentor']['built']); lotk = {k['idea_id'] for k in P['lot']['kept']}; comp = {r['idea_id']: r for r in P['compiled']}; kinds = collections.OrderedDict()
    for i in P['ideas']:
        k = kinds.setdefault(i['ideator_kind'], dict(kind=i['ideator_kind'], processes=0, wrote_an_idea=0, tagged=0, distinct_tags=set(), outside_the_crowded_tags=0, clue_repeated=0, not_isolated=0, kept_by_the_cap=0, cards=0, cards_refutable=0,
                                                     specifications=0, built_both_heights_with_twin=0, candidates=0, in_the_lot=0, ideas=[]))
        c = comp.get(i['idea_id'], {}); k['processes'] += 1; k['wrote_an_idea'] += bool(i['wrote_an_idea']); k['tagged'] += bool(i['tag']); k['clue_repeated'] += bool(i.get('clue_words_in_idea')); k['not_isolated'] += bool(i['dropped_not_isolated'])
        if i['tag']: k['distinct_tags'].add(i['tag']); k['outside_the_crowded_tags'] += i['tag'] not in crowded
        k['kept_by_the_cap'] += i['idea_id'] in P['cap']['kept']; k['cards'] += i['idea_id'] in cards; k['cards_refutable'] += bool(cards.get(i['idea_id'], {}).get('refutable')); k['specifications'] += i['idea_id'] in built
        k['built_both_heights_with_twin'] += bool(c.get('built_both_heights') and c.get('twin_built')); k['candidates'] += bool(c.get('candidate')); k['in_the_lot'] += i['idea_id'] in lotk
        k['ideas'].append(dict(idea_id=i['idea_id'], cue=i['cue'], tag=i['tag'], lesson_id=i.get('lesson_id'), lesson_type=i.get('lesson_type'), clue_words_in_idea=i.get('clue_words_in_idea'), seconds=i.get('seconds'), mechanism_one_sentence=i['mechanism_one_sentence']))
    for k in kinds.values(): k['distinct_tags'] = sorted(k['distinct_tags'])
    iso = opt('isolation.json', {}); mc = opt('mentor.checked.json', {}); tot = lambda key: sum(k[key] for k in kinds.values())
    out = dict(written=now(), rule=RULE, batch=b, test=P['test'], lessons_taken=(dict(table=LT['name'], lessons_sha256=LT['lessons_sha256'], first_line_types=[x['type'] for x in LT['lines'][:4]]) if LT else None), crowded_tags_of_the_table_taken=sorted(crowded),
               steps=collections.OrderedDict((key, tot(key)) for key in ('processes', 'wrote_an_idea', 'tagged', 'clue_repeated', 'not_isolated', 'kept_by_the_cap', 'cards', 'cards_refutable', 'specifications', 'built_both_heights_with_twin', 'candidates', 'in_the_lot')),
               distinct_tags=sorted({t for k in kinds.values() for t in k['distinct_tags']}), kinds=list(kinds.values()), cap=P['cap'], mentor=dict(built=len(P['mentor']['built']), rejected=P['mentor']['rejected'], grammar_requests=P['mentor']['grammar_requests'], checked=mc),
               tag_changed_by_the_rewrite=P['tag_changed_by_the_rewrite'], compiler_refusals=P['compiler_refusals'], lot=P['lot'],
               isolation=dict(passed=iso.get('passed'), processes=iso.get('processes'), ok=iso.get('ok'), failed=[dict(process=r.get('process'), violations=r.get('violations')) for r in iso.get('failed', [])], one_tier_rows=iso.get('one_tier_rows')),
               note='counts of one batch; a test batch is a rehearsal of the program steps and not a result. No difference between kinds can be claimed from one batch (amendment 2026-12-28a, no_claim)')
    dump(out, os.path.join(bd, 'learn/chain_yield.json')); print('chain yield ' + b + ': ' + ', '.join(f'{k} {v}' for k, v in out['steps'].items()) + f"; distinct tags {len(out['distinct_tags'])}; isolation {'passed' if iso.get('passed') else 'NOT PASSED' if iso else 'not run'}"); return out


# ---- what the archive already says -------------------------------------------------------------------------------------------------------
def archive_rules():
    """the newest rules file of ops/principles.py: rules that hold at the same height (computed there; nothing is recomputed here)"""
    fs = sorted(glob.glob(os.path.join(EVO, 'results/principles/features_*.json')))
    if not fs: return dict(file=None, rules=[])
    F = rd(fs[-1]); rules = []
    try: import principles as P; ZH, TZH = P.ZH, P.TZH
    except Exception: ZH, TZH = {}, {}
    for target, cor in F.get('correlations', {}).items():
        for feat, d in cor.items():
            if d.get('rule'): rules.append(dict(target=target, feature=feat, rho_at_same_height=d.get('rho_at_same_height'), ci90=d.get('ci90_at_same_height'), by_family=d.get('by_family_at_same_height'),
                                                feature_zh=ZH.get(feat, feat), target_zh=TZH.get(target, target)))
    return dict(file=os.path.relpath(fs[-1], EVO), date=F.get('date'), n=F.get('n'), rules=sorted(rules, key=lambda r: -abs(r['rho_at_same_height'] or 0)),
                note='correlations inside a family with the height removed; hypotheses, not causes')


def estimator_state():
    """the newest validation file of the quick estimator (ops/surrogate_fit.py): its date and the number of rows it was fitted on. The gain of a round
    (drop of the grouped validation error after the round's rows are added) needs the round's rows in the tables the estimator reads."""
    fs = sorted(glob.glob(os.path.join(EVO, 'results/surrogate/validation_*.json')))
    if not fs: return dict(file=None)
    V = rd(fs[-1]); ex = V.get('rows_excluded_no_genes'); ex = ex.get('excluded', []) if isinstance(ex, dict) else (ex if isinstance(ex, list) else [])
    return dict(file=os.path.relpath(fs[-1], EVO), date=V.get('date'), rows_with_genes=V.get('rows_with_genes'), n_groups=V.get('n_groups_all'), left_out_no_genes=sorted(ex),
                note='a design without a gene vector is left out of the estimator: the grammar designs of the idea chain and of the random control do not teach it; their results reach the next round by this table only')


# ---- the table ----------------------------------------------------------------------------------------------------------------------------
def table(batches):
    P = [process_facts(b) for b in batches]; R = {b: result_facts(b) for b in batches}; real = [p for p in P if not p['test']]
    per_tag = collections.OrderedDict()
    for p in P:
        res = R[p['batch']]; oc = {c['idea_id']: c for c in res.get('cards', [])} if res.get('score') else {}
        in_lot = {k['idea_id']: k for k in p['lot']['kept']}
        for i in p['ideas']:
            if not i['tag']: continue
            t = per_tag.setdefault(i['tag'], dict(tag=i['tag'], in_taxonomy=i['tag'] in TAGS, ideas=0, ideas_in_real_batches=0, kept_by_the_cap=0, built_by_the_mentor=0, in_the_lot=0,
                                                  cards=dict(confirmed=0, refuted=0, inconclusive=0), cards_with_lower_bounds=dict(confirmed=0, refuted=0, not_decided=0), cards_provisional=0, batches=[]))
            t['ideas'] += 1; t['ideas_in_real_batches'] += not p['test']; t['kept_by_the_cap'] += i['idea_id'] in p['cap']['kept']; t['built_by_the_mentor'] += i['idea_id'] in p['mentor']['built']
            t['in_the_lot'] += i['idea_id'] in in_lot
            if p['batch'] not in t['batches']: t['batches'].append(p['batch'])
            c = oc.get(i['idea_id'])
            if c and c.get('outcome') in t['cards']:
                t['cards'][c['outcome']] += 1; t['cards_provisional'] += res['score'] == 'provisional'
                if c['outcome'] in ('confirmed', 'refuted'): t['cards_with_lower_bounds'][c['outcome'] if c.get('certain') is True else 'not_decided'] += 1
    tagged = sum(t['ideas_in_real_batches'] for t in per_tag.values())
    crowded = [t['tag'] for t in per_tag.values() if t['ideas_in_real_batches'] >= CROWDED_MIN and tagged and t['ideas_in_real_batches'] / tagged >= CROWDED_SHARE]
    untried = [t for t in TAGS if t not in per_tag]
    spec_only = sorted({d['specification_tag'] for p in P for d in p['tag_changed_by_the_rewrite'] if d.get('specification_tag') in untried})      # no idea carries the tag, but a rewritten specification does; no design with it was simulated
    est = estimator_state(); left = set(est.get('left_out_no_genes') or [])
    est['batches'] = {b: dict(cases=len(R[b]['case_ids']), left_out=len(left & set(R[b]['case_ids']))) for b in batches if R[b].get('score') and R[b].get('case_ids')}
    cards = []
    for p in P:
        res = R[p['batch']]
        if not res.get('score') or p['test']: continue
        idea = {i['idea_id']: i for i in p['ideas']}
        for c in res.get('cards', []):
            i = idea.get(c['idea_id'], {}); cards.append(dict(c, batch=p['batch'], score=res['score'], tag=i.get('tag'), ideator_kind=i.get('ideator_kind'), mechanism_one_sentence=i.get('mechanism_one_sentence')))
    greq = collections.OrderedDict()      # one row per HEAD PHRASE (the text before the first ':' or '('): the mentor words the same request differently from batch to batch, and the head phrase is what repeats
    for p in P:
        for g in p['mentor']['grammar_requests']:
            r = greq.setdefault(request_head(g), dict(request=request_head(g), times=0, batches=[], texts=[])); r['times'] += 1; r['texts'].append(dict(batch=p['batch'], text=g))
            if p['batch'] not in r['batches']: r['batches'].append(p['batch'])
    return dict(rule=RULE, written=now(), batches=list(batches), test=any(p['test'] for p in P), provisional=any(R[b].get('score') == 'provisional' for b in batches),
                scores={b: R[b].get('score') for b in batches}, tagged_ideas_in_real_batches=tagged,
                per_tag=list(per_tag.values()), crowded_tags=crowded, untried_tags=untried, untried_but_named_by_a_rewritten_specification=spec_only, cards=cards,
                tag_changed_by_the_rewrite=[dict(d, batch=p['batch']) for p in P for d in p['tag_changed_by_the_rewrite']],
                mentor_rejections=[dict(r, batch=p['batch']) for p in P for r in p['mentor']['rejected']], compiler_refusals=[dict(r, batch=p['batch']) for p in P for r in p['compiler_refusals']],
                not_candidates=[dict(idea_id=i, why=w, batch=p['batch']) for p in P for i, w in p['lot']['not_candidates'].items()],
                grammar_requests=sorted(greq.values(), key=lambda r: (-len(r['batches']), -r['times'])), archive_rules=archive_rules(), estimator=est,
                process=P, results=R,
                limits=['a card outcome rests on one pair (design against twin) from tied screening at the loosened height', 'a provisional score may change: its rows and lines carry the mark',
                        'archive rules are correlations inside a family', 'a batch without a score marker gives process facts only', 'the screening set of design and twin is listed with every card (the pre-registration asks for the same screening pass; the noise floor was not set from differences between retarget passes); a card whose sets differ still gives a lesson line when its sign is decided',
                        'a card whose difference is not decided because a value is a lower bound (a window of the case did not reach its evaluation moment) is listed with a mark and gives no lesson line; the mark is computed here from the table the score read, the stored score is not changed',
                        '"never tried" is counted by the tag of the idea; a tag that only a rewritten specification carries is named beside the list',
                        'the sentence patterns, the choice and the order of the lines are set by code; two things in them come from language models: the mechanism sentence quoted in a card line was written by an ideator process, and the mechanism tag of an idea (on which the lines "never tried" and "crowded" rest) was given by a blind tagger process', 'a card that predicted another direction than "lower" gives no lesson line'])


def lines(T):
    """lesson lines for the informed ideator kind: lay words, no design id, no number of a design. One line = one fact of the table."""
    L = []; add = lambda typ, zh, en, src: L.append(dict(id=f'{typ}-{sum(1 for x in L if x["type"] == typ) + 1:02d}', type=typ, text=zh, english=en, source=src, provisional=bool(src.get('score') == 'provisional')))
    for c in T['cards']:
        m = c.get('mechanism_one_sentence')
        if not m or c.get('outcome') not in ('confirmed', 'refuted') or c.get('certain') is not True: continue
        if c.get('predicted_direction') != 'lower': continue      # amendment 2026-12-28f: the two sentences below say "needed less friction"; a card that predicted another direction gets no line until a sentence is written for it
        mark = '（這是暫定結果，之後可能更正。）' if c['score'] == 'provisional' else ''
        if c['outcome'] == 'confirmed':
            add('confirmed', f'電腦模擬已經做過一組對照實驗：同一個支架做兩份，一份有、一份沒有下面這個設計。結果「有」的那一份明顯比較不需要靠摩擦力就能留在原位，也就是這個道理在模擬裡是有用的。{mark}'
                             f'那個設計的道理是：「{m}」。同樣的道理也許可以用到完全不同的形狀上。',
                'a card was confirmed: the design needed less friction than its ablation twin; the mechanism sentence of the idea is quoted', dict(batch=c['batch'], idea_id=c['idea_id'], score=c['score']))
        else:
            add('refuted', f'電腦模擬已經做過一組對照實驗：同一個支架做兩份，一份有、一份沒有下面這個設計。結果兩份幾乎一樣，或者「有」的那一份反而更差，也就是這個道理在模擬裡沒有發揮作用。{mark}'
                           f'那個設計的道理是：「{m}」。可以想想它為什麼沒用，或者反過來做會怎樣。',
                'a card was refuted: the design did not need less friction than its ablation twin; the mechanism sentence of the idea is quoted', dict(batch=c['batch'], idea_id=c['idea_id'], score=c['score']))
    for t in T['untried_tags']:
        add('untried', f'到目前為止，沒有任何一位發想者提過這個方向：{tag_zh(t)}。它不一定行得通，你也不一定要用；如果它讓你想到什麼，可以從這裡出發。',
            f'no idea of any batch carries the tag "{t}"', dict(tag=t))
    for r in T['archive_rules']['rules']:
        d = '小' if (r['rho_at_same_height'] or 0) < 0 else '大'
        add('rule', f'以前用電腦模擬過的一批支架裡（高度相同的互相比較），看得到一個規律：{r["feature_zh"]}越大，{r["target_zh"]}越{d}。這只是統計上一起出現，不保證是原因，而且不是每一種支架都成立。',
            f'archive rule: {r["feature"]} against {r["target"]}, rank correlation at the same height {r["rho_at_same_height"]}', dict(file=T['archive_rules']['file'], target=r['target'], feature=r['feature']))
    for t in T['crowded_tags']:
        n = next(x['ideas_in_real_batches'] for x in T['per_tag'] if x['tag'] == t)
        add('crowded', f'在你之前已經有 {T["tagged_ideas_in_real_batches"]} 位發想者各自提過點子，其中 {n} 位想到的是同一類做法：{tag_zh(t)}。這一類已經有很多人在試了；不屬於這一類的做法還很少。',
            f'{n} of {T["tagged_ideas_in_real_batches"]} tagged ideas of the real batches carry the tag "{t}"', dict(tag=t))
    return L


def line_order(L, seed):
    """the order in which the informed ideas of a batch get their lines: the types take turns (LINE_TYPES), inside a type the order is drawn by the seed"""
    rng = np.random.default_rng(int(seed)); by = {t: [x for x in L if x['type'] == t] for t in LINE_TYPES}
    for t in LINE_TYPES: by[t] = [by[t][i] for i in rng.permutation(len(by[t]))]
    out = []
    while any(by.values()):
        for t in LINE_TYPES:
            if by[t]: out.append(by[t].pop(0))
    return out


def page(T, L):
    """lessons.md: the table as a page for the mentor. English first, then the same content in Chinese."""
    wl = lambda t: ' / '.join(str((t.get('cards_with_lower_bounds') or {}).get(k, '-')) for k in ('confirmed', 'refuted', 'not_decided'))
    tr = lambda t: f"| {t['tag']} | {t['ideas']} | {t['kept_by_the_cap']} | {t['built_by_the_mentor']} | {t['in_the_lot']} | {t['cards']['confirmed']} / {t['cards']['refuted']} / {t['cards']['inconclusive']} | {wl(t)} |"
    cz = dict(confirmed='成立', refuted='被推翻', inconclusive='沒有結論'); sc = lambda s: ' (PROVISIONAL)' if s == 'provisional' else ''
    sets_en = lambda c: (f" Screening sets: design {c['screening_set']}, twin {c['screening_set_twin']}" + (' (the same).' if c.get('same_screening_set') else ' (NOT the same set: the difference also holds the difference between two screening passes).')) if c.get('screening_set') and c.get('screening_set_twin') else ''
    sets_zh = lambda c: (f"篩選批次：設計 {c['screening_set']}，對照設計 {c['screening_set_twin']}" + ('（同一批）。' if c.get('same_screening_set') else '（不是同一批：差值裡也含兩次篩選之間的差）。')) if c.get('screening_set') and c.get('screening_set_twin') else ''
    E = [f"# Lessons table `{T.get('name', '')}` (generated {T['written']}; do not edit by hand)", '',
         f"Computed by `ops/r2_learn.py` from the files of the batches {', '.join(T['batches'])}. Rule: amendment {RULE}. " + ('**TEST table: it holds a test batch and must not be taken by a real batch.** ' if T['test'] else '') +
         ('**It holds a PROVISIONAL score.** ' if T['provisional'] else ''),
         'Every row is a fact from a file. A lesson is a hypothesis for the next round, not a verdict. "Similar ideas failed" is still no reason to reject an idea (mentor rule 2).', '',
         '## Mechanisms tried', '', '| mechanism tag | ideas | kept by the cap | built by the mentor | in the lot | cards by the score: confirmed / refuted / inconclusive | the same cards when lower bounds are respected: confirmed / refuted / not decided |', '|---|---|---|---|---|---|---|'] + [tr(t) for t in T['per_tag']] + ['',
         'Crowded (at least 3 ideas and one third of the tagged ideas of the real batches): ' + (', '.join(T['crowded_tags']) or 'none') + '.',
         'Never tried (tags of the taxonomy without an idea): ' + (', '.join(T['untried_tags']) or 'none') + '.' + (' Of these, a rewritten specification carries: ' + ', '.join(T['untried_but_named_by_a_rewritten_specification']) + ' (see "Where the chain lost ideas"); no design with these tags was simulated.' if T['untried_but_named_by_a_rewritten_specification'] else ''), '', '## Card outcomes (design against its ablation twin, required friction at the loosened height)', '']
    E += [f"- {c['batch']} {c['design']} (idea {c['idea_id']}, tag {c['tag']}): **{c['outcome']}**{sc(c['score'])}; required friction {c['mu_req']} against twin {c['mu_req_twin']}, difference {c['difference']}, floor {c['floor']}.{' Lower bound: design ' + ('yes' if c.get('lower_bound') else 'no') + ', twin ' + ('yes' if c.get('lower_bound_twin') else 'no') + '.' if (c.get('lower_bound') or c.get('lower_bound_twin')) else ''}{' NOT DECIDED (the comparison rests on a lower bound): no lesson line.' if c.get('certain') is False else ''}{sets_en(c)} Mechanism: {c['mechanism_one_sentence']}" for c in T['cards']] or ['- none (no batch of this table has a score).']
    sm = [(p['batch'], p.get('senior_shown_earlier_results')) for p in T['process'] if p.get('senior_shown_earlier_results')]
    E += [f"- Batch {b}: its senior was shown results of earlier batches before it wrote the cards ({len(v)} finding(s): {'; '.join(v[:4])}). The cards of this batch are predictions made with that knowledge." for b, v in sm]
    nd = [c for c in T['cards'] if c.get('certain') is False]
    if nd: E += ['', f"Of the {sum(1 for c in T['cards'] if c['outcome'] in ('confirmed', 'refuted'))} cards the score calls confirmed or refuted, {len(nd)} are not decided when lower bounds are respected ({', '.join(c['batch'] + ' ' + c['design'] for c in nd)})."]
    E += ['', '## Where the chain lost ideas', ''] + [f"- {d['batch']} {d['idea_id']}: the tag changed in the rewrite ({d['idea_tag']} -> {d['specification_tag']}); the design was not a candidate of the lot." for d in T['tag_changed_by_the_rewrite']]
    E += [f"- {r['batch']} {r['idea_id']}: rejected by the mentor, rule {r['rule']}: {r['evidence']}" for r in T['mentor_rejections']] + [f"- {r['batch']} {r['idea_id']} ({r['part']}, height {r['height']}): did not build: {r['message']}" for r in T['compiler_refusals']]
    if not (T['tag_changed_by_the_rewrite'] or T['mentor_rejections'] or T['compiler_refusals']): E.append('- nothing recorded.')
    E += ['', '## Grammar requests (what the Design Grammar could not express)', ''] + ([f"- (asked {g['times']}x, in {len(g['batches'])} batch(es): {', '.join(g['batches'])}) {g['request']}. Last wording: {g['texts'][-1]['text']}" for g in T['grammar_requests']] or ['- none.'])
    A = T['archive_rules']; E += ['', f"## Rules of the archive ({A.get('file')}, generated {A.get('date')})", '']
    E += [f"- {r['feature']} against {r['target']}: rank correlation at the same height {r['rho_at_same_height']} (90 % interval {r['ci90']}); by family {r['by_family']}" for r in A['rules']] or ['- no rule passes the threshold.']
    S = T['estimator']; E += ['', '## Quick estimator', '', f"- newest validation file: {S.get('file')} (date {S.get('date')}, {S.get('rows_with_genes')} rows, {S.get('n_groups')} design groups; {len(S.get('left_out_no_genes') or [])} cases left out for want of a gene vector). {S.get('note', '')}"] + [f"- batch {b}: {v['left_out']} of its {v['cases']} cases are left out of the estimator." for b, v in (S.get('batches') or {}).items()] + ['',
                               '## Limits', ''] + [f'- {x}' for x in T['limits']]
    Z = ['', '---', '', f"# 課本表 `{T.get('name', '')}`（{T['written']} 自動產生；不要手改）", '',
         f"由 `ops/r2_learn.py` 從批次 {'、'.join(T['batches'])} 的檔案算出。規則：修訂 {RULE}。" + ('**測試用的表：裡面有測試批次，正式批次不可以取用。**' if T['test'] else '') + ('**裡面有暫定計分。**' if T['provisional'] else ''),
         '每一列都是檔案裡的事實。課本裡的每一條都是下一輪要檢驗的假設，不是判決。「類似的點子失敗過」仍然不是退回點子的理由（指導者規則 2）。', '',
         '## 試過的機制', '', '| 機制標籤 | 點子數 | 通過同類上限 | 指導者寫成規格 | 進入抽籤名單 | 實驗卡（照計分）成立／被推翻／沒有結論 | 同一批卡把下限值算進去之後 成立／被推翻／沒有定論 |', '|---|---|---|---|---|---|---|'] + [tr(t) for t in T['per_tag']] + ['',
         '太擠的機制（正式批次裡至少 3 個點子、且佔有標籤點子的三分之一以上）：' + ('、'.join(T['crowded_tags']) or '無') + '。',
         '還沒有人提過的機制（分類表裡沒有任何點子的標籤）：' + ('、'.join(T['untried_tags']) or '無') + '。' + ('其中有改寫後的規格帶著這些標籤：' + '、'.join(T['untried_but_named_by_a_rewritten_specification']) + '（見「點子在哪一步被擋下」）；帶這些標籤的設計都沒有模擬過。' if T['untried_but_named_by_a_rewritten_specification'] else ''), '', '## 實驗卡結果（設計對上拿掉機制的對照設計，鬆配合高度下的所需摩擦係數）', '']
    Z += [f"- {c['batch']} {c['design']}（點子 {c['idea_id']}，標籤 {c['tag']}）：**{cz.get(c['outcome'], c['outcome'])}**{'（暫定）' if c['score'] == 'provisional' else ''}；所需摩擦係數 {c['mu_req']}，對照設計 {c['mu_req_twin']}，差 {c['difference']}，門檻 {c['floor']}。{'下限值：設計' + ('是' if c.get('lower_bound') else '否') + '、對照設計' + ('是' if c.get('lower_bound_twin') else '否') + '。' if (c.get('lower_bound') or c.get('lower_bound_twin')) else ''}{'沒有定論（比較建立在下限值上）：不產生線索。' if c.get('certain') is False else ''}{sets_zh(c)}機制：{c['mechanism_one_sentence']}" for c in T['cards']] or ['- 無（這張表裡沒有已計分的批次）。']
    Z += [f"- 批次 {b}：寫實驗卡的資深者在寫卡之前看到了先前批次的結果（{len(v)} 項：{'；'.join(v[:4])}）。這一批的實驗卡是在知道那些結果的情況下寫的預測。" for b, v in sm]
    if nd: Z += ['', f"計分程式判為成立或被推翻的 {sum(1 for c in T['cards'] if c['outcome'] in ('confirmed', 'refuted'))} 張實驗卡裡，把下限值算進去之後有 {len(nd)} 張沒有定論（{'、'.join(c['batch'] + ' ' + c['design'] for c in nd)}）。"]
    Z += ['', '## 點子在哪一步被擋下', ''] + [f"- {d['batch']} {d['idea_id']}：改寫後標籤變了（{d['idea_tag']} -> {d['specification_tag']}），沒有進入抽籤名單。" for d in T['tag_changed_by_the_rewrite']]
    Z += [f"- {r['batch']} {r['idea_id']}：被指導者退回，規則 {r['rule']}：{r['evidence']}" for r in T['mentor_rejections']] + [f"- {r['batch']} {r['idea_id']}（{'對照設計' if r['part'] == 'twin' else '設計'}，撐高 {r['height']}）：沒有建成：{r['message']}" for r in T['compiler_refusals']]
    if not (T['tag_changed_by_the_rewrite'] or T['mentor_rejections'] or T['compiler_refusals']): Z.append('- 沒有紀錄。')
    Z += ['', '## 設計文法的擴充要求（文法還表達不了的東西）', ''] + ([f"- （提出 {g['times']} 次，{len(g['batches'])} 個批次：{'、'.join(g['batches'])}）{g['request']}。最近一次的寫法：{g['texts'][-1]['text']}" for g in T['grammar_requests']] or ['- 無。'])
    Z += ['', f"## 舊設計的規律（{A.get('file')}，{A.get('date')} 產生）", ''] + ([f"- 同一撐高量下，{r['feature_zh']}越大，{r['target_zh']}越{'小' if (r['rho_at_same_height'] or 0) < 0 else '大'}（等級相關 {r['rho_at_same_height']}，90 % 區間 {r['ci90']}；各家族 {r['by_family']}）" for r in A['rules']] or ['- 沒有規律達到門檻。'])
    Z += ['', '## 快速估計器', '', f"- 最新的驗證檔：{S.get('file')}（{S.get('date')}，{S.get('rows_with_genes')} 筆、{S.get('n_groups')} 組設計；{len(S.get('left_out_no_genes') or [])} 個案例因為沒有基因向量而沒有放進去）。沒有基因向量的設計不在估計器裡：點子鏈與隨機對照的文法設計教不到它，它們的結果只經由這張表傳到下一輪。"] + [f"- 批次 {b}：{v['cases']} 個案例裡有 {v['left_out']} 個不在估計器裡。" for b, v in (S.get('batches') or {}).items()] + ['',
          '## 限制', '', '- 一張實驗卡的結果只來自一組對照（設計對上對照設計），而且是鬆配合高度下的黏合篩選。', '- 暫定計分可能更正：相關的列與句子都有標記。', '- 舊設計的規律是同一家族內的相關，不是因果。',
          '- 沒有計分標記的批次只提供流程事實。', '- 每張實驗卡都列出設計與對照設計各自來自哪一批篩選（預先註冊要求同一次篩選；門檻不是從兩次重新瞄準之間的差訂出來的）；兩邊不同批的卡，只要差值方向有定論，仍然產生線索。', '- 有一個值是下限值（該案例有視窗沒有到達評估點）而使差值方向沒有定論的實驗卡會標出來，而且不產生線索；這個標記是本程式從計分所讀的表算出來的，已存的計分不改。', '- 「還沒有人提過」是照點子的標籤算的；只出現在改寫後規格上的標籤列在名單旁邊。', '- 句型、哪些句子進課本、句子的順序都由程式決定；句子裡有兩樣東西來自語言模型：實驗卡線索句裡引用的那一句機制說明是發想者寫的，點子的機制標籤（「沒有人提過」與「太擠」兩類句子的依據）是一個看不到作者的標籤程序判的。', '- 預測方向不是「比較低」的實驗卡不產生線索。']
    return '\n'.join(E + Z) + '\n'


def lessons(name, batches):
    T = table(batches); T['name'] = name; L = lines(T); d = os.path.join(EVO, 'results/round2/learn', name)
    if os.path.exists(os.path.join(d, 'lessons.json')): sys.exit(f'{os.path.relpath(d, EVO)}/lessons.json exists: a lessons table is written once (choose another name)')
    dump(T, os.path.join(d, 'lessons.json')); dump(dict(rule=RULE, written=T['written'], table='lessons.json', table_sha256=sha_file(os.path.join(d, 'lessons.json')), test=T['test'], provisional=T['provisional'], lines=L), os.path.join(d, 'lines.json'))
    open(os.path.join(d, 'lessons.md'), 'w').write(page(T, L))
    print(f"lessons {name}: batches {', '.join(batches)}; scores {T['scores']}; tags tried {len(T['per_tag'])}, crowded {T['crowded_tags']}, never tried {len(T['untried_tags'])}; cards {len(T['cards'])}; "
          f"archive rules {len(T['archive_rules']['rules'])}; lesson lines {len(L)} ({dict(collections.Counter(x['type'] for x in L))}){'; TEST table' if T['test'] else ''}{'; PROVISIONAL' if T['provisional'] else ''}")
    return T, L


def take(batch, name):
    bd = bdir(batch); B = os.path.join(bd, 'B'); out = os.path.join(bd, 'learn', 'lessons_taken.json'); d = os.path.join(EVO, 'results/round2/learn', name)
    C = rd(os.path.join(bd, 'config.json'))
    if os.path.exists(out): sys.exit(f'{os.path.relpath(out, EVO)} exists: a batch takes a lessons table once')
    if glob.glob(os.path.join(B, 'ideas/I-*.meta.json')): sys.exit('refused: an ideator of this batch has already started; the lessons table is taken BEFORE the first ideator')
    if not os.path.exists(os.path.join(d, 'lines.json')): sys.exit(f'no lessons table {name}: run `python ops/r2_learn.py lessons {name} --batches ...` first')
    K = rd(os.path.join(d, 'lines.json')); T = rd(os.path.join(d, 'lessons.json'))
    if K['table_sha256'] != sha_file(os.path.join(d, 'lessons.json')): sys.exit('refused: lessons.json is not the file lines.json was made from')
    if K.get('test') and not C.get('test'): sys.exit('refused: a TEST lessons table (it holds a test batch) cannot be taken by a real batch')
    if batch in T['batches']: sys.exit('refused: a batch cannot take a table that was made from itself')
    if T.get('rule') != RULE: sys.exit(f"refused: the lessons table {name} was made under rule {T.get('rule')}; the rule in force is {RULE}. Make a new table under the rule in force (a table is written once and an old one is not taken; amendment 2026-12-28f)")
    order = line_order(K['lines'], C['arm_B']['seed'])
    rec = dict(rule=RULE, taken=now(), batch=batch, name=name, lessons=os.path.relpath(os.path.join(d, 'lessons.json'), EVO), lessons_sha256=K['table_sha256'], page=os.path.relpath(os.path.join(d, 'lessons.md'), EVO),
               page_sha256=sha_file(os.path.join(d, 'lessons.md')), lines_sha256=sha_file(os.path.join(d, 'lines.json')), provisional=bool(K.get('provisional')), test=bool(K.get('test')), order_seed=C['arm_B']['seed'], lines=order,
               who_sees='the mentor: the page; the ideator kind %s: one line per idea, in this order; nobody else' % INFORMED_KIND)
    dump(rec, out); print(f"batch {batch} took the lessons table {name} (sha256 {K['table_sha256'][:16]}; {len(order)} lines, first types: {[x['type'] for x in order[:5]]})"); return rec


# ---- after the score of a batch (runs without a session) -----------------------------------------------------------------------------------
def after_score(batch, tick=300):
    d = os.path.join(bdir(batch), 'learn'); os.makedirs(d, exist_ok=True); log = os.path.join(d, 'events.log')
    def ev(kind, text):
        line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {kind} {text}"; open(log, 'a').write(line + '\n'); print(line, flush=True)
    ev('INFO', f'waiting for the score markers of batch {batch} (tick {tick} s); no result of the batch is read before a marker exists')
    done = set(x for x in ('provisional', 'final') if os.path.exists(os.path.join(EVO, 'results/round2/learn', f'{batch}_{x}', 'lessons.json')))
    while True:
        if os.path.exists(os.path.join(d, 'STOP')): ev('STOP', 'STOP file found'); return 0
        label, _ = score_state(batch)
        if label and label not in done:
            try: T, L = lessons(f'{batch}_{label}', [batch]); done.add(label); ev('STAGE', f"LESSONS_{label.upper()} written: results/round2/learn/{batch}_{label}/ ({len(T['cards'])} cards, {len(L)} lesson lines)")
            except SystemExit as e: ev('ALERT', f'[lessons_{label}] the lessons step stopped: {e}'); return 3
            except Exception as e: ev('ALERT', f'[lessons_{label}] the lessons step failed: {type(e).__name__}: {str(e)[:300]}'); return 3
        fin = os.path.join(bdir(batch), 'finish/final.json')
        if 'final' in done: ev('DONE', 'lessons of the final score written; owed, with a session: the estimator gain in the mirror and the report'); return 0
        if os.path.exists(fin) and rd(fin).get('record') == 'provisional' and 'provisional' in done: ev('DONE', 'the tail program ended with a provisional score only; lessons carry the provisional mark'); return 0
        time.sleep(tick)


# ---- self-test on made-up batches ----------------------------------------------------------------------------------------------------------
def selftest():
    import tempfile, shutil, subprocess, r2_ideation as I
    global EVO, RULE
    keep = EVO; tmp = tempfile.mkdtemp(prefix='r2_learn_'); c = {}
    try:
        EVO = tmp
        def batch(name, tags, test=False, rnd=1, kinds=None, built=None, lot=None, spec=None, greq=()):
            B = os.path.join(bdir(name), 'B'); A = dict(n_naive=len(tags), per_tag_cap=2, seed=7)
            if kinds: A['ideator_kinds'] = [dict(name=k) for k in kinds]
            dump(dict(batch=name, round=rnd, test=test, arm_B=A), os.path.join(bdir(name), 'config.json'))
            for n, t in enumerate(tags):
                i = f'I-{n + 1:02d}'; dump(dict(idea_id=i, cue='a cue', ideator_kind=(kinds or ['lay_medium'])[n % len(kinds or [1])], idea_sha256='x'), os.path.join(B, f'ideas/{i}.meta.json'))
                dump(dict(mechanism_one_sentence=f'道理第{n + 1}號'), os.path.join(B, f'ideas/{i}.json'))      # the made-up sentence carries no id: the check below is on the templates
            ids = [f'I-{n + 1:02d}' for n in range(len(tags))]; kept, over, none = I.cap_rule(list(zip(ids, tags)), 2)
            dump(dict(kept=kept, over_cap=over, no_tag=none, dropped_not_isolated=[], tags=dict(zip(ids, tags))), os.path.join(B, 'cap.json'))
            dump(dict(built=[dict(idea_id=i) for i in (built or kept)], rejected=[dict(idea_id='I-09', rule='S4', evidence='void fraction 0.41')] if name == 'm1' else [], grammar_requests=list(greq)), os.path.join(B, 'mentor.json'))
            for i, t in (spec or {}).items(): dump(dict(tag=t, idea_id=i), os.path.join(B, f'tags_spec/{i}.json'))
            dump(dict(kept=[dict(design=f'B-{n + 1:02d}', idea_id=i, tag=dict(zip(ids, tags))[i], beyond_floor=True) for n, i in enumerate(lot or [])], not_candidates={}), os.path.join(B, 'lot.json'))
        W = 'wedge self-locking'
        batch('m1', [W, W, W, 'curvature interlock', W, 'suction or sealing'], lot=['I-01', 'I-02', 'I-04'], spec={'I-04': 'conforming seat'}, greq=['a ramp primitive'])
        batch('m2', [W, 'conforming seat', 'new: magnet pair'], test=True, rnd=2, greq=['A ramp  primitive (I-02 needs a finer angle)', 'a hinge: two parts'])
        mt = os.path.join(EVO, 'results/method/mu_req_field.csv'); os.makedirs(os.path.dirname(mt), exist_ok=True); exact = [(f'p90{k}', 0.1, 'False', 'True') for k in (1, 2, 3, 4)]
        wr = lambda rows: open(mt, 'w').write('design,mu_req_max,lower_bound,reached_flexion,reached_extension\n' + ''.join(f'{p},{v},{lb},{rf},True\n' for p, v, lb, rf in rows)); wr(exact)
        cs = dict(cards=[dict(design='B-01', idea_id='I-01', predicted_direction='lower', case='p901', twin_case='p902', mu_req=0.10, mu_req_twin=0.14, difference=-0.04, floor=0.006, outcome='confirmed'),
                         dict(design='B-02', idea_id='I-02', predicted_direction='lower', case='p903', twin_case='p904', mu_req=0.14, mu_req_twin=0.12, difference=0.02, floor=0.006, outcome='refuted'),
                         dict(design='B-03', idea_id='I-04', predicted_direction='lower', mu_req=None, mu_req_twin=0.2, difference=None, floor=0.006, outcome='inconclusive')], counts=dict(confirmed=1, refuted=1, inconclusive=1))
        dump(cs, os.path.join(bdir('m1'), 'cards_scored.json')); dump(dict(designs=[dict(design='B-01', arm='B', distance_to_archive=3.2, new=True)], novelty_floor=1.9), os.path.join(bdir('m1'), 'novelty.json'))
        T0 = table(['m1'])
        c['a_batch_without_a_score_marker_gives_no_result_fact_although_its_result_files_exist'] = T0['results']['m1']['score'] is None and T0['cards'] == [] and not any(x['type'] in ('confirmed', 'refuted') for x in lines(T0))
        c['process_facts_are_read_without_a_score'] = T0['crowded_tags'] == [W] and 'auxetic expansion' in T0['untried_tags'] and W not in T0['untried_tags'] and T0['tag_changed_by_the_rewrite'][0]['idea_id'] == 'I-04' and T0['grammar_requests'][0]['times'] == 1
        os.makedirs(os.path.join(bdir('m1'), 'finish'), exist_ok=True); os.makedirs(os.path.join(bdir('m1'), 'score_provisional'), exist_ok=True)
        open(os.path.join(bdir('m1'), 'finish/score_provisional.done'), 'w').write('t\n'); dump(dict(cards=cs['cards'][:1], counts={}), os.path.join(bdir('m1'), 'score_provisional/cards_scored.json'))
        T1 = table(['m1']); L1 = lines(T1)
        c['a_provisional_score_is_read_from_its_own_folder_and_marked_in_table_and_lines'] = T1['provisional'] and len(T1['cards']) == 1 and T1['cards'][0]['score'] == 'provisional' and all(x['provisional'] and '暫定' in x['text'] for x in L1 if x['type'] == 'confirmed')
        open(os.path.join(bdir('m1'), 'finish/score_final.done'), 'w').write('t\n'); T2 = table(['m1']); L2 = lines(T2); per = {t['tag']: t for t in T2['per_tag']}
        c['a_final_score_replaces_the_provisional_one'] = not T2['provisional'] and len(T2['cards']) == 3 and per[W]['cards'] == dict(confirmed=1, refuted=1, inconclusive=0) and per['curvature interlock']['cards']['inconclusive'] == 1
        c['refuted_and_confirmed_cards_both_become_lines_inconclusive_ones_do_not'] = collections.Counter(x['type'] for x in L2)['confirmed'] == 1 and collections.Counter(x['type'] for x in L2)['refuted'] == 1 and not any('I-04' in json.dumps(x['source']) and x['type'] in ('confirmed', 'refuted') for x in L2)
        c['a_tag_named_only_by_a_rewritten_specification_is_listed_beside_the_never_tried_tags'] = T2['untried_but_named_by_a_rewritten_specification'] == ['conforming seat'] and 'conforming seat' in T2['untried_tags']
        wr(exact[:2] + [('p903', 0.14, 'True', 'False'), ('p904', 0.12, 'False', 'True')]); Tq = table(['m1']); Lq = lines(Tq)      # the design needs MORE and its value is a lower bound: decided
        wr(exact[:2] + [('p903', 0.14, 'False', 'True'), ('p904', 0.12, 'True', 'False')])                                         # the twin's value is a lower bound: "more than the twin" is not decided
        dump(dict(designs=[dict(design='B-02', case_ids={'0.5': 'p903'}), dict(design='B-02t', case_ids={'0.5': 'p904'})]), os.path.join(bdir('m1'), 'designs.json'))
        dump(dict(date='2099-01-01', rows_with_genes=5, n_groups_all=4, rows_excluded_no_genes=dict(excluded=['p904', 'p999'])), os.path.join(EVO, 'results/surrogate/validation_2099-01-01.json'))
        Ts = table(['m1']); Ls = lines(Ts)
        c['a_card_that_rests_on_a_lower_bound_is_marked_and_gives_no_line'] = ([x['certain'] for x in Ts['cards']] == [True, False, None] and not any(x['type'] == 'refuted' for x in Ls) and any(x['type'] == 'confirmed' for x in Ls)
                                                                                 and 'NOT DECIDED' in page(Ts, Ls) and Ts['cards'][1]['windows_not_reached_twin'] == ['flexion'])
        open(mt, 'w').write('design,mu_req_max,lower_bound,reached_flexion,reached_extension,source\n' + ''.join(f'{p},0.1,False,True,True,{src}\n' for p, src in (('p901', 'set_a/p901_gpu3/w'), ('p902', 'set_a/p902_gpu3/w'), ('p903', 'set_b/p903_gpu3/w'), ('p904', 'set_c/p904_gpu4/w'))))
        Tp = table(['m1']); pp = page(Tp, lines(Tp)); wt = {t['tag']: t for t in Ts['per_tag']}
        c['the_screening_set_of_design_and_twin_is_listed_with_every_card'] = ([(x['screening_set'], x['screening_set_twin'], x['same_screening_set']) for x in Tp['cards'][:2]] == [('set_a', 'set_a', True), ('set_b', 'set_c', False)]
                                                                               and 'design set_b, twin set_c (NOT the same set' in pp and '設計 set_a，對照設計 set_a（同一批）' in pp and Ts['cards'][0]['same_screening_set'] is None)
        c['the_tag_table_counts_the_cards_again_with_lower_bounds_respected'] = sum(t['cards_with_lower_bounds']['not_decided'] for t in Ts['per_tag']) == 1 and sum(t['cards_with_lower_bounds']['confirmed'] for t in Ts['per_tag']) == 1 and sum(t['cards']['refuted'] for t in Ts['per_tag']) == 1 and 'not decided |' in page(Ts, Ls)
        none_yet = senior_mark('m1'); sl = os.path.join(bdir('m1'), 'sessions/senior.jsonl'); os.makedirs(os.path.dirname(sl), exist_ok=True)
        open(sl, 'w').write(json.dumps(dict(type='assistant', message=dict(content=[dict(type='tool_use', name='Read', input=dict(file_path='work/round2/m0/cards_scored.json'))]))) + '\n')
        dump(dict(role='senior', log='work/round2/m1/sessions/senior.jsonl'), os.path.join(bdir('m1'), 'B/senior.process.json')); Tm = table(['m1']); pm = page(Tm, lines(Tm))
        c['a_batch_whose_senior_was_shown_earlier_results_is_marked_on_the_page'] = none_yet is None and len(senior_mark('m1')) == 1 and 'its senior was shown results of earlier batches' in pm and '寫實驗卡的資深者在寫卡之前看到了先前批次的結果' in pm and 'its senior was shown' not in pp
        os.remove(os.path.join(bdir('m1'), 'B/senior.process.json'))
        c['a_lower_bound_on_the_side_that_only_strengthens_the_difference_keeps_the_line'] = [x['certain'] for x in Tq['cards']] == [True, True, None] and any(x['type'] == 'refuted' for x in Lq) and Tq['cards'][1]['lower_bound'] and not Tq['cards'][1]['lower_bound_twin']
        c['the_estimator_rows_of_a_batch_are_counted'] = Ts['estimator']['batches'] == dict(m1=dict(cases=2, left_out=1)) and 'batch m1: 1 of its 2 cases' in page(Ts, Ls)
        wr(exact[:2]); Tn = table(['m1']); c['a_card_without_a_lower_bound_mark_to_read_is_not_decided'] = [x['certain'] for x in Tn['cards']] == [True, False, None] and not Tn['cards'][1]['lower_bound_marks_found']
        wr(exact[:2] + [('p903', 0.14, '', 'True'), ('p904', 0.12, '', 'True')]); Tb = table(['m1'])
        c['an_empty_lower_bound_cell_is_no_mark_and_the_card_is_not_decided'] = Tb['cards'][1]['certain'] is False and not Tb['cards'][1]['lower_bound_marks_found'] and not any(x['type'] == 'refuted' for x in lines(Tb))
        import copy; Th = copy.deepcopy(T2); [x.update(predicted_direction='higher') for x in Th['cards']]
        c['a_card_that_predicted_another_direction_than_lower_gives_no_line'] = not any(x['type'] in ('confirmed', 'refuted') for x in lines(Th)) and any(x['type'] in ('confirmed', 'refuted') for x in lines(T2))
        wr(exact); os.remove(os.path.join(EVO, 'results/surrogate/validation_2099-01-01.json'))
        txt = ''.join(x['text'] for x in L2)
        c['no_line_gives_an_order'] = not any(w in txt + ''.join(x['text'] for x in lines(T0)) for w in ('請你提出', '請不要', '不要重複', '必須', '你一定要'))
        c['a_lesson_line_names_no_design_and_no_number_of_a_design'] = not any(s in txt for s in ('B-01', 'B-02', 'I-01', 'I-02', '0.10', '0.14', '0.12', '-0.04', '0.02'))
        T3 = table(['m1', 'm2']); g3 = T3['grammar_requests']
        c['grammar_requests_with_the_same_head_phrase_are_one_row_across_batches'] = [(g['request'], g['times'], g['batches']) for g in g3] == [('a ramp primitive', 2, ['m1', 'm2']), ('a hinge', 1, ['m2'])] and len(g3[0]['texts']) == 2
        c['a_test_batch_marks_the_table_and_does_not_count_for_crowded'] = T3['test'] and T3['tagged_ideas_in_real_batches'] == 6 and 'conforming seat' not in T3['untried_tags'] and any(t['tag'] == 'new: magnet pair' and not t['in_taxonomy'] for t in T3['per_tag'])
        o1, o2 = line_order(L2, 7), line_order(L2, 7); o3 = line_order(L2, 8)
        c['line_order_is_fixed_by_the_seed_and_the_types_take_turns'] = [x['id'] for x in o1] == [x['id'] for x in o2] and [x['type'] for x in o1[:3]] == ['confirmed', 'refuted', 'untried'] and sorted(x['id'] for x in o3) == sorted(x['id'] for x in o1)
        lessons('real_m1', ['m1']); lessons('with_test', ['m1', 'm2'])
        batch('n1', [], rnd=2); batch('n2', [], rnd=2, test=True)
        def refused(f, *a):
            try: f(*a); return False
            except SystemExit: return True
        c['a_real_batch_cannot_take_a_test_table'] = refused(take, 'n1', 'with_test') and not os.path.exists(os.path.join(bdir('n1'), 'learn/lessons_taken.json'))
        r = take('n1', 'real_m1'); c['take_records_the_hashes_and_the_line_order'] = r['lessons_sha256'] == sha_file(os.path.join(EVO, 'results/round2/learn/real_m1/lessons.json')) and len(r['lines']) == len(L2) and r['page_sha256'] == sha_file(os.path.join(EVO, r['page']))
        c['a_batch_takes_a_table_once'] = refused(take, 'n1', 'real_m1')
        dump(dict(idea_id='I-01'), os.path.join(bdir('n2'), 'B/ideas/I-01.meta.json')); c['no_take_after_the_first_ideator_started'] = refused(take, 'n2', 'with_test')
        c['a_batch_cannot_take_a_table_made_from_itself'] = refused(take, 'm2', 'with_test')
        c['a_lessons_table_is_written_once'] = refused(lessons, 'real_m1', ['m1'])
        batch('n3', [], rnd=2); keep_rule = RULE
        try: RULE = 'a-later-rule'; c['a_table_made_under_another_rule_is_not_taken'] = refused(take, 'n3', 'real_m1') and not os.path.exists(os.path.join(bdir('n3'), 'learn/lessons_taken.json'))
        finally: RULE = keep_rule
        pg = open(os.path.join(EVO, 'results/round2/learn/real_m1/lessons.md')).read(); c['the_page_has_both_languages_and_both_card_outcomes'] = '# Lessons table' in pg and '# 課本表' in pg and '**refuted**' in pg and '**被推翻**' in pg and 'a ramp primitive' in pg
        c['the_tag_list_is_the_taxonomy_of_the_ideation_program'] = TAGS == I.TAGS and set(TAG_ZH) == set(TAGS)
        K = dict(name=INFORMED_KIND); c['the_informed_kind_is_a_kind_of_the_ideation_program'] = any(k['name'] == INFORMED_KIND and k.get('lesson') for k in I.IDEATOR_KINDS) and sum(1 for k in I.IDEATOR_KINDS if not k.get('lesson')) == 3
        # after-score: nothing before a marker, a table at each marker
        batch('w1', [W, W, W, 'conforming seat'], lot=['I-01']); dump(cs, os.path.join(bdir('w1'), 'cards_scored.json'))
        os.makedirs(os.path.join(bdir('w1'), 'learn'), exist_ok=True); p = subprocess.Popen([sys.executable, os.path.abspath(__file__), 'after-score', 'w1', '--tick', '1'], env=dict(os.environ, R2_LEARN_ROOT=tmp), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        time.sleep(3); before = os.path.exists(os.path.join(EVO, 'results/round2/learn/w1_final/lessons.json')) or os.path.exists(os.path.join(EVO, 'results/round2/learn/w1_provisional/lessons.json'))
        os.makedirs(os.path.join(bdir('w1'), 'markers'), exist_ok=True); open(os.path.join(bdir('w1'), 'markers/score.done'), 'w').write('t\n'); rc = p.wait(timeout=30)
        c['after_score_writes_nothing_before_a_marker_and_the_final_table_after_it'] = (not before) and rc == 0 and len(rd(os.path.join(EVO, 'results/round2/learn/w1_final/lessons.json'))['cards']) == 3 and 'DONE' in open(os.path.join(bdir('w1'), 'learn/events.log')).read()
    finally:
        EVO = keep; shutil.rmtree(tmp, ignore_errors=True)
    res = dict(time=now(), rule=RULE, checks=c, passed=all(c.values())); dump(res, os.path.join(EVO, 'results/round2/learn_selftest.json')); return res


if __name__ == '__main__':
    if 'r2_learn_' in os.path.basename(os.environ.get('R2_LEARN_ROOT', '')): EVO = os.environ['R2_LEARN_ROOT']      # only the self-test: it runs after-score as a separate process in its throw-away tree
    a = sys.argv[1:]; step = a[0] if a else ''
    if step == 'selftest': r = selftest(); print(json.dumps(r, indent=1)); sys.exit(0 if r['passed'] else 1)
    if step == 'lessons' and len(a) >= 4 and a[2] == '--batches': lessons(a[1], a[3:])
    elif step == 'take' and len(a) == 3: take(a[1], a[2])
    elif step == 'yield' and len(a) == 2: chain_yield(a[1])
    elif step == 'after-score' and len(a) >= 2: sys.exit(after_score(a[1], int(a[a.index('--tick') + 1]) if '--tick' in a else 300))
    else: print(__doc__); sys.exit(2)
