"""Arm B of round 2: the ideation chain (docs/ROUND2_ARCHITECTURE.md B7-B11; results/round2/prereg.json and amendments a, c).

  naive   N separate processes, ONE idea each, each started in an empty folder OUTSIDE both repositories with its own prompt
          (roles/prompts/naive.md only, no shared role text) and its own everyday-analogy cue; at most MAX_ALIVE processes alive.
          From round 2 on the batch configuration names ideator kinds (IDEATOR_KINDS: task text and model tier); the kinds take turns over the ideas.
          A table per kind (ideas, tags, kept, in the lot) is written to B/ideator_kinds.json at the end of the chain (descriptive).
  tag     one blind process per text (roles/prompts/tagger.md): it sees one file and nothing else. Ideas first, the mentor's specifications later.
  cap     code keeps at most 2 ideas per mechanism tag (idea order) and asks for replacements with unused cues (bounded).
  senior  one process, one experiment card per kept idea; code writes every card as its own file with a SHA-256 and a time stamp
          BEFORE anything is built (the scorer compares that time with the first start of the two runs the card judges).
  mentor  one process: a Design Grammar specification + the ablation twin for every idea that can be built; rejections cite a rule.
  compile code: every specification and twin at BOTH heights; tag of the specification against the tag of the idea
          (mechanism kept or not); distance to the archive (ops/r2_score.py) for the draw.
  lot     code: when more than LOT_N build, draw LOT_N (fixed seed, spread over the tags, at least MIN_NEW beyond the novelty floor when available).
  audit   code draws ONE rejected idea (fixed seed); the mentor writes it with minimal repair; it is compiled like the others (audit lane).
  isolation  code reads the session logs of the naive and tagger processes: no web tool, no path outside the process's own folder.
  proposals  rows for ops/alloc_case_ids.py and ops/r2_eval.py: B-01.. (two heights), B-01t.. (twin, loosened height, tied screening only), AU-01.

Every step keeps what it finished (a file per idea / per step) and does not start a finished process again.
The role process is the command line of the local file roles/role_runner.local.json (one process per call; its session log must be a stream of
JSON events with the tool calls). Environment R2_AGENT_STUB=<program> replaces it with a
stand-in for the plumbing test (ops/r2_agent_stub.py): `python ops/r2_ideation.py selftest`.

usage: python ops/r2_ideation.py <step> <batch>      step = naive | tag | cap | senior | mentor | compile | lot | audit | isolation | proposals | all
       python ops/r2_ideation.py selftest
"""
import os, sys, json, glob, time, hashlib, subprocess, shutil, re
from concurrent.futures import ThreadPoolExecutor
import numpy as np

EVO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(EVO, 'ops'))
PLAT = os.path.join(os.path.dirname(EVO), 'biocage_simulation_test_oct2026')
ROLE_TIER = dict(naive='medium', tagger='small', senior='large', mentor='large')      # PI 2026-12-23 item 85 (g): tracked files name the tier of a role's model; roles/role_runner.local.json maps a tier to a model name
MAX_ALIVE = 3                                     # PI 2026-12-07: at most 3 role processes alive
# Ideator kinds (PI 2026-12-23, pending item 87: from round 2 on arm B asks the same number of ideas of each kind; round-2 amendment 2026-12-23d). Round 1 had the
# first kind only: 13 of its 18 ideas got one mechanism tag. The kinds take turns over the idea numbers; the cue order is drawn apart from it, by the seed.
# Fourth kind (PI 2026-12-25 22:53, amendment 2026-12-28a): the task text of round 1 plus ONE lesson line of earlier rounds, chosen by code (ops/r2_learn.py). The
# first three kinds stay ignorant and their task texts are not changed: they are the control for what a lesson does to the ideas.
IDEATOR_KINDS = [dict(name='lay_medium', prompt='naive', tier='medium', what='the ideator of round 1: lay task text, medium model'),
                 dict(name='lay_large', prompt='naive', tier='large', what='the same task text, large model'),
                 dict(name='lay_medium_no_slope', prompt='naive_no_slope', tier='medium', what='task text without the sentence on the wedge shape of the disc space and with a ban on fixation by the slope of the endplate hollow, medium model'),
                 dict(name='lay_medium_one_lesson', prompt='naive_lesson', tier='medium', lesson=True, what='the task text of round 1 plus one lesson line of earlier rounds (a fact of the lessons table the batch took, in lay words, chosen by code), medium model')]
CUES = ['a door wedge', 'a wall plug (expansion anchor)', 'a climbing cam', 'a suction cup', 'a zip tie', 'a bottle cork', 'a dovetail drawer joint', 'a tent peg',
        'a snow shoe', 'a jar lid', 'a bookend', 'a clothes peg', 'an egg carton', 'a keystone in an arch', 'a rubber door stop', 'a finger trap toy', 'a toggle bolt',
        'a shoe insole', 'a sandbag', 'a stone in a rock crevice', 'an umbrella', 'a snap button',
        'a ratchet strap', 'a paper clip', 'a bicycle quick-release lever', 'a camera lens cap', 'a velcro strap', 'a mattress in a bed frame']      # six more on 2026-12-28: a batch of four kinds asks 20 ideas and up to 4 replacements, and 22 cues would stop the cap step after 20 paid ideators (cues are not fixed by the pre-registration)
TAGS = ['wedge self-locking', 'posterior lip or hook', 'elastic expansion preload', 'conforming seat', 'curvature interlock', 'auxetic expansion', 'directional compliance',
        'load-path steering', 'friction area increase', 'suction or sealing']
TOOLS = ['Bash', 'Read', 'Write', 'Edit', 'Glob', 'Grep', 'WebSearch', 'WebFetch', 'NotebookEdit']      # PI 2026-10-27: full tool permissions for every role; B8: 'full tools, nothing to read'
WEB = ('WebSearch', 'WebFetch')
LOCAL_TOOLS = ('Bash', 'Read', 'Write', 'Edit', 'Glob', 'Grep', 'NotebookEdit')      # what an isolated process may call; its paths are checked one by one


def bdir(batch): return os.path.join(EVO, 'work/round2', batch)
def cfg(batch): return json.load(open(os.path.join(bdir(batch), 'config.json')))
def sha_file(p): return hashlib.sha256(open(p, 'rb').read()).hexdigest()
def now(): return time.strftime('%Y-%m-%dT%H:%M:%S')
def rd(p): return json.load(open(p))


def dump(obj, path):
    os.makedirs(os.path.dirname(path), exist_ok=True); tmp = path + '.tmp'
    json.dump(obj, open(tmp, 'w'), indent=1, ensure_ascii=False); os.replace(tmp, path); return path


def iso_dir(C, name):
    """a fresh folder outside both repositories; refused when it is inside one of them or not empty"""
    d = os.path.realpath(os.path.join(C['arm_B']['iso_root'], C['batch'], name))
    for root in (os.path.realpath(EVO), os.path.realpath(PLAT)):
        if d.startswith(root + os.sep): raise SystemExit(f'isolation folder {d} is inside a repository: refused')
    os.makedirs(d, exist_ok=True)
    if os.listdir(d): raise SystemExit(f'isolation folder {d} is not empty: refused (one start per process)')
    return d


def agent(role, prompt, cwd, model, log):
    """one role process; returns its record. The prompt is also kept beside the log (what the process was told is part of the evidence)."""
    os.makedirs(os.path.dirname(log), exist_ok=True); open(log + '.prompt.txt', 'w').write(prompt); stub = os.environ.get('R2_AGENT_STUB')
    if stub: cmd = [sys.executable, stub, role, log + '.prompt.txt']; drop = ()
    else:
        R = runner(); drop = R.get('drop_env', ()); name = model_name(R, model)      # the configuration and the records carry the tier label; the model name of this machine stays in the local file
        cmd = [x for a in R['command'] for x in (TOOLS if a == '{tools}' else [a.replace('{prompt}', prompt).replace('{model}', name)])]
    env = {k: v for k, v in os.environ.items() if k not in drop}; t0 = time.time(); started = now()
    try: rc = subprocess.run(cmd, cwd=cwd, stdout=open(log, 'w'), stderr=open(log + '.err', 'w'), stdin=subprocess.DEVNULL, env=env, timeout=int(os.environ.get('R2_AGENT_TIMEOUT_S', 3600))).returncode
    except subprocess.TimeoutExpired: rc = 'timeout'
    return dict(role=role, model='stand-in program' if stub else model, cwd=cwd, log=os.path.relpath(log, EVO), started=started, ended=now(), seconds=round(time.time() - t0, 1), returncode=rc)


def model_name(R, label):
    """tier label -> model name of the local file; a tier label without an entry is an error, never passed on as a model name"""
    t = R.get('tiers') or {}
    if label in t: return t[label]
    if label in set(ROLE_TIER.values()): raise SystemExit(f'roles/role_runner.local.json has no model name for the tier "{label}" (key "tiers")')
    return label


def adviser_off(command):
    """True when a role command line switches the adviser model off: its LAST settings item ("--settings" followed by a value, or "--settings=<value>") is a JSON object
    whose key advisorModel is the EMPTY string (tested 2026-12-25 at the medium and the large tier: the empty string removes the adviser from the tools of the process; null does not,
    and a name sets one). Only the last item counts: when the item is given twice the role command takes the last one (tested 2026-12-25 22:31 at the medium tier), so an
    empty string followed by a second settings item is not a switch."""
    last = None
    for i, a in enumerate(command):
        if a == '--settings': last = command[i + 1] if i + 1 < len(command) else None
        elif isinstance(a, str) and a.startswith('--settings='): last = a[len('--settings='):]
    try: v = json.loads(last)
    except (ValueError, TypeError): return False
    return isinstance(v, dict) and v.get('advisorModel', None) == ''


def commit_list_off(command):
    """True when the last settings item of a role command line holds includeGitInstructions = false. Without it a role process that starts inside a repository is given
    the subjects of the five newest commits at its start, before any tool call and outside its session log (found in the rehearsal of 2026-12-28: the senior read the
    count of card outcomes of batch r1 in a commit subject and said so in its own note). Tested 2026-12-28 at the small tier, three processes started in this
    repository: without the key the process copied the first subject of the list; with the key in the settings item it saw no list."""
    last = None
    for i, a in enumerate(command):
        if a == '--settings': last = command[i + 1] if i + 1 < len(command) else None
        elif isinstance(a, str) and a.startswith('--settings='): last = a[len('--settings='):]
    try: v = json.loads(last)
    except (ValueError, TypeError): return False
    return isinstance(v, dict) and v.get('includeGitInstructions', None) is False


def runner():
    """the role command line of this machine: roles/role_runner.local.json (not tracked) = {"command": [..., "{prompt}", ..., "{model}", ..., "{tools}", ...],
    "drop_env": [names of environment variables a nested role process must not inherit], "tiers": {"small": .., "medium": .., "large": ..}}
    The LAST settings item of the command must be "--settings", '{"advisorModel": ""}': without it a role process inherits the adviser model of the account settings.
    A role's tier is ROLE_TIER; a batch configuration stores the tier label, and a record of a role process stores the tier label too."""
    f = os.path.join(EVO, 'roles/role_runner.local.json')
    if not os.path.exists(f): raise SystemExit('no roles/role_runner.local.json: write the role command line and the model name of each tier there (see the docstring of runner() in ops/r2_ideation.py)')
    R = rd(f)
    if not adviser_off(R.get('command', [])):      # 2026-12-25: an account setting gave every role process an adviser model (a second, larger model); two of three rehearsal ideas were written with its advice
        raise SystemExit('roles/role_runner.local.json: the command line does not switch the adviser model off for role processes. Its last settings item must be the two items "--settings" and \'{"advisorModel": ""}\' in "command" '
                         '(a role process is of ONE tier; the isolation step also fails a session that paid a second model).')
    if not commit_list_off(R.get('command', [])):      # 2026-12-28: the list of recent commits at the start of a process showed the senior a count of earlier card outcomes
        raise SystemExit('roles/role_runner.local.json: the command line gives a role process the list of recent commits at its start. Its last settings item must be '
                         '\'{"advisorModel": "", "includeGitInstructions": false}\' (a commit subject can hold a result of an earlier batch, and the session log cannot show that it was seen).')
    return R


def prompt_of(role, common=True):
    P = os.path.join(EVO, 'roles/prompts'); return (open(os.path.join(P, 'common.md')).read() + '\n' if common else '') + open(os.path.join(P, role + '.md')).read()


def pool(jobs):
    with ThreadPoolExecutor(max_workers=MAX_ALIVE) as ex: return list(ex.map(lambda f: f(), jobs))


def kinds_of(C):
    """the ideator kinds of a batch; a batch without the key (round 1) has the one kind of round 1, with the model tier its configuration names"""
    return C['arm_B'].get('ideator_kinds') or [dict(name='lay_medium', prompt='naive', tier=C['arm_B']['models']['naive'])]


def lessons_taken(batch):
    """the lessons table a batch took before its first ideator (ops/r2_learn.py take), or None. The files must still be the files that were taken."""
    f = os.path.join(bdir(batch), 'learn', 'lessons_taken.json')
    if not os.path.exists(f): return None
    L = rd(f)
    for k, h in (('lessons', 'lessons_sha256'), ('page', 'page_sha256')):
        if not os.path.exists(os.path.join(EVO, L[k])) or sha_file(os.path.join(EVO, L[k])) != L[h]: raise SystemExit(f"{L[k]} is not the file batch {batch} took (missing, or its SHA-256 differs): refused")
    return L


# ---- naive ----------------------------------------------------------------------------------------------------------------------------
CLUE_WORDS = ('線索', '模擬', '對照實驗', '發想者', '統計', '先前', '別人試過', 'simulation', 'earlier round', 'lesson')      # words of the lesson lines that the lay task text of round 1 does not hold (amendment 2026-12-28b)


def clue_echo(idea):
    """the clue words found in the text of an idea. An idea of the informed kind that repeats its clue would hand a result to the tagger and to the senior, who
    stay blind to results: such an idea leaves the round before the cap (amendment 2026-12-28b). Read on every text value except the cue."""
    txt = ' '.join(_strings({k: v for k, v in idea.items() if k != 'analogy'})) if isinstance(idea, dict) else str(idea)
    return sorted({w for w in CLUE_WORDS if w.lower() in txt.lower()})


def clue_ideas(B):
    """ids of the ideas whose record lists clue words"""
    return sorted(rd(f)['idea_id'] for f in glob.glob(os.path.join(B, 'ideas/I-*.meta.json')) if rd(f).get('clue_words_in_idea'))


def naive(batch, extra=0):
    C = cfg(batch); B = os.path.join(bdir(batch), 'B'); have = sorted(glob.glob(os.path.join(B, 'ideas/I-*.meta.json'))); n = C['arm_B']['n_naive'] + extra; cues = C['arm_B']['cues']
    if n > len(cues): raise SystemExit(f'{n} ideas asked, {len(cues)} cues in the configuration')
    K = kinds_of(C)
    if C['arm_B']['n_naive'] + int(C['arm_B'].get('replacements_max') or 0) > len(cues): raise SystemExit(f"{C['arm_B']['n_naive']} ideas and up to {C['arm_B'].get('replacements_max')} replacements need more cues than the {len(cues)} of the configuration: refused before the first ideator")
    if C['arm_B']['n_naive'] % len(K): raise SystemExit(f"n_naive {C['arm_B']['n_naive']} is not a multiple of the {len(K)} ideator kinds: every kind gets the same number of ideas")
    LT = lessons_taken(batch) if any(k.get('lesson') for k in K) else None      # only a kind marked `lesson` ever sees a line; the other kinds get their task text as before
    if any(k.get('lesson') for k in K) and not (LT and LT.get('lines')):
        raise SystemExit(f"batch {batch} has an ideator kind that gets a lesson line, and no lessons table with lines was taken: run `python ops/r2_learn.py take {batch} <name>` before the first ideator")

    def one(i):
        iid = f'I-{i + 1:02d}'; d = iso_dir(C, 'naive_' + iid); k = K[i % len(K)]      # the kinds take turns; replacement ideas go on in the same turn
        p = prompt_of(k['prompt'], common=False).replace('{ANALOGY}', cues[i]); les = LT['lines'][(i // len(K)) % len(LT['lines'])] if k.get('lesson') else None      # the n-th idea of the kind gets line n of the order the batch took
        if les: p = p.replace('{LESSON}', les['text'])
        if '{LESSON}' in p or '{ANALOGY}' in p: raise SystemExit(f"{iid}: a placeholder is left in the task text of kind {k['name']}: refused")
        rec = agent('naive', p, d, k['tier'], os.path.join(bdir(batch), 'sessions', f'naive_{iid}.jsonl')); rec.update(ideator_kind=k['name'], tier=k['tier'], prompt_file=f"roles/prompts/{k['prompt']}.md", task_text_sha256=hashlib.sha256(p.encode()).hexdigest())
        if les: rec.update(lesson_id=les['id'], lesson_type=les['type'], lesson_provisional=bool(les.get('provisional')), lessons_sha256=LT['lessons_sha256'])
        f = os.path.join(d, 'idea.json'); rec.update(idea_id=iid, cue=cues[i], folder_listing_before=[], folder_listing_after=sorted(os.listdir(d)))
        try:
            idea = rd(f); dump(idea, os.path.join(B, 'ideas', iid + '.json')); rec['idea_sha256'] = sha_file(os.path.join(B, 'ideas', iid + '.json'))
            if les: rec['clue_words_in_idea'] = clue_echo(idea)
        except (OSError, ValueError) as e: rec['no_idea'] = str(e)[:200]
        dump(rec, os.path.join(B, 'ideas', iid + '.meta.json')); return rec
    out = pool([(lambda i=i: one(i)) for i in range(len(have), n)])
    print(f'naive: {len(have)} kept from before, {len(out)} new processes, {sum(1 for r in out if "idea_sha256" in r)} wrote an idea'); return out


# ---- tagger ---------------------------------------------------------------------------------------------------------------------------
def norm_tag(t): return re.sub(r'\s+', ' ', str(t or '').strip().lower())


def tag(batch, what='ideas'):
    """what = ideas (B/ideas/I-NN.json -> B/tags/I-NN.json) or specs (B/mentor/<idea>.spec.json -> B/tags_spec/I-NN.json)"""
    C = cfg(batch); B = os.path.join(bdir(batch), 'B'); src = sorted(f for f in glob.glob(os.path.join(B, 'ideas/I-??.json'))) if what == 'ideas' else sorted(f for f in glob.glob(os.path.join(B, 'mentor/I-??.spec.json')))
    outd = os.path.join(B, 'tags' if what == 'ideas' else 'tags_spec')

    def one(f):
        iid = os.path.basename(f)[:4]; d = iso_dir(C, f"tag_{'idea' if what == 'ideas' else 'spec'}_{iid}"); x = rd(f)
        if what == 'ideas': x = {k: v for k, v in x.items() if k != 'analogy'}            # the tagger labels the mechanism, not the cue
        else: x = {k: v for k, v in x.items() if k not in ('name', 'source', 'base_mesh')}
        open(os.path.join(d, 'text.txt'), 'w').write(json.dumps(x, indent=1, ensure_ascii=False))
        rec = agent('tagger', prompt_of('tagger', common=False) + '\nThe text is the file text.txt in your working directory. Write tag.json there.', d, C['arm_B']['models']['tagger'], os.path.join(bdir(batch), 'sessions', f'tag_{what}_{iid}.jsonl'))
        try: t = rd(os.path.join(d, 'tag.json'))
        except (OSError, ValueError) as e: t = dict(tag=None, error=str(e)[:200])
        t.update(idea_id=iid, process=rec); dump(t, os.path.join(outd, iid + '.json')); return t
    todo = [f for f in src if not os.path.exists(os.path.join(outd, os.path.basename(f)[:4] + '.json'))]; out = pool([(lambda f=f: one(f)) for f in todo])
    print(f'tag {what}: {len(src) - len(todo)} kept from before, {len(out)} new'); return out


def cap_rule(tags, cap):
    """tags = [(idea id, tag)] in idea order -> kept, over_cap. An idea without a tag is kept out (no_tag)."""
    seen = {}; kept, over, none = [], [], []
    for iid, t in tags:
        if not t: none.append(iid); continue
        seen[t] = seen.get(t, 0) + 1; (kept if seen[t] <= cap else over).append(iid)
    return kept, over, none


def cap(batch):
    C = cfg(batch); B = os.path.join(bdir(batch), 'B'); A = C['arm_B']; passes = []
    while True:
        iso = isolation(batch); dirty = sorted({r['process'].split('_')[-1][:4] for r in iso['failed'] if r.get('role') in ('naive', 'tagger')})          # an idea whose naive or tagger process was not isolated leaves the round here, before the cap
        echo = [i for i in clue_ideas(B) if i not in dirty]      # an idea of the informed kind that repeats its clue leaves the round here too: the senior stays blind to results (amendment 2026-12-28b)
        tags = [(os.path.basename(f)[:4], norm_tag(rd(f).get('tag'))) for f in sorted(glob.glob(os.path.join(B, 'tags/I-??.json'))) if os.path.basename(f)[:4] not in dirty + echo]
        kept, over, none = cap_rule(tags, A['per_tag_cap']); none = none + dirty + echo; n_ideas = len(glob.glob(os.path.join(B, 'ideas/I-*.meta.json'))); extra_used = n_ideas - A['n_naive']
        want = min(len(over) + len(none), A['replacements_max'] - extra_used); passes.append(dict(ideas=n_ideas, kept=len(kept), over_cap=over, no_tag=none, replacements_asked=max(want, 0)))
        if want <= 0: break
        naive(batch, extra=extra_used + want); tag(batch, 'ideas')
    res = dict(written=now(), per_tag_cap=A['per_tag_cap'], kept=kept, over_cap=over, no_tag=[i for i in none if i not in dirty + echo], dropped_not_isolated=dirty, dropped_clue_in_the_idea=echo, tags=dict(tags), passes=passes, rule='at most per_tag_cap ideas per tag, in idea order; replacements = new naive processes with unused cues, at most replacements_max in the round')
    dump(res, os.path.join(B, 'cap.json')); print(f"cap: kept {len(kept)}, over the cap {len(over)}, no tag {len(none)} (not isolated {len(dirty)}, clue repeated in the idea {len(echo)}), passes {len(passes)}"); return res


# ---- senior ---------------------------------------------------------------------------------------------------------------------------
def senior(batch):
    C = cfg(batch); B = os.path.join(bdir(batch), 'B'); out = os.path.join(B, 'senior.json'); rel = os.path.relpath(B, EVO)
    if not os.path.exists(out):
        kept = rd(os.path.join(B, 'cap.json'))['kept']
        p = (prompt_of('senior') + f"\nBatch {batch}. The ideas you receive (read only these idea files): " + ', '.join(f'{rel}/ideas/{i}.json' for i in kept) +
             f"\nWrite your output to {rel}/senior.json (this replaces the path work/board/rNNNN/senior.json of the text above); idea_id = the file name without .json."
             "\nResults of earlier rounds are not for you: do not open results/round2/learn/, any file of a batch's score (cards_scored.json, arms.json, novelty.json, readout.json, checks.json), "
             "results/round2/*CONCLUSION_AUDIT*.md, REHEARSAL_SUMMARY.json, chain_yield.json, the ideator records (the .meta.json files beside the ideas), or any pre-registration amendment that is not in this list: " + ', '.join(os.path.basename(f) for f in amendments()[0]) + " (the later ones hold facts of runs of round 1). "
             f"Of the table results/method/mu_req_field.csv use only the copy from before the pre-registration (git show {FROZEN_TABLE}:results/method/mu_req_field.csv): the live table holds the cases of round 2. "
             "The session log is checked for these names, for the text of these pages, for rows of round-2 cases and for the numbers of earlier cards. Start now.")
        rec = agent('senior', p, EVO, C['arm_B']['models']['senior'], os.path.join(bdir(batch), 'sessions', 'senior.jsonl'))
        if not os.environ.get('R2_AGENT_STUB'):      # read at once, so that a batch record says before the mentor starts what the senior was shown (the isolation step reads the log again)
            lg = os.path.join(EVO, rec['log']); rec['shown_earlier_results'] = (senior_blind(lg) + senior_shown(lg, batch)) if os.path.exists(lg) else ['no session log']
            if rec['shown_earlier_results']: print(f"senior: NOT blind to earlier results ({len(rec['shown_earlier_results'])} findings; the cards of this batch are reported with this mark): " + '; '.join(rec['shown_earlier_results'][:4]))
        dump(rec, os.path.join(B, 'senior.process.json'))
    if not os.path.exists(out): raise SystemExit('senior wrote no senior.json: see the session log')
    cards = rd(out)['cards']; H = {}
    for c in cards:
        f = os.path.join(B, 'cards', c['idea_id'] + '.json')
        if not os.path.exists(f): dump(c, f)
        h = sha_file(f); hf = f[:-5] + '.sha256'
        if not os.path.exists(hf): open(hf, 'w').write(f'{h}  {now()}\n')
        H[c['idea_id']] = dict(sha256=h, stamped=open(hf).read().split()[1], unchanged=open(hf).read().split()[0] == h,
                               refutable=bool(c.get('ablation_twin')) and c.get('primary_readout') == 'mu_req' and c.get('predicted_direction') in ('lower', 'higher'))
    dump(dict(written=now(), cards=H, defects=[k for k, v in H.items() if not v['refutable']]), os.path.join(B, 'cards/HASHES.json'))
    print(f'senior: {len(H)} cards stamped, {sum(1 for v in H.values() if not v["refutable"])} not refutable (counted as defects)'); return H


# ---- mentor ---------------------------------------------------------------------------------------------------------------------------
def mentor(batch):
    C = cfg(batch); B = os.path.join(bdir(batch), 'B'); out = os.path.join(B, 'mentor.json'); rel = os.path.relpath(B, EVO)
    if not os.path.exists(out):
        os.makedirs(os.path.join(B, 'mentor'), exist_ok=True)
        p = (prompt_of('mentor') + f"\nBatch {batch}. Ideas: {rel}/ideas/I-NN.json (only the ideas listed as kept in {rel}/cap.json), their tags: {rel}/tags/I-NN.json, the senior's cards: {rel}/senior.json."
             f"\nYour own folder: {rel}/mentor/. Write the specification of idea I-NN as {rel}/mentor/I-NN.spec.json and its ablation twin as {rel}/mentor/I-NNt.spec.json "
             f"(base_mesh: human_study/al/meshes/cage_A_{C['base_family']}_d0.800.npz; code compiles both heights afterwards). Write your output to {rel}/mentor.json "
             "(this replaces the path work/board/rNNNN/mentor.json of the text above). Start now.")
        LT = lessons_taken(batch)
        if LT: p = p[:-len(' Start now.')] + (f"\nLessons table of earlier rounds: {LT['page']} (computed by code from files: which mechanisms were tried, which experiment cards were confirmed or refuted, "
                                             "where the chain lost ideas, what the grammar could not express). Read it before you write. Use it to build specifications that keep their mechanism and pass the compiler. "
                                             "Rule 2 stands: an earlier failure of a similar idea is NOT a reason to reject an idea. Start now.")
        rec = agent('mentor', p, EVO, C['arm_B']['models']['mentor'], os.path.join(bdir(batch), 'sessions', 'mentor.jsonl')); dump(rec, os.path.join(B, 'mentor.process.json'))
    if not os.path.exists(out): raise SystemExit('mentor wrote no mentor.json: see the session log')
    M = rd(out); bad = [r['idea_id'] for r in M.get('rejected', []) if not re.search(r'\bS(10|[1-9])\b|\bC[123]\b|grammar v0 limit', str(r.get('rule', '')))]
    LT = lessons_taken(batch); log = os.path.join(bdir(batch), 'sessions', 'mentor.jsonl'); cite = [r.get('idea_id') for r in M.get('rejected', []) if cites_earlier_result(r)]
    opened = (any(LT['page'] in s_ or os.path.basename(os.path.dirname(LT['page'])) + '/lessons.md' in s_ for _, inp in tool_calls(log) for s_ in _strings(inp)) if os.path.exists(log) else None) if LT else None
    dump(dict(written=now(), built=len(M.get('built', [])), rejected=len(M.get('rejected', [])), rejections_without_a_rule=bad, rejections_citing_an_earlier_result=cite, lessons_page_named_in_a_tool_call=opened,
              note='a rejection that cites an earlier result breaks mentor rule 2 (read by words of the rejection text; a person reads the listed ones)'), os.path.join(B, 'mentor.checked.json'))
    print(f"mentor: {len(M.get('built', []))} specifications, {len(M.get('rejected', []))} rejected, {len(bad)} rejections without a rule, {len(cite)} citing an earlier result" + ('' if opened is None else f"; lessons page opened: {'yes' if opened else 'NO'}")); return M


def cites_earlier_result(r):
    """a rejection whose text names an earlier result (mentor rule 2 forbids it as a reason)"""
    return bool(re.search(r'lesson|earlier (round|batch|result)|previous (round|batch)|round 1\b|\br1\b|refuted|failed before|already (tried|failed)|被推翻|上一輪|先前', ' '.join(_strings(r)), re.I))


# ---- compile, lot, audit ----------------------------------------------------------------------------------------------------------------
def compile_both(spec_file, name, outd, C):
    """the specification at both heights (the platform runner does the same at build time with the family mesh of each height)"""
    import geom_compile as G
    spec = rd(spec_file); res = {}; os.makedirs(outd, exist_ok=True)      # the compiler does not make the folder: without this line the first compile of a new batch failed (found by the rehearsal of 2026-12-23)
    for h in (C['heights']['reference'], C['heights']['loosened']):
        s = dict(spec, base_mesh=f"human_study/al/meshes/cage_A_{C['base_family']}_d{h:.3f}.npz", name=name); out = os.path.join(outd, f'{name}_d{h:g}.npz')
        try: rep, _ = G.compile_spec(s, out)
        except Exception as e: rep = dict(built=False, error=f'{type(e).__name__}: {e}'[:300], checks={})
        dump(rep, out[:-4] + '.report.json'); res[f'{h:g}'] = dict(built=bool(rep.get('built')), mesh=out if rep.get('built') else None, failed=[k for k, c in (rep.get('checks') or {}).items() if not c.get('ok')] or rep.get('error'))
    return res


def compile_step(batch):
    import r2_score as S
    C = cfg(batch); B = os.path.join(bdir(batch), 'B'); M = rd(os.path.join(B, 'mentor.json')); P = S.prereg(); sd = S.scale(P); _, A, _ = S.archive_vectors(); rows = []
    for b in M.get('built', []):
        iid = b['idea_id']; sf = os.path.join(B, 'mentor', iid + '.spec.json'); tf = os.path.join(B, 'mentor', iid + 't.spec.json'); r = dict(idea_id=iid)
        r['spec'] = compile_both(sf, iid, os.path.join(B, 'compiled'), C) if os.path.exists(sf) else None; r['twin'] = compile_both(tf, iid + 't', os.path.join(B, 'compiled'), C) if os.path.exists(tf) else None
        hl = f"{C['heights']['loosened']:g}"; hr = f"{C['heights']['reference']:g}"
        r['built_both_heights'] = bool(r['spec'] and all(v['built'] for v in r['spec'].values())); r['twin_built'] = bool(r['twin'] and r['twin'][hl]['built'])
        ti = norm_tag(rd(os.path.join(B, 'tags', iid + '.json')).get('tag')); tsf = os.path.join(B, 'tags_spec', iid + '.json'); ts = norm_tag(rd(tsf).get('tag')) if os.path.exists(tsf) else None
        r.update(tag_idea=ti, tag_spec=ts, mechanism_kept=bool(ts) and ts == ti)
        if r['built_both_heights']: d, _ = S.nearest(S.vec(r['spec'][hr]['mesh']), A, sd); r.update(distance_to_archive=round(d, 4), beyond_floor=bool(d > P['distance']['novelty_floor']))
        r['candidate'] = bool(r['built_both_heights'] and r['twin_built'] and r['mechanism_kept']); rows.append(r)
    dump(dict(written=now(), rows=rows, rule='candidate for the draw = specification built at both heights + twin built at the loosened height + the specification keeps the tag of the idea'), os.path.join(B, 'compiled.json'))
    print(f"compile: {len(rows)} specifications, {sum(r['candidate'] for r in rows)} candidates for the draw"); return rows


def draw_lot(cands, n, min_new, seed):
    """cands = [dict(idea_id, tag, beyond_floor)] -> ids picked. Fixed seed; first up to min_new designs beyond the novelty floor, then the rest;
    inside each stage one design per tag in turn (random tag order, random design inside a tag), so no tag gets a second design before every tag had one."""
    rng = np.random.default_rng(seed); cands = sorted(cands, key=lambda c: c['idea_id'])
    if len(cands) <= n: return [c['idea_id'] for c in cands]
    picked = []

    def turn(pool_, quota):
        tags = sorted({c['tag'] for c in pool_}); tags = [tags[i] for i in rng.permutation(len(tags))]; by = {t: [c for c in pool_ if c['tag'] == t] for t in tags}
        for t in tags: by[t] = [by[t][i] for i in rng.permutation(len(by[t]))]
        while quota > 0 and any(by.values()):
            order = sorted(tags, key=lambda t: sum(1 for p in picked if p['tag'] == t))         # tags with fewer picked designs first (stable: keeps the random order inside ties)
            for t in order:
                if quota > 0 and by[t]: c = by[t].pop(0); picked.append(c); quota -= 1; break
    turn([c for c in cands if c.get('beyond_floor')], min(min_new, n))
    turn([c for c in cands if c not in picked], n - len(picked))
    return sorted(c['idea_id'] for c in picked)


def lot(batch):
    C = cfg(batch); B = os.path.join(bdir(batch), 'B'); A = C['arm_B']; rows = rd(os.path.join(B, 'compiled.json'))['rows']
    cands = [dict(idea_id=r['idea_id'], tag=r['tag_idea'], beyond_floor=r.get('beyond_floor')) for r in rows if r['candidate']]; ids = draw_lot(cands, A['lot_n'], A['min_new'], A['seed'])
    kept = [dict(design=f'B-{k + 1:02d}', idea_id=i, tag=next(c['tag'] for c in cands if c['idea_id'] == i), beyond_floor=next(c['beyond_floor'] for c in cands if c['idea_id'] == i)) for k, i in enumerate(ids)]
    res = dict(written=now(), seed=A['seed'], lot_n=A['lot_n'], min_new=A['min_new'], candidates=len(cands), drawn=len(cands) > A['lot_n'], kept=kept, not_selected_by_draw=sorted(c['idea_id'] for c in cands if c['idea_id'] not in ids),
               not_candidates={r['idea_id']: ('not built at both heights' if not r['built_both_heights'] else 'twin not built' if not r['twin_built'] else f"tag changed: idea '{r['tag_idea']}' -> specification '{r['tag_spec']}'") for r in rows if not r['candidate']},
               beyond_floor_kept=sum(bool(k['beyond_floor']) for k in kept))
    dump(res, os.path.join(B, 'lot.json')); print(f"lot: {len(cands)} candidates -> {len(kept)} kept ({res['beyond_floor_kept']} beyond the floor), drawn by lot: {res['drawn']}"); return res


def audit(batch):
    C = cfg(batch); B = os.path.join(bdir(batch), 'B'); out = os.path.join(B, 'audit.json'); rej = sorted(r['idea_id'] for r in rd(os.path.join(B, 'mentor.json')).get('rejected', []))
    if os.path.exists(out): return rd(out)
    if not rej: res = dict(written=now(), drawn=None, why='the mentor rejected no idea'); dump(res, out); print('audit lane: nothing rejected, no draw'); return res
    pick = rej[int(np.random.default_rng(C['arm_B']['seed'] + 1).integers(len(rej)))]; rel = os.path.relpath(B, EVO); sf = os.path.join(B, 'mentor', 'AU-01.spec.json')
    p = (prompt_of('mentor') + f"\nBatch {batch}. AUDIT LANE (rule 4 above): code drew the rejected idea {pick} ({rel}/ideas/{pick}.json). Write a specification for it with the MINIMAL repair that lets it compile, "
         f"whatever your rejection said, as {rel}/mentor/AU-01.spec.json (base_mesh human_study/al/meshes/cage_A_{C['base_family']}_d0.800.npz). Write nothing else. Start now.")
    rec = agent('mentor', p, EVO, C['arm_B']['models']['mentor'], os.path.join(bdir(batch), 'sessions', 'mentor_audit.jsonl'))
    res = dict(written=now(), drawn=pick, rejected=rej, seed=C['arm_B']['seed'] + 1, process=rec, compiled=compile_both(sf, 'AU-01', os.path.join(B, 'compiled'), C) if os.path.exists(sf) else None)
    res['built_both_heights'] = bool(res['compiled'] and all(v['built'] for v in res['compiled'].values())); dump(res, out); print(f"audit lane: drew {pick}; built at both heights: {res['built_both_heights']}"); return res


# ---- isolation check -------------------------------------------------------------------------------------------------------------------
def tool_calls(log):
    """tool calls of a stream-json session log: [(name, input)]"""
    out = []
    for line in open(log, errors='replace'):
        try: e = json.loads(line)
        except ValueError: continue
        for b in ((e.get('message') or {}).get('content') or []) if isinstance(e, dict) and e.get('type') == 'assistant' else []:
            if isinstance(b, dict) and b.get('type') in ('tool_use', 'server_tool_use'): out.append((b.get('name'), b.get('input') or {}))      # server_tool_use: a tool run by the service, such as a second model asked for advice (2026-12-25)
    return out


def helper_model():
    """the model the command-line program itself uses for small side jobs of a session (a title and the like; a few thousand tokens, well under a cent):
    the small tier of the local file. None when there is no local file."""
    f = os.path.join(EVO, 'roles/role_runner.local.json')
    return (rd(f).get('tiers') or {}).get('small') if os.path.exists(f) else None


def second_models(log, helper='local'):
    """models that were paid for in a session besides the model the process was started with and the helper model: [cost in USD] (the names stay in the
    untracked log). Read from the start record (model) and the result record (modelUsage) of a stream-json log; a log without them gives []."""
    own = None; usage = {}; helper = helper_model() if helper == 'local' else helper
    for line in open(log, errors='replace'):
        if '"init"' not in line and '"modelUsage"' not in line: continue
        try: e = json.loads(line)
        except ValueError: continue
        if isinstance(e, dict) and e.get('type') == 'system' and e.get('model'): own = e['model']
        if isinstance(e, dict) and e.get('type') == 'result': usage = e.get('modelUsage') or {}
    same = lambda k, m: m is not None and (k == m or k.startswith(m) or m.startswith(k))
    return [round(float(u.get('costUSD') or 0), 3) for k, u in usage.items() if isinstance(u, dict) and (u.get('costUSD') or 0) > 0 and not same(k, own) and not same(k, helper)]


def one_tier_of(log):
    """violations of the one-tier rule for a role process that is NOT isolated (senior, mentor: they read the repositories and may search the web with their own tools):
    a tool run by the service (a block of type server_tool_use in the session log, such as a second model asked for advice), or a second paid model"""
    srv = set()
    for line in open(log, errors='replace'):
        if 'server_tool_use' not in line: continue
        try: e = json.loads(line)
        except ValueError: continue
        for b in ((e.get('message') or {}).get('content') or []) if isinstance(e, dict) and e.get('type') == 'assistant' else []:
            if isinstance(b, dict) and b.get('type') == 'server_tool_use': srv.add(str(b.get('name')))
    bad = [f'{n}: a tool run by the service' for n in sorted(srv)]; sm = second_models(log)
    if sm: bad.append(f'a second model was paid for in this session ({len(sm)} model(s), {sum(sm):.2f} USD): the process is not of one tier')
    return bad


RESULT_FILES = ('.meta.json', 'lessons_taken', 'results/round2/learn', 'lessons.md', 'lessons.json', 'lines.json', 'cards_scored', 'novelty.json', 'arms.json', 'readout.json', 'score_provisional', 'checks.json',
                'CONCLUSION_AUDIT', 'REHEARSAL_SUMMARY', 'chain_yield', 'prereg_amendment_2026-12-28')      # the friction-demand table is not in the list: its name stands in card texts and in commands that read its frozen copy; its round-2 rows are found in the tool results (senior_shown)      # 'results/round2/learn', not 'round2/learn': a batch may be named learn_... (rehearsal 2026-12-28: a false hit on the batch folder)


def senior_blind(log):
    """violations of the senior's blindness to results: a tool input that names a lessons file or a score file (the senior writes its prediction before any result;
    senior.md forbids results newer than the pre-registration). Read by name only: a listing of a folder is not caught, so the take record is kept out of B/."""
    return sorted({f'{name}: names a lessons or score file ({w})' for name, inp in tool_calls(log) for s_ in _strings(inp) for w in RESULT_FILES if w in s_})


def tool_results(log):
    """what the tools gave back to a process (stream-json log): the text of every tool_result block"""
    out = []
    for line in open(log, errors='replace'):
        if 'tool_result' not in line: continue
        try: e = json.loads(line)
        except ValueError: continue
        for b in ((e.get('message') or {}).get('content') or []) if isinstance(e, dict) and e.get('type') == 'user' else []:
            if isinstance(b, dict) and b.get('type') == 'tool_result': c = b.get('content'); out.append(c if isinstance(c, str) else ' '.join(_strings(c)))
    return out


def earlier_card_numbers(batch):
    """the two numbers of every scored card of the OTHER real batches: [(batch, design, text of the design's value, text of the twin's value)]"""
    out = []
    for f in sorted(glob.glob(os.path.join(EVO, 'work/round2/*/cards_scored.json'))):
        bd = os.path.dirname(f); b = os.path.basename(bd)
        if b == batch or not os.path.exists(os.path.join(bd, 'config.json')) or rd(os.path.join(bd, 'config.json')).get('test'): continue
        out += [(b, c.get('design'), str(c['mu_req']), str(c['mu_req_twin'])) for c in rd(f).get('cards', []) if c.get('mu_req') is not None and c.get('mu_req_twin') is not None]
    return out


FROZEN_TABLE = '104597a'      # the newest commit of results/method/mu_req_field.csv before the pre-registration was frozen (2026-11-18 11:53)
SENIOR_CLOSED = ('results/round2/*CONCLUSION_AUDIT*.md', 'results/round2/learn/*/lessons.md', 'work/round2/*/REHEARSAL_SUMMARY.json')      # pages that quote results of a scored batch
SENIOR_OPEN = ('docs/*.md', 'ops/*.py', 'ops/*.sh', 'roles/prompts/*.md', 'results/round2/prereg.json', 'results/round2/prereg_amendment*.json')      # what the senior may read (the closed amendments are taken out of the last pattern)


def amendments():
    """(open, closed) amendment files for the senior. Closed: every amendment dated after the first case id of round 2 was given out (results/round2/case_ids.json,
    2026-12-23 20:34): from then on an amendment may hold a fact of a run of a round-2 design (amendment 2026-12-25c names a cage translation of a round-1 case; the
    audit 2026-12-28b found that the senior of the second rehearsal read it). An amendment without a readable date is closed."""
    f0 = os.path.join(EVO, 'results/round2/case_ids.json'); first = min([r.get('allocated') or '' for r in rd(f0).get('rows', [])] or ['']) if os.path.exists(f0) else ''
    first = (first or '2026-12-23T20:34')[:16]; op, cl = [], []
    for f in sorted(glob.glob(os.path.join(EVO, 'results/round2/prereg_amendment_*.json'))):
        try: A = rd(f); d = str(A.get('dated') or A.get('date') or A.get('written') or '')
        except ValueError: d = ''
        d = (d.replace(' ', 'T') + 'T00:00'[len(d) - 10:] if len(d) == 10 else d.replace(' ', 'T'))[:16]
        (op if re.match(r'\d{4}-\d\d-\d\dT\d\d:\d\d$', d) and d <= first else cl).append(f)
    return op, cl


def closed_files():
    """the pages closed to the senior: SENIOR_CLOSED and the closed amendments"""
    return sorted({f for g in SENIOR_CLOSED for f in glob.glob(os.path.join(EVO, g))} | set(amendments()[1]))


def _norm(t): return re.sub(r'[\W_]+', '', t).lower()      # a printed text in capitals, folded into short lines, or with marks put between its words, is the same text


def case_classes(ids):
    """{case id: verdict class in small letters} of the given cases, from the live friction-demand table"""
    import csv
    f = os.path.join(EVO, 'results/method/mu_req_field.csv')
    if not os.path.exists(f): return {}
    return {r['design']: r['verdict_class'].strip().lower() for r in csv.DictReader(open(f)) if r.get('design') in ids and len((r.get('verdict_class') or '').strip()) >= 6}


def score_keys(batch):
    """field names of the score files of the other real batches that no file the senior may read holds as a field"""
    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items(): yield k; yield from walk(v)
        elif isinstance(o, list):
            for v in o: yield from walk(v)
    keys = set()
    for f in sorted(glob.glob(os.path.join(EVO, 'work/round2/*/cards_scored.json'))):
        bd = os.path.dirname(f)
        if os.path.basename(bd) == batch or not os.path.exists(os.path.join(bd, 'config.json')) or rd(os.path.join(bd, 'config.json')).get('test'): continue
        for n in ('cards_scored.json', 'arms.json', 'novelty.json', 'readout.json'):
            if os.path.exists(os.path.join(bd, n)): keys |= {k for k in walk(rd(os.path.join(bd, n))) if isinstance(k, str) and len(k) >= 6}
    own = sorted(glob.glob(os.path.join(bdir(batch), 'B/ideas/*.json'))) + sorted(glob.glob(os.path.join(bdir(batch), 'B/tags/*.json'))) + [os.path.join(bdir(batch), 'B/cap.json')] if batch else []
    free = ''.join(open(f, errors='replace').read() for f in [f for g in SENIOR_OPEN for f in sorted(glob.glob(os.path.join(EVO, g))) if f not in closed_files()] + [f for f in own if os.path.exists(f)])
    return sorted(k for k in keys if not re.search('"' + re.escape(k) + '"\\s*:', free))


def closed_subjects():
    """commit subjects that hold a count of outcomes (they stay in the history; the first rehearsal's senior was given one at its start)"""
    try: out = subprocess.run(['git', 'log', '--since=2026-12-23', '--format=%s'], cwd=EVO, capture_output=True, text=True, timeout=60).stdout
    except (OSError, subprocess.SubprocessError): return []
    return [x for x in out.split('\n') if re.search(r'\d+\s+(?:confirmed|refuted|inconclusive)', x)]


def closed_pieces(batch=None):
    """{file: pieces} of the pages closed to the senior. A piece is 48 characters of a run of text inside one line without a double quote or a backslash (the same
    in a file and in a printed value), with spaces taken out and in small letters (so a text printed in capitals or folded into short lines still holds it). Dropped: a piece that a file the senior may read holds too (a sentence copied into a document or a program comment; the ideas,
    the cap record and the tags of the batch itself, which a page made later quotes), and a piece that is only a file path (a listing of names shows no content)."""
    run = re.compile(r'[^\n"\\]{40,}'); closed = closed_files(); own = []
    if batch: B = os.path.join(bdir(batch), 'B'); own = sorted(glob.glob(os.path.join(B, 'ideas/*.json'))) + sorted(glob.glob(os.path.join(B, 'tags/*.json'))) + [os.path.join(B, 'cap.json')]
    free = ''
    for f in [f for g in SENIOR_OPEN for f in sorted(glob.glob(os.path.join(EVO, g))) if f not in closed] + [f for f in own if os.path.exists(f)]:
        t = open(f, errors='replace').read(); free += t + '\n'
        if f.endswith('.json'):
            try: free += '\n'.join(_strings(json.loads(t))) + '\n'
            except ValueError: pass
    out = {}; free = _norm(free)
    for f in closed:
        P = {r[i:i + 48] for r in run.findall(open(f, errors='replace').read()) for i in range(0, len(r) - 47, 48)}
        out[os.path.relpath(f, EVO)] = sorted({_norm(x) for x in P if len(_norm(x)) >= 30 and _norm(x) not in free and len(set(x)) > 12 and not (x.count('/') >= 2 and re.fullmatch(r'[A-Za-z0-9_./*`,;:\u3001 -]+', x.strip())) and not re.fullmatch(r'[A-Za-z0-9_./*-]+', x.strip())})      # a piece that is only file paths (one, or several in a list) shows no content
    return out


def subject_hits(R):
    """closed commit subjects found in tool results (the part of a subject around its count of outcomes, spaces and capitals ignored)"""
    RN = [_norm(r) for r in R]; hit = []
    for x in closed_subjects():
        m = re.search(r'\d+\s+(?:confirmed|refuted|inconclusive)', x); piece = _norm(x[max(0, m.start() - 20):m.end() + 20])
        if any(piece in r for r in RN): hit.append(x[:60])
    return hit


def senior_shown(log, batch):
    """violations of the senior's blindness, read on what the tools GAVE BACK (amendment 2026-12-28e): (1) a tool result that holds both numbers of a scored card of
    another real batch (a result reached through a file the name list does not know: a table, a commit message); (2) a tool result that holds a piece of the text of a
    page closed to the senior (an amendment dated 2026-12-28 or later, an audit page of a round, a lessons page, a rehearsal summary), however the page was reached (a pattern of
    file names, a search, a program). A piece that several closed pages hold names a page only when no page is named by a piece of its own.
    Limits: a result told in other words and without its numbers is not caught; what a process is given at its start is not in its log
    (the role command line switches the list of recent commits off: commit_list_off)."""
    R = tool_results(log); bad = set(); CP = closed_pieces(batch); text = {f: _norm(open(os.path.join(EVO, f), errors='replace').read()) for f in CP}; RN = [_norm(r) for r in R]
    hit = [[f for f in CP if x in text[f]] for x in sorted({x for P in CP.values() for x in P}) if any(x in r for r in RN)]; sure = {fs[0] for fs in hit if len(fs) == 1}
    for x in subject_hits(R): bad.add(f'a tool result holds a commit subject with a count of outcomes ("{x}...")')
    if any(re.search(r'"lesson_(?:type|id)"\s*:\s*"', r) for r in R): bad.add('a tool result holds the lesson fields of an ideator record (which idea was written with which kind of clue)')
    ids = {r['id']: r['batch'] for r in rd(os.path.join(EVO, 'results/round2/case_ids.json')).get('rows', []) if r.get('batch') != batch} if os.path.exists(os.path.join(EVO, 'results/round2/case_ids.json')) else {}
    rows = {m for r in R for m in re.findall(r'(?m)^(?:\s*\d+\t)?(p\d{3}),', r) if m in ids}      # a line of a table that starts with a case id (a file read through the reading tool has its line number in front)
    rows |= {m for r in R for ln in r.split('\n') if re.search(r'\b[A-Z]{4,}/[a-z][\w-]+', ln) for m in re.findall(r'\bp\d{3}\b', ln) if m in ids}      # a line with a case id and a verdict class, whatever the separator
    cls = case_classes(ids)      # the class of each of these cases in the live table: found on one line with its case id in any letter case (amendment 2026-12-28g)
    rows |= {m for r in R for ln in r.lower().split('\n') for m in re.findall(r'\bp\d{3}\b', ln) if cls.get(m) and cls[m] in ln}
    # the fields of a score file, however it was printed: three or more field names of the score files of other real batches, in the form a file holds them
    keys = score_keys(batch); nk = max((sum(1 for k in keys if re.search('"' + re.escape(k) + '"\\s*:', r)) for r in R), default=0)
    if nk >= 3: bad.add(f'a tool result holds {nk} field names of the score files of another real batch')
    words = r'(?:confirmed|refuted|inconclusive)'
    for b, d, x, y in earlier_card_numbers(batch):
        if any(re.search(r'\b' + re.escape(d) + r'\b[^\n]{0,40}\b' + words + r'|\b' + words + r'\b[^\n]{0,40}\b' + re.escape(d) + r'\b', r, re.I) for r in R): bad.add(f'a tool result names card {d} of batch {b} with an outcome word')      # either order, any letter case (amendment 2026-12-28g)
        if x != y and not any(x in r and y in r for r in R) and any(x in r for r in R) and any(y in r for r in R): bad.add(f'two tool results hold one number each of card {d} of batch {b} (weaker: may be chance)')
    for b in sorted({ids[m] for m in rows}): bad.add(f"a tool result holds table rows of {sum(ids[m] == b for m in rows)} case(s) of batch {b}")
    bad |= {f'a tool result holds text of {f}' for f in sure} | {'a tool result holds text that these closed pages share: ' + ', '.join(fs) for fs in hit if len(fs) > 1 and not sure & set(fs)}
    for b, d, x, y in earlier_card_numbers(batch):
        if any((x in r and y in r) if x != y else r.count(x) >= 2 for r in R): bad.add(f'a tool result holds both numbers of card {d} of batch {b}')
    return sorted(bad)


def _strings(o):
    if isinstance(o, str): yield o
    elif isinstance(o, dict):
        for v in o.values(): yield from _strings(v)
    elif isinstance(o, (list, tuple)):
        for v in o: yield from _strings(v)


def isolation_of(log, folder):
    """violations of one process: a web tool, or a path in any tool input that leaves the process's own folder (system places excepted).
    Every text value of a tool input is read as it is (not its JSON form, where a line break hides the start of a path). An absolute path counts when
    its first part is a place on this machine: "/+" in a drawing of an idea is not a path (round 1, 2026-12-23: three ideas were dropped for it)."""
    ok_prefix = (os.path.realpath(folder), '/dev/null', '/usr/', '/bin/', '/opt/', '/proc/self'); bad = []; calls = tool_calls(log)
    for name, inp in calls:
        if name in WEB: bad.append(f'{name}: web tool'); continue
        if name not in LOCAL_TOOLS: bad.append(f'{name}: not a local file tool (connectors, skills, sub-agents and messages are channels to outside the folder)'); continue
        for s in _strings(inp):
            for m in re.findall(r'(?<![\w.])(/[\w.@+-]+(?:/[\w.@+-]+)*)', s):
                if not os.path.exists('/' + m.split('/')[1]): continue
                if not any(os.path.realpath(m).startswith(p) or m.startswith(p) for p in ok_prefix): bad.append(f'{name}: path {m}')
            if re.search(r'(?<![.\w])\.\./|(?<![\w.])~/|\$\{?HOME\b', s) or re.search('biocage', s, re.I): bad.append(f'{name}: reaches out of its folder ({s[:120]!r})')
    if not calls: bad.append('no tool call found in the session log although the process wrote its file: the log cannot show what it did (unreadable format = not clean)')
    sm = second_models(log)      # 2026-12-25: a role process of one tier that asked a second model is not the process the configuration names (found in a rehearsal: an account setting gave every role process an adviser model)
    if sm: bad.append(f'a second model was paid for in this session ({len(sm)} model(s), {sum(sm):.2f} USD): the process is not of one tier')
    return dict(tool_calls=len(calls), violations=sorted(set(bad)))


def isolation(batch):
    B = os.path.join(bdir(batch), 'B'); rows = []
    for f in sorted(glob.glob(os.path.join(B, 'ideas/I-*.meta.json'))) + sorted(glob.glob(os.path.join(B, 'tags/I-*.json'))) + sorted(glob.glob(os.path.join(B, 'tags_spec/I-*.json'))):
        m = rd(f); m = m.get('process', m); log = os.path.join(EVO, m['log']); r = dict(process=os.path.basename(log), role=m['role'], folder=m['cwd'], outside_repositories=not any(os.path.realpath(m['cwd']).startswith(os.path.realpath(x) + os.sep) for x in (EVO, PLAT)))
        r.update(isolation_of(log, m['cwd']) if os.path.exists(log) else dict(tool_calls=None, violations=['no session log'])); r['ok'] = r['outside_repositories'] and not r['violations']; rows.append(r)
    tier = []      # senior and mentor are not isolated; the one-tier rule (amendment 2026-12-25d) holds for them too
    for f in (os.path.join(B, 'senior.process.json'), os.path.join(B, 'mentor.process.json')):
        if not os.path.exists(f): continue
        m = rd(f); log = os.path.join(EVO, m['log']); v = one_tier_of(log) if os.path.exists(log) else ['no session log']
        if m['role'] == 'senior' and os.path.exists(log): v = v + senior_blind(log) + senior_shown(log, batch)
        tier.append(dict(process=os.path.basename(log), role=m['role'], violations=v, ok=not v))
    res = dict(written=now(), processes=len(rows), ok=sum(r['ok'] for r in rows), failed=[r for r in rows if not r['ok']] + [r for r in tier if not r['ok']], rows=rows, one_tier_rows=tier,
               passed=bool(rows) and all(r['ok'] for r in rows) and all(r['ok'] for r in tier),
               rule='naive and tagger processes: folder outside both repositories, no web tool, no tool run by the service, no second paid model, no path outside the own folder in any tool input (read from the session logs). '
                    'Senior and mentor processes (rows one_tier_rows): no tool run by the service, no second paid model; the senior also: no tool input that names a lessons or a score file (amendment 2026-12-28b), no tool result that holds both numbers of a scored card of another real batch or text of a page closed to the senior (amendment 2026-12-28e)')
    dump(res, os.path.join(B, 'isolation.json')); print(f"isolation: {res['ok']} of {res['processes']} naive and tagger processes clean" + (f"; senior and mentor: {sum(r['ok'] for r in tier)} of {len(tier)} of one tier" if tier else '') + ('; passed' if res['passed'] else '; NOT PASSED')); return res


# ---- proposals -------------------------------------------------------------------------------------------------------------------------
def proposals(batch):
    C = cfg(batch); B = os.path.join(bdir(batch), 'B'); L = rd(os.path.join(B, 'lot.json')); hr, hl = C['heights']['reference'], C['heights']['loosened']; rows = []
    two = [dict(height_mm=hr, role='reference: the verdict is read here'), dict(height_mm=hl, role='loosened: fixation without relying on the squeeze force')]
    for k in L['kept']:
        idea = rd(os.path.join(B, 'ideas', k['idea_id'] + '.json'))
        rows.append(dict(id=k['design'], arm='B', kind='design', source='ideation chain', why=f"idea {k['idea_id']} (tag: {k['tag']}): {idea.get('mechanism_one_sentence', '')}", idea_id=k['idea_id'], mechanism_tag=k['tag'],
                         spec_file=os.path.join(B, 'mentor', k['idea_id'] + '.spec.json'), base_family=C['base_family'], runs=two))
        rows.append(dict(id=k['design'] + 't', arm='B', kind='twin', twin_of=k['design'], source='ablation twin', why=f"twin of {k['design']} as the card of idea {k['idea_id']} describes it", idea_id=k['idea_id'],
                         spec_file=os.path.join(B, 'mentor', k['idea_id'] + 't.spec.json'), base_family=C['base_family'], runs=[dict(height_mm=hl, role='ablation twin: tied screening at the loosened height only')],
                         single_height_reason='ablation twin of an experiment card: tied screening at the loosened height only (pre-registration amendment a)'))
    au = rd(os.path.join(B, 'audit.json')) if os.path.exists(os.path.join(B, 'audit.json')) else {}
    if au.get('built_both_heights'):
        rows.append(dict(id='AU-01', arm='audit', kind='design', source='audit lane', why=f"mentor-rejected idea {au['drawn']}, drawn by code, minimal repair", idea_id=au['drawn'], spec_file=os.path.join(B, 'mentor', 'AU-01.spec.json'), base_family=C['base_family'], runs=two))
    dump(dict(meta=dict(arm='B + audit lane', batch=batch, created=now(), lot=os.path.relpath(os.path.join(B, 'lot.json'), EVO)), proposals=rows), os.path.join(B, 'proposals.json'))
    print(f"proposals: {sum(r['kind'] == 'design' and r['arm'] == 'B' for r in rows)} designs, {sum(r['kind'] == 'twin' for r in rows)} twins, {sum(r['arm'] == 'audit' for r in rows)} audit-lane design"); return rows


def kinds_table(batch):
    """per ideator kind: ideas, mechanism tags, ideas kept by the cap, designs in the lot. Descriptive only: the registered comparison is arm B (all kinds together) against arm R."""
    C = cfg(batch); B = os.path.join(bdir(batch), 'B'); tags = rd(os.path.join(B, 'cap.json')).get('tags', {}) if os.path.exists(os.path.join(B, 'cap.json')) else {}
    kept = set(rd(os.path.join(B, 'cap.json')).get('kept', [])) if tags else set(); lot_ = {k['idea_id'] for k in rd(os.path.join(B, 'lot.json'))['kept']} if os.path.exists(os.path.join(B, 'lot.json')) else set(); T = {}
    for f in sorted(glob.glob(os.path.join(B, 'ideas/I-*.meta.json'))):
        m = rd(f); t = T.setdefault(m.get('ideator_kind', 'lay_medium'), dict(ideas=0, wrote_an_idea=0, tags={}, kept_by_the_cap=0, designs_in_the_lot=0)); i = m['idea_id']
        t['ideas'] += 1; t['wrote_an_idea'] += 'idea_sha256' in m; t['kept_by_the_cap'] += i in kept; t['designs_in_the_lot'] += i in lot_
        if m.get('lesson_type'): t.setdefault('lesson_lines', []).append(dict(idea_id=i, lesson_id=m.get('lesson_id'), lesson_type=m['lesson_type'], tag=tags.get(i)))
        if i in tags: t['tags'][tags[i] or '(no tag)'] = t['tags'].get(tags[i] or '(no tag)', 0) + 1
    out = dict(batch=batch, written=now(), kinds=[dict(k, **T.get(k['name'], {})) for k in kinds_of(C)], note='descriptive: counts per ideator kind; no claim on a difference between kinds is registered')
    dump(out, os.path.join(B, 'ideator_kinds.json')); return out


def run_all(batch):
    naive(batch); tag(batch, 'ideas'); cap(batch); senior(batch); mentor(batch); tag(batch, 'specs'); compile_step(batch); lot(batch); audit(batch); iso = isolation(batch); proposals(batch); kinds_table(batch); return iso


# ---- plumbing test with the stand-in role program ----------------------------------------------------------------------------------------
def selftest():
    import tempfile
    batch = '_selftest_ideation'; bd = bdir(batch); shutil.rmtree(bd, ignore_errors=True); tmp = tempfile.mkdtemp(prefix='r2_iso_'); os.environ['R2_AGENT_STUB'] = os.path.join(EVO, 'ops/r2_agent_stub.py'); c = {}
    try:
        dump(dict(batch=batch, heights=dict(reference=0.8, loosened=0.5), base_family='axial_mix',
                  arm_B=dict(n_naive=8, lot_n=3, min_new=2, per_tag_cap=2, replacements_max=2, seed=11, cues=CUES, iso_root=tmp, models=dict(naive='-', tagger='-', senior='-', mentor='-'))), os.path.join(bd, 'config.json'))
        iso = run_all(batch); B = os.path.join(bd, 'B'); capr = rd(os.path.join(B, 'cap.json')); L = rd(os.path.join(B, 'lot.json')); H = rd(os.path.join(B, 'cards/HASHES.json')); P = rd(os.path.join(B, 'proposals.json'))['proposals']
        tags = capr['tags']; c['one_idea_per_process_in_its_own_empty_folder'] = len({rd(f)['cwd'] for f in glob.glob(os.path.join(B, 'ideas/*.meta.json'))}) == len(glob.glob(os.path.join(B, 'ideas/*.meta.json'))) >= 8
        c['cap_keeps_at_most_two_per_tag'] = max(sum(1 for i in capr['kept'] if tags[i] == t) for t in set(tags.values())) <= 2 and len(capr['over_cap']) > 0
        c['replacements_asked_and_bounded'] = capr['passes'][0]['replacements_asked'] > 0 and len(tags) <= 8 + 2
        c['every_kept_idea_has_a_stamped_card'] = set(H['cards']) == set(capr['kept']) and all(v['unchanged'] for v in H['cards'].values())
        c['lot_size_and_spread'] = len(L['kept']) == 3 and L['drawn'] and len({k['tag'] for k in L['kept']}) == min(3, len({r['tag_idea'] for r in rd(os.path.join(B, 'compiled.json'))['rows'] if r['candidate']}))
        c['audit_lane_drew_a_rejected_idea'] = rd(os.path.join(B, 'audit.json')).get('drawn') in [r['idea_id'] for r in rd(os.path.join(B, 'mentor.json'))['rejected']]
        c['proposals_designs_twins'] = sum(p['kind'] == 'twin' for p in P) == 3 and all(os.path.exists(p['spec_file']) for p in P) and all(len(p['runs']) == (1 if p['kind'] == 'twin' else 2) for p in P)
        c['isolation_clean_on_clean_logs'] = iso['passed']
        # the check must catch a process that reads a repository file or uses the web (made-up logs)
        bad = os.path.join(tmp, 'bad.jsonl'); folder = os.path.join(tmp, 'x'); os.makedirs(folder)
        ev = lambda name, inp: json.dumps(dict(type='assistant', message=dict(content=[dict(type='tool_use', name=name, input=inp)]))) + '\n'
        open(bad, 'w').write(ev('Read', dict(file_path=os.path.join(EVO, 'docs/PLAN.md')))); v1 = isolation_of(bad, folder)['violations']
        open(bad, 'w').write(ev('WebSearch', dict(query='cervical cage'))); v2 = isolation_of(bad, folder)['violations']
        open(bad, 'w').write(ev('Bash', dict(command='cat ../../notes.txt'))); v3 = isolation_of(bad, folder)['violations']
        open(bad, 'w').write(ev('Write', dict(file_path=os.path.join(folder, 'idea.json'), content='{}'))); v4 = isolation_of(bad, folder)['violations']
        open(bad, 'w').write('{"type": "something else"}\n'); v5 = isolation_of(bad, folder)['violations']
        art = '   ....... ########\\\\+\n      ##...... ########/+\n   ..../   /A\\\\   1/2  N/mm  +###/+\n'      # a drawing with "/+", "..../" and "/A": no place on this machine
        open(bad, 'w').write(ev('Write', dict(file_path=os.path.join(folder, 'idea.json'), content=art)) + ev('Bash', dict(command="cat > idea.json <<'EOF'\n" + art + "EOF"))); v7 = isolation_of(bad, folder)['violations']
        open(bad, 'w').write(ev('Bash', dict(command='cd .\n/bin/cat\n' + os.path.join(EVO, 'docs/PLAN.md')))); v8 = isolation_of(bad, folder)['violations']      # a path at the start of a line
        open(bad, 'w').write(ev('Bash', dict(command='cat ~/notes.txt'))); v9 = isolation_of(bad, folder)['violations']
        c['isolation_accepts_a_drawing_and_catches_a_path_after_a_line_break_and_the_home_folder'] = not v7 and bool(v8) and bool(v9)
        c['isolation_catches_repository_read_web_and_parent_folder'] = bool(v1) and bool(v2) and bool(v3) and not v4
        open(bad, 'w').write(ev('mcp__drive__search', dict(q='x')) + ev('Skill', dict(skill='deep-research'))); v6 = isolation_of(bad, folder)['violations']
        c['isolation_fails_a_log_without_readable_tool_calls'] = bool(v5)
        okw = ev('Write', dict(file_path=os.path.join(folder, 'idea.json'), content='{}'))
        open(bad, 'w').write(okw + json.dumps(dict(type='assistant', message=dict(content=[dict(type='server_tool_use', name='advisor', input={})]))) + '\n'); v10 = isolation_of(bad, folder)['violations']
        start = json.dumps(dict(type='system', subtype='init', model='tier-model-x')) + '\n'
        open(bad, 'w').write(start + okw + json.dumps(dict(type='result', modelUsage={'tier-model-x': dict(costUSD=0.2), 'helper-model': dict(costUSD=0.0), 'other-model-y': dict(costUSD=0.9)})) + '\n'); v11 = isolation_of(bad, folder)['violations']
        open(bad, 'w').write(start + okw + json.dumps(dict(type='result', modelUsage={'tier-model-x': dict(costUSD=0.2), 'helper-model': dict(costUSD=0.0)})) + '\n'); v12 = isolation_of(bad, folder)['violations']
        open(bad, 'w').write(start + okw + json.dumps(dict(type='result', modelUsage={'tier-model-x': dict(costUSD=0.2), 'helper-model': dict(costUSD=0.002)})) + '\n')
        c['isolation_catches_a_service_tool_and_a_second_paid_model_and_accepts_the_helper_model'] = bool(v10) and bool(v11) and not v12 and second_models(bad, helper='helper-model') == [] and second_models(bad, helper=None) == [0.002]
        c['isolation_catches_connectors_and_skills'] = len(v6) == 2
        open(bad, 'w').write(start + ev('WebSearch', dict(query='x')) + ev('Read', dict(file_path=os.path.join(EVO, 'docs/PLAN.md'))) + json.dumps(dict(type='result', usage=dict(server_tool_use=dict(web_search_requests=0)), modelUsage={'tier-model-x': dict(costUSD=1.5)})) + '\n'); t1 = one_tier_of(bad)
        open(bad, 'w').write(start + json.dumps(dict(type='assistant', message=dict(content=[dict(type='server_tool_use', name='advisor', input={})]))) + '\n'); t2 = one_tier_of(bad)
        open(bad, 'w').write(start + json.dumps(dict(type='result', modelUsage={'tier-model-x': dict(costUSD=1.5), 'other-model-y': dict(costUSD=0.9)})) + '\n'); t3 = one_tier_of(bad)
        c['one_tier_rule_for_senior_and_mentor_accepts_own_web_search_and_repository_reads_and_catches_a_service_tool_and_a_second_paid_model'] = not t1 and len(t2) == 1 and len(t3) == 1
        base = ['prog', '-p', '{prompt}', '--model', '{model}']
        c['role_command_line_must_switch_the_adviser_off_with_an_empty_string'] = (adviser_off(base + ['--settings', '{"advisorModel": ""}']) and adviser_off(base + ['--settings', '{"x": 1, "advisorModel": ""}', '--verbose'])
            and not adviser_off(base) and not adviser_off(base + ['--settings', '{"advisorModel": null}']) and not adviser_off(base + ['--settings', '{"advisorModel": "some-model"}'])
            and not adviser_off(base + ['--note', 'advisorModel']) and not adviser_off(base + ['--settings']) and not adviser_off(base + ['--settings', 'not json'])
            and not adviser_off(base + ['--settings', '{"advisorModel": ""}', '--settings', '{"advisorModel": "some-model"}']) and not adviser_off(base + ['--settings', '{"advisorModel": ""}', '--settings', '{"x": 1}'])
            and not adviser_off(base + ['--settings', '{"advisorModel": ""}', '--settings={"advisorModel": "some-model"}']) and adviser_off(base + ['--settings', '{"advisorModel": "some-model"}', '--settings', '{"advisorModel": ""}'])
            and adviser_off(base + ['--settings={"advisorModel": ""}']))
        # lot rule on made-up candidates: 12 candidates, 4 tags, 5 beyond the floor
        cands = [dict(idea_id=f'I-{i:02d}', tag=f't{i % 4}', beyond_floor=i in (1, 2, 3, 5, 9)) for i in range(1, 13)]; pk = draw_lot(cands, 7, 3, 5); sel = [x for x in cands if x['idea_id'] in pk]
        cnt = [sum(1 for x in sel if x['tag'] == f't{k}') for k in range(4)]
        c['lot_rule'] = len(pk) == 7 and sum(x['beyond_floor'] for x in sel) >= 3 and max(cnt) - min(cnt) <= 1 and pk == draw_lot(cands, 7, 3, 5) and pk != draw_lot(cands, 7, 3, 6)
        def refused(R, label):
            try: model_name(R, label); return False
            except SystemExit: return True
        c['tier_label_gives_the_local_model_name_or_stops'] = model_name(dict(tiers=dict(small='s1', medium='m1', large='l1')), 'medium') == 'm1' and refused(dict(tiers=dict(small='s1')), 'large') and refused({}, 'medium') and set(ROLE_TIER) == {'naive', 'tagger', 'senior', 'mentor'}
        c['no_compile_ended_with_a_program_error'] = not [1 for r in rd(os.path.join(B, 'compiled.json'))['rows'] for k in ('spec', 'twin') if r.get(k) for v in r[k].values() if isinstance(v.get('failed'), str)]      # a string = an exception, not a refusal by the compiler's checks
        # ideator kinds (from round 2 on): the kinds take turns, every kind gets the same number of ideas, each process gets the task text and the tier of its kind
        import difflib
        kb = '_selftest_kinds'; shutil.rmtree(bdir(kb), ignore_errors=True)
        try:
            dump(dict(batch=kb, arm_B=dict(n_naive=8, cues=CUES, iso_root=tmp, ideator_kinds=IDEATOR_KINDS, models=dict(naive='-'))), os.path.join(bdir(kb), 'config.json'))
            try: naive(kb); c['a_kind_with_a_lesson_line_needs_a_lessons_table_taken_before'] = False
            except SystemExit: c['a_kind_with_a_lesson_line_needs_a_lessons_table_taken_before'] = not glob.glob(os.path.join(bdir(kb), 'B/ideas/*'))
            ld = os.path.join(EVO, 'results/round2/learn/_selftest_kinds'); shutil.rmtree(ld, ignore_errors=True); os.makedirs(ld); dump(dict(made_up=True), os.path.join(ld, 'lessons.json')); open(os.path.join(ld, 'lessons.md'), 'w').write('made-up page\n')
            LN = [dict(id='untried-01', type='untried', text='線索甲：沒有人試過吸附'), dict(id='rule-01', type='rule', text='線索乙：貼骨面越硬越不滑')]
            dump(dict(lessons=os.path.relpath(os.path.join(ld, 'lessons.json'), EVO), lessons_sha256=sha_file(os.path.join(ld, 'lessons.json')), page=os.path.relpath(os.path.join(ld, 'lessons.md'), EVO), page_sha256=sha_file(os.path.join(ld, 'lessons.md')), lines=LN),
                 os.path.join(bdir(kb), 'learn/lessons_taken.json')); naive(kb)
            M = [rd(f) for f in sorted(glob.glob(os.path.join(bdir(kb), 'B/ideas/I-*.meta.json')))]; names = [k['name'] for k in IDEATOR_KINDS]
            pt = lambda i: open(os.path.join(bdir(kb), 'sessions', f'naive_I-{i:02d}.jsonl.prompt.txt')).read()
            c['ideator_kinds_take_turns_with_their_task_text_and_tier'] = ([m['ideator_kind'] for m in M] == names * 2 and [m['tier'] for m in M] == ['medium', 'large', 'medium', 'medium'] * 2
                                                                           and '前窄後寬' in pt(1) and '前窄後寬' in pt(2) and '前窄後寬' not in pt(3) and '不可以靠骨頭表面凹窩的坡度' in pt(3) and '不可以靠骨頭表面凹窩的坡度' not in pt(1))
            c['only_the_informed_kind_sees_a_lesson_line_and_each_of_its_ideas_another_one'] = ('線索甲' in pt(4) and '線索乙' in pt(8) and '線索乙' not in pt(4) and '{LESSON}' not in pt(4) and not any('線索' in pt(i) for i in (1, 2, 3, 5, 6, 7))
                                                                                             and [m.get('lesson_id') for m in M] == [None, None, None, 'untried-01', None, None, None, 'rule-01'] and M[3]['lessons_sha256'] == sha_file(os.path.join(ld, 'lessons.json')))
            dump(dict(changed=True), os.path.join(ld, 'lessons.json'))
            try: lessons_taken(kb); c['a_lessons_table_changed_after_it_was_taken_is_refused'] = False
            except SystemExit: c['a_lessons_table_changed_after_it_was_taken_is_refused'] = True
            t = kinds_table(kb); c['table_per_ideator_kind'] = [(k['name'], k['ideas']) for k in t['kinds']] == [(n, 2) for n in names]
            Cq = rd(os.path.join(bdir(kb), 'config.json')); Cq['arm_B']['n_naive'] = 9; dump(Cq, os.path.join(bdir(kb), 'config.json'))
            try: naive(kb); c['unequal_number_of_ideas_per_kind_refused'] = False
            except SystemExit: c['unequal_number_of_ideas_per_kind_refused'] = True
        finally: shutil.rmtree(bdir(kb), ignore_errors=True); shutil.rmtree(os.path.join(EVO, 'results/round2/learn/_selftest_kinds'), ignore_errors=True)
        P = os.path.join(EVO, 'roles/prompts'); dl = [l for l in difflib.unified_diff(open(os.path.join(P, 'naive.md')).read().splitlines(), open(os.path.join(P, 'naive_lesson.md')).read().splitlines(), lineterm='', n=0) if l[:1] in '+-' and l[:3] not in ('+++', '---')]
        c['the_task_text_of_the_informed_kind_is_the_text_of_round_1_plus_the_lesson_lines'] = len(dl) == 4 and all(l.startswith('+') for l in dl) and sum('{LESSON}' in l for l in dl) == 1
        c['three_kinds_stay_ignorant'] = [bool(k.get('lesson')) for k in IDEATOR_KINDS] == [False, False, False, True] and all('{LESSON}' not in open(os.path.join(P, k['prompt'] + '.md')).read() for k in IDEATOR_KINDS[:3])
        P = os.path.join(EVO, 'roles/prompts'); df = [l for l in difflib.unified_diff(open(os.path.join(P, 'naive.md')).read().splitlines(), open(os.path.join(P, 'naive_no_slope.md')).read().splitlines(), lineterm='', n=0) if l[:1] in '+-' and l[:3] not in ('+++', '---')]
        c['the_two_task_texts_differ_in_the_slope_sentence_and_the_ban_only'] = len(df) == 3 and df[0].startswith('-- S9') and df[1].startswith('+- S9') and df[2].startswith('+限制')
        c['a_batch_without_kinds_has_the_one_kind_of_round_1'] = kinds_of(dict(arm_B=dict(models=dict(naive='medium')))) == [dict(name='lay_medium', prompt='naive', tier='medium')] and all(rd(f).get('ideator_kind') == 'lay_medium' for f in glob.glob(os.path.join(B, 'ideas/*.meta.json')))
        open(bad, 'w').write(ev('Read', dict(file_path=os.path.join(EVO, 'work/round2/x/B/ideas/I-01.json'))) + ev('Read', dict(file_path=os.path.join(EVO, 'docs/PLAN.md')))); s1 = senior_blind(bad)
        open(bad, 'w').write(ev('Read', dict(file_path=os.path.join(EVO, 'work/round2/r1/cards_scored.json')))); s2 = senior_blind(bad)
        open(bad, 'w').write(ev('Bash', dict(command='cat results/round2/learn/r1_final/lessons.md'))); s3 = senior_blind(bad)
        open(bad, 'w').write(ev('Bash', dict(command='ls -R work/round2/learn_reh_1228 | head -50; cat work/round2/learn_reh_1228/B/ideas/I-01.json'))); s4 = senior_blind(bad)
        c['the_senior_may_not_name_a_lessons_or_score_file'] = not s1 and len(s2) == 1 and bool(s3) and not s4
        res = lambda t: json.dumps(dict(type='user', message=dict(content=[dict(type='tool_result', content=t)]))) + '\n'; nums = earlier_card_numbers('_no_such_batch_')
        if nums:      # a real scored batch exists on this machine: its card numbers are the test material
            b0, d0, x0, y0 = next((n for n in nums if n[2] != n[3]), nums[0])
            open(bad, 'w').write(res(f'the design needs {x0} against {y0} of the twin')); h1 = senior_shown(bad, '_no_such_batch_')
            open(bad, 'w').write(res(f'a table with {x0} in one row') + res(f'another text with {y0}')); h2 = senior_shown(bad, '_no_such_batch_')
            open(bad, 'w').write(res(f'the design needs {x0} against {y0} of the twin')); h3 = senior_shown(bad, b0) if len({n[0] for n in nums}) == 1 else []
            c['the_senior_may_not_be_shown_both_numbers_of_an_earlier_card'] = len(h1) >= 1 and (not h2 or (x0 != y0 and len(h2) == 1 and 'weaker' in h2[0])) and not h3 and tool_results(bad) == [f'the design needs {x0} against {y0} of the twin']
        g = ['x', '--settings']
        c['role_command_line_must_switch_the_list_of_recent_commits_off'] = (commit_list_off(g + ['{"advisorModel": "", "includeGitInstructions": false}']) and not commit_list_off(g + ['{"advisorModel": ""}'])
            and not commit_list_off(g + ['{"includeGitInstructions": true}']) and not commit_list_off(g + ['{"includeGitInstructions": null}']) and not commit_list_off(g + ['{"includeGitInstructions": false}', '--settings', '{"advisorModel": ""}'])
            and not commit_list_off(['x']) and commit_list_off(['x', '--settings={"includeGitInstructions": false}']))
        op_, cl_ = amendments(); base = lambda L: {os.path.basename(f)[len('prereg_amendment_'):-5] for f in L}
        c['amendments_dated_after_the_first_round_2_case_are_closed_to_the_senior'] = ({'2026-11-18a', '2026-11-22a', '2026-12-23f'} <= base(op_) and {'2026-12-25a', '2026-12-25c', '2026-12-28e'} <= base(cl_) and not base(op_) & base(cl_)
                                                                                   and not any(x >= '2026-12-25' for x in base(op_)))
        if nums:
            open(bad, 'w').write(res(f'{d0}   wedge   refuted')); k1 = senior_shown(bad, '_no_such_batch_'); open(bad, 'w').write(res(json.dumps(dict(lesson_type='refuted', lesson_id='refuted-01')))); k2 = senior_shown(bad, '_no_such_batch_')
            open(bad, 'w').write(res(json.dumps(dict(lesson_type=None, lesson_id=None)))); k3 = senior_shown(bad, '_no_such_batch_'); sk = score_keys('_no_such_batch_')
            open(bad, 'w').write(res(json.dumps({k: 1 for k in sk[:3]}, indent=1))); k4 = senior_shown(bad, '_no_such_batch_'); open(bad, 'w').write(res(json.dumps({k: 1 for k in sk[:2]}))); k5 = senior_shown(bad, '_no_such_batch_')
            c['a_card_with_its_outcome_word_the_lesson_fields_and_the_fields_of_a_score_file_are_found'] = (any('with an outcome word' in x for x in k1) and any('lesson fields' in x for x in k2) and not k3
                                                                                                         and len(sk) >= 3 and any('field names of the score files' in x for x in k4) and not k5)
        cp = closed_pieces(); one = next(((f, P[len(P) // 2]) for f, P in sorted(cp.items()) if P), None)
        if one:
            open(bad, 'w').write(res('a listing: ' + ' '.join(sorted(cp)))); n1 = senior_shown(bad, '_no_such_batch_')
            open(bad, 'w').write(res('printed by a program: ' + one[1] + ' and more')); n2 = senior_shown(bad, '_no_such_batch_')
            open(bad, 'w').write(res('PRINTED IN CAPITALS AND FOLDED: ' + one[1][:15].upper() + '\n   ' + one[1][15:].upper())); n2b = senior_shown(bad, '_no_such_batch_'); n2 = n2 if n2b == n2 else []
            rid = rd(os.path.join(EVO, 'results/round2/case_ids.json'))['rows'][0]
            open(bad, 'w').write(res(f"design,family\n{rid['id']},x,0.5\n")); n3 = senior_shown(bad, '_no_such_batch_'); open(bad, 'w').write(res(f"the card of case {rid['id']}, as its text says")); n4 = senior_shown(bad, '_no_such_batch_')
            open(bad, 'w').write(res(f"design,family\n{rid['id']},x,0.5\n")); n5 = senior_shown(bad, rid['batch'])
            c['a_table_row_of_a_round_2_case_of_another_batch_is_found'] = n3 == [f"a tool result holds table rows of 1 case(s) of batch {rid['batch']}"] and not n4 and not n5
            c['a_page_closed_to_the_senior_is_found_by_its_text_not_by_its_name'] = not n1 and f'a tool result holds text of {one[0]}' in n2 and all(x.startswith('a tool result holds text of ') for x in n2)
        c['a_real_batch_of_four_kinds_has_cues_for_its_replacements'] = 5 * len(IDEATOR_KINDS) + 4 <= len(CUES) == len(set(CUES))
        c['an_idea_that_repeats_its_clue_is_found_by_its_words'] = (clue_echo(dict(mechanism_one_sentence='模擬說凸脊沒用，所以我反過來做')) == ['模擬'] and clue_echo(dict(mechanism_one_sentence='後段一道圓緩的凸脊卡在骨面後緣', analogy='線索')) == []
                                                                    and clue_echo(dict(a=dict(b=['依照那條線索']))) == ['線索'])
        os.makedirs(os.path.join(tmp, 'Bq/ideas')); dump(dict(idea_id='I-04', clue_words_in_idea=['模擬']), os.path.join(tmp, 'Bq/ideas/I-04.meta.json')); dump(dict(idea_id='I-08', clue_words_in_idea=[]), os.path.join(tmp, 'Bq/ideas/I-08.meta.json')); dump(dict(idea_id='I-01'), os.path.join(tmp, 'Bq/ideas/I-01.meta.json'))
        c['ideas_with_clue_words_are_listed_for_the_cap'] = clue_ideas(os.path.join(tmp, 'Bq')) == ['I-04']
        c['a_rejection_that_cites_an_earlier_result_is_found'] = (cites_earlier_result(dict(idea_id='I-02', rule='S4', evidence='the lessons table shows this mechanism was refuted')) and cites_earlier_result(dict(rule='C1', evidence='類似的點子上一輪失敗'))
                                                                  and not cites_earlier_result(dict(idea_id='I-02', rule='S4', evidence='void fraction 0.41 above the limit')))
        c['cap_rule'] = cap_rule([('a', 'x'), ('b', 'x'), ('c', 'x'), ('d', 'y'), ('e', '')], 2) == (['a', 'b', 'd'], ['c'], ['e'])
    finally:
        shutil.rmtree(tmp, ignore_errors=True); os.environ.pop('R2_AGENT_STUB', None)
    out = dict(written=now(), checks=c, passed=all(c.values()), note='role processes replaced by ops/r2_agent_stub.py: this tests the program steps, not the quality of any idea')
    dump(out, os.path.join(EVO, 'results/round2/ideation_selftest.json')); shutil.rmtree(bd, ignore_errors=True); return out


if __name__ == '__main__':
    step = sys.argv[1] if len(sys.argv) > 1 else ''
    if step == 'selftest': r = selftest(); print(json.dumps(r, indent=1)); sys.exit(0 if r['passed'] else 1)
    if len(sys.argv) < 3: print(__doc__); sys.exit(2)
    b = sys.argv[2]
    f = dict(naive=naive, cap=cap, senior=senior, mentor=mentor, compile=compile_step, lot=lot, audit=audit, isolation=isolation, proposals=proposals, kinds=kinds_table, all=run_all).get(step)
    if step == 'tag': tag(b, sys.argv[3] if len(sys.argv) > 3 else 'ideas')
    elif f: f(b)
    else: print(__doc__); sys.exit(2)
