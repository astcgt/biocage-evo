"""Stand-in for a role process, for the plumbing test of ops/r2_kind_paths.py (`python ops/r2_kind_paths.py selftest`). No language model.
It writes files of the right form for the three ideation paths and for the tagger. Nothing it writes is an idea of the study.
usage (called by r2_ideation.agent when R2_AGENT_STUB names this file): r2_kind_paths_stub.py <role> <prompt file>     cwd = the role's folder
"""
import os, sys, json, re

TAGS3 = ['wedge self-locking', 'conforming seat', 'elastic expansion preload']


def event(name, inp): print(json.dumps(dict(type='assistant', message=dict(content=[dict(type='tool_use', name=name, input=inp)]))), flush=True)


role, pf = sys.argv[1], sys.argv[2]; prompt = open(pf).read(); cwd = os.getcwd()
if role == 'naive':
    cue = re.search(r'聯想）：(.*)', prompt).group(1).strip(); n = int(re.search(r'naive_I-(\d+)', cwd).group(1))
    idea = dict(analogy=cue, mechanism_one_sentence=f'stand-in text, mechanism: {TAGS3[(n - 1) % 3]}', description='stand-in', sketch='#+.', expected_weak_point='stand-in')
    if 'since_why_not' in prompt: idea['since_why_not'] = '既然甲，為何不大膽試試乙？'
    if 'world_model.json' in prompt:
        event('Read', dict(file_path=os.path.join(cwd, 'results.txt'))); event('Read', dict(file_path=os.path.join(cwd, 'world_model.json')))
        ids = [l.split()[0] for l in open('results.txt') if l.strip()]; W = json.load(open('world_model.json')); k = len(W['concepts']) + 1
        W['concepts'].append(dict(id=f'C{k}', concept='stand-in concept', based_on=ids[:1], status='guess', unknown='stand-in')); W['changes'] = f'added C{k}'
        json.dump(W, open('world_model.json', 'w')); idea['from_concept'] = 'C1'
        json.dump(dict(concept='C1', hypothesis='stand-in', two_versions='stand-in', predicted='stand-in', refuted_if='stand-in'), open('experiment.json', 'w'))
    event('Write', dict(file_path=os.path.join(cwd, 'idea.json'), content='...')); json.dump(idea, open('idea.json', 'w'), ensure_ascii=False)
elif role == 'tagger':
    event('Read', dict(file_path=os.path.join(cwd, 'text.txt'))); t = open('text.txt').read(); tag = next((x for x in TAGS3 if x in t), 'new: none')
    event('Write', dict(file_path=os.path.join(cwd, 'tag.json'), content='...')); json.dump(dict(tag=tag, second_choice=None, confidence='high', quote=tag), open('tag.json', 'w'))
