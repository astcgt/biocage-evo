"""Stand-in for a role process, for the plumbing test of ops/r2_ideation.py (`python ops/r2_ideation.py selftest`). No language model.
It writes files of the right form so that the PROGRAM steps (tag cap, card stamps, compile at two heights, lot, audit lane, isolation check)
can be tested. Nothing it writes is an idea, a card or a design of the study.
usage (called by r2_ideation.agent when R2_AGENT_STUB is set): r2_agent_stub.py <role> <prompt file>     cwd = the role's folder
"""
import os, sys, json, re, glob, hashlib
import numpy as np

EVO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(EVO, 'ops'))
TAGS3 = ['wedge self-locking', 'conforming seat', 'elastic expansion preload']      # 8 ideas over 3 tags: the cap of 2 must cut


def event(name, inp): print(json.dumps(dict(type='assistant', message=dict(content=[dict(type='tool_use', name=name, input=inp)]))), flush=True)


def spec_for(seed, base, tag):
    """a random grammar draw that the compiler accepts at both heights"""
    import grammar_random as R, geom_compile as G
    rng = np.random.default_rng(seed)
    while True:
        s = R.draw(rng, base); s['name'] = 'stub'; s['mechanism'] = tag
        if all(G.compile_spec(dict(s, base_mesh=base.replace('d0.800', d)))[0]['built'] for d in ('d0.800', 'd0.500')): return s


role, pf = sys.argv[1], sys.argv[2]; prompt = open(pf).read(); cwd = os.getcwd()
if role == 'naive':
    cue = re.search(r'聯想）：(.*)', prompt).group(1).strip(); k = int(hashlib.sha256(cue.encode()).hexdigest(), 16) % 3 if 'crevice' not in cue else 0
    n = int(re.search(r'naive_I-(\d+)', cwd).group(1)); tag = TAGS3[(n - 1) % 3] if n <= 8 else 'curvature interlock'
    event('Write', dict(file_path=os.path.join(cwd, 'idea.json'), content='...'))
    json.dump(dict(analogy=cue, mechanism_one_sentence=f'stand-in text, mechanism: {tag}', description='stand-in', sketch='#+.', expected_weak_point='stand-in'), open('idea.json', 'w'))
elif role == 'tagger':
    event('Read', dict(file_path=os.path.join(cwd, 'text.txt'))); t = open('text.txt').read(); tag = next((x for x in TAGS3 + ['curvature interlock'] if x in t), 'new: none')
    event('Write', dict(file_path=os.path.join(cwd, 'tag.json'), content='...'))
    json.dump(dict(tag=tag, second_choice=None, confidence='high', quote=tag), open('tag.json', 'w'))
elif role == 'senior':
    out = re.search(r'Write your output to (\S+/senior\.json)', prompt).group(1); ids = re.findall(r'ideas/(I-\d\d)\.json', prompt)
    json.dump(dict(role='senior', cards=[dict(idea_id=i, hypothesis='stand-in', ablation_twin='the same design with the material rules removed', primary_readout='mu_req', predicted_direction='lower',
                                              refutation='stand-in', learnt_if_confirmed='-', learnt_if_refuted='-') for i in dict.fromkeys(ids)]), open(os.path.join(EVO, out), 'w'), indent=1)
elif role == 'mentor':
    base = re.search(r'base_mesh:? (\S+\.npz)', prompt).group(1); m = re.search(r'as (\S+/mentor/AU-01\.spec\.json)', prompt)
    if m: json.dump(spec_for(999, base, 'audit'), open(os.path.join(EVO, m.group(1)), 'w'), indent=1); sys.exit(0)
    B = os.path.join(EVO, re.search(r'Write your output to (\S+)/mentor\.json', prompt).group(1)); kept = json.load(open(os.path.join(B, 'cap.json')))['kept']; built, rej = [], []
    for i in kept:
        if i == kept[-1]: rej.append(dict(idea_id=i, rule='S4', evidence='stand-in rejection')); continue
        tag = json.load(open(os.path.join(B, 'tags', i + '.json')))['tag']; s = spec_for(int(i[2:]), base, tag); tw = dict(s, phi=[])
        json.dump(s, open(os.path.join(B, 'mentor', i + '.spec.json'), 'w'), indent=1); json.dump(tw, open(os.path.join(B, 'mentor', i + 't.spec.json'), 'w'), indent=1)
        built.append(dict(idea_id=i, spec_file=f'mentor/{i}.spec.json', twin_spec_file=f'mentor/{i}t.spec.json', repairs=[], mechanism_kept=tag))
    json.dump(dict(role='mentor', built=built, rejected=rej, grammar_requests=[]), open(os.path.join(B, 'mentor.json'), 'w'), indent=1)
