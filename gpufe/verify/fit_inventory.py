"""Inventory for the fit-for-purpose check of gpufe as a screen of the production friction read-out (no solve, FEBio side and
file names only; no gpufe result is read). For every design of results/method/fric/verdicts.json and each of its two windows:
the FEBio set and case directory behind the adopted read-out, whether the files a gpufe run needs are there, the adopted
read-out (posterior displacement at the evaluation point, mm), the verdict, FEBio's recorded wall time when its log states
one, and whether gpufe has touched the design before (its id appears in a file or folder name under results/gpufe_verify/,
in a registration or audit there, or in a program of gpufe/verify/). Touched designs can only be tuning designs.
usage: python3 fit_inventory.py            -> results/gpufe_verify/v2/fit_inventory.json"""
# preflight-env: /opt/tljh/user/bin/python3
import os, re, json, glob, collections
from prov import AL, OUT, save
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
V = {k: v for k, v in json.load(open(os.path.join(ROOT, 'results/method/fric/verdicts.json'))).items() if not k.startswith('_')}
touched = collections.Counter()
for dp, dn, fn in os.walk(os.path.join(ROOT, 'results/gpufe_verify')):
    for n in dn + fn:
        for m in set(re.findall(r'(?<![0-9a-zA-Z])p(\d{3})(?![0-9])', n)): touched['p' + m] += 1
for f in glob.glob(os.path.join(ROOT, 'results/gpufe_verify/v2/*.md')) + glob.glob(os.path.join(ROOT, 'gpufe/verify/*.py')) + glob.glob(os.path.join(ROOT, 'gpufe/verify/*.sh')):
    if os.path.abspath(f) == os.path.abspath(__file__): continue
    for m in set(re.findall(r'(?<![0-9a-zA-Z])p(\d{3})(?![0-9])', open(f, encoding='utf-8', errors='replace').read())): touched['p' + m] += 1
def wall(d):
    f = os.path.join(d, 'case.log')
    if not os.path.exists(f): return None
    with open(f, 'rb') as h:
        h.seek(max(0, os.path.getsize(f) - 6000)); t = h.read().decode('utf-8', 'replace')
    m = re.search(r'Total elapsed time[ .:]+(\d+):(\d+):(\d+)', t)
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3)) if m else None
rows = []
for p in sorted(V):
    for w in ('extension', 'flexion'):
        x = V[p]['windows'].get(w)
        if not x: rows.append(dict(design=p, window=w, present=False)); continue
        wd = os.path.join(AL, x['set'], x['case_dir'], 'w_' + w); par = os.path.join(AL, x['set'], x['case_dir'])
        ev = x.get('eval_point'); post = x.get('post_at_rom') if ev == 'ROM' else x.get('post_at_1p5Nm') if ev == '1.5Nm' else None
        rows.append(dict(design=p, window=w, present=True, set=x['set'], case_dir=x['case_dir'], usable=x.get('usable'), eval_point=ev, post_mm=post,
                         u_h_mm=(x.get('u_h_at_rom') if ev == 'ROM' else x.get('u_h_at_1p5Nm') if ev == '1.5Nm' else None), window_solver=x.get('window_solver'),
                         verdict=V[p]['verdict'], files={n: os.path.exists(os.path.join(wd, n)) for n in ('case.feb', 'case.xplt', 'C3pot.txt', 'drive.txt', 'case.log')},
                         febio_window_wall_s=wall(wd), febio_parent_wall_s=wall(par), touched=touched.get(p, 0)))
cnt = collections.Counter((r.get('set'), bool(r.get('touched'))) for r in rows if r['present'])
des = {p: dict(verdict=V[p]['verdict'], touched=touched.get(p, 0)) for p in sorted(V)}
save('fit_inventory', dict(note='FEBio side and file names only; no gpufe result read', n_designs=len(V), n_touched=sum(1 for d in des.values() if d['touched']),
     verdicts_untouched=dict(collections.Counter(d['verdict'] for d in des.values() if not d['touched'])), verdicts_touched=dict(collections.Counter(d['verdict'] for d in des.values() if d['touched'])),
     windows_by_set_and_touched={f'{k[0]} touched={k[1]}': v for k, v in sorted(cnt.items(), key=str)}, designs=des, rows=rows))
print(json.dumps(dict(n_designs=len(V), n_touched=sum(1 for d in des.values() if d['touched']), untouched=dict(collections.Counter(d['verdict'] for d in des.values() if not d['touched'])),
                      touched=dict(collections.Counter(d['verdict'] for d in des.values() if d['touched'])), by_set={f'{k[0]} touched={k[1]}': v for k, v in sorted(cnt.items(), key=str)}), indent=1))
