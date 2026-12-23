"""FEBio side of the cost of one design in the friction verdict (no solve, no verdict): the wall time FEBio's own logs
state for the parent run (insertion and release: the run that wrote the restart file the adopted windows start from)
and for the two adopted window runs. The parent is found by the file identity of case.dmp (a window set holds a hard
link of the parent's restart file, or a copy of the same size and time when the set lies on another disk). Unit of the comparison with gpufe: one design, both windows, everything a code
needs, in wall seconds (runs one after the other) and in core hours (threads times wall).
usage: python3 fit_cost.py     -> results/gpufe_verify/v2/fit_cost.json"""
# preflight-env: /opt/tljh/user/bin/python3
import os, re, glob, json, collections, numpy as np
from prov import AL, OUT, save
if __name__ != '__main__': raise SystemExit(0)
def elapsed(d):
    """(seconds of 'Total elapsed time', ended normally, last time of the log) of the FEBio log in folder d"""
    f = os.path.join(d, 'case.log')
    if not os.path.exists(f): return None, None
    with open(f, 'rb') as h:
        h.seek(max(0, os.path.getsize(f) - 6000)); t = h.read().decode('utf-8', 'replace')
    m = re.search(r'Total elapsed time[ .]*:\s*[\d:]+\s*\(([\d.]+) sec\)', t)
    return (float(m.group(1)) if m else None), ('N O R M A L   T E R M I N A T I O N' in t)
def threads(d, name='launch.json'):
    for f, g in ((name, lambda j: j['env']['OMP_NUM_THREADS']), ('resources.json', lambda j: j['cores'])):
        try: return int(g(json.load(open(os.path.join(d, f)))))
        except Exception: pass
    return None
by_inode = collections.defaultdict(list)
for f in glob.glob(os.path.join(AL, '*', '*', 'case.dmp')):
    s = os.stat(f); by_inode[(s.st_dev, s.st_ino)].append(os.path.dirname(f)); by_inode[('copy', s.st_size, int(s.st_mtime))].append(os.path.dirname(f))
inv = json.load(open(os.path.join(OUT, 'fit_inventory.json'))); des = collections.defaultdict(dict)
for r in inv['rows']:
    if not r.get('present'): continue
    cd = os.path.join(AL, r['set'], r['case_dir']); wd = os.path.join(cd, 'w_' + r['window']); w, ok = elapsed(wd)
    dmp = os.path.join(cd, 'case.dmp'); par = None
    if os.path.exists(dmp):
        s = os.stat(dmp)
        for c in by_inode[(s.st_dev, s.st_ino)] + by_inode[('copy', s.st_size, int(s.st_mtime))]:      # the parent is the folder whose own log is a whole run that ended normally (same file, or a copy of the same size and time on another disk)
            pw, pok = elapsed(c)
            if pw is not None and pok: par = dict(dir=os.path.relpath(c, AL), wall_s=pw, threads=threads(c)); break
    des[r['design']][r['window']] = dict(set=r['set'], wall_s=w, normal=ok, threads=threads(cd, 'launch.json' if r['window'] == 'extension' else 'launch_flexion.json') or threads(cd), parent=par)
    des[r['design']]['verdict'] = r['verdict']; des[r['design']]['touched'] = r['touched']
rows = []
for p in sorted(des):
    d = des[p]; e, f = d.get('extension'), d.get('flexion'); pars = {x['parent']['dir']: x['parent'] for x in (e, f) if x and x.get('parent')}
    full = bool(e and f and e['wall_s'] and f['wall_s'] and pars)
    wall = None if not full else sum(v['wall_s'] for v in pars.values()) + e['wall_s'] + f['wall_s']
    ch = None if not full or not all(v['threads'] for v in pars.values()) or not (e['threads'] and f['threads']) else (sum(v['wall_s'] * v['threads'] for v in pars.values()) + e['wall_s'] * e['threads'] + f['wall_s'] * f['threads']) / 3600
    rows.append(dict(design=p, verdict=d['verdict'], touched=d['touched'], ext_wall_s=e and e['wall_s'], fle_wall_s=f and f['wall_s'], parents=list(pars.values()), n_parents=len(pars), febio_design_wall_s=wall, febio_design_core_h=ch,
                     ext_set=e and e['set'], fle_set=f and f['set']))
q = lambda v: dict(n=len(v), min=float(np.min(v)), q25=float(np.percentile(v, 25)), median=float(np.median(v)), q75=float(np.percentile(v, 75)), max=float(np.max(v))) if len(v) else None
summ = dict(designs=len(rows), with_all_three_parts=sum(1 for r in rows if r['febio_design_wall_s']), two_parents=sum(1 for r in rows if r['n_parents'] > 1), no_parent_found=[r['design'] for r in rows if not r['n_parents']],
            parent_wall_s=q([v['wall_s'] for r in rows for v in r['parents']]), ext_wall_s=q([r['ext_wall_s'] for r in rows if r['ext_wall_s']]), fle_wall_s=q([r['fle_wall_s'] for r in rows if r['fle_wall_s']]),
            design_wall_s=q([r['febio_design_wall_s'] for r in rows if r['febio_design_wall_s']]), design_core_h=q([r['febio_design_core_h'] for r in rows if r['febio_design_core_h']]))
print(json.dumps(summ, indent=1))
save('fit_cost', dict(note='FEBio side only, from FEBio logs; every FEBio run here used the GPU direct solver as well as its threads; no solve, no verdict', summary=summ, rows=rows))
