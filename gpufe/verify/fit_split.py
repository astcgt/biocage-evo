"""Split of the designs of the friction verdict for the registered screen check (no solve, no verdict; FEBio side only).
tuning  = designs that any gpufe verification record names (fit_inventory.json, key 'touched' > 0): never a test design.
The other designs are sorted by id inside each FEBio verdict class (pass, grey, fail, open); position i of a class is
  sealed when i % 3 == 2 (kept untouched for a later check: no gpufe run of these designs),
  test   otherwise (the designs of results/gpufe_verify/v2/GPUFE_SCREEN_PREREGISTRATION.md).
usage: python3 fit_split.py     -> results/gpufe_verify/v2/fit_split.json   (refuses to overwrite an existing file)"""
# preflight-env: /opt/tljh/user/bin/python3
import os, json, collections
from prov import AL, OUT, save
if __name__ != '__main__': raise SystemExit(0)
if os.path.exists(os.path.join(OUT, 'fit_split.json')): raise SystemExit('fit_split.json exists: the split is made once')
inv = json.load(open(os.path.join(OUT, 'fit_inventory.json'))); D = collections.defaultdict(dict)
for r in inv['rows']:
    D[r['design']][r['window']] = r
des = {}
for p, w in sorted(D.items()):
    e, f = w.get('extension', {}), w.get('flexion', {}); any_ = e if e.get('present') else f
    des[p] = dict(verdict=any_['verdict'], touched=any_['touched'],
                  windows={k: (dict(set=x['set'], case_dir=x['case_dir'], deck=os.path.join(x['set'], x['case_dir'], 'w_' + k, 'case.feb'), eval_point=x['eval_point'], post_mm=x['post_mm'], u_h_mm=x['u_h_mm'])
                               if x.get('present') else None) for k, x in (('extension', e), ('flexion', f))})
groups = dict(tuning=[], test=[], sealed=[])
for v in ('pass', 'grey', 'fail', 'open'):
    un = [p for p in sorted(des) if des[p]['verdict'] == v and not des[p]['touched']]
    for i, p in enumerate(un): groups['sealed' if i % 3 == 2 else 'test'].append(p)
groups['tuning'] = [p for p in sorted(des) if des[p]['touched']]
for k in groups: groups[k].sort()
cnt = {k: dict(collections.Counter(des[p]['verdict'] for p in v)) for k, v in groups.items()}
print(json.dumps(cnt)); print('test', groups['test']); print('sealed', groups['sealed'])
save('fit_split', dict(note='made once, before the registration of the screen check; FEBio side only', rule='untouched designs sorted by id inside each FEBio verdict class; position i sealed when i % 3 == 2', counts=cnt, groups=groups, designs=des))
