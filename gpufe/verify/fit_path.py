"""Where along the deck do gpufe and FEBio separate? (development read, no solve, no verdict)
History of the friction read-out's displacement, u = mean displacement of the logged cage nodes minus mean displacement
of the logged C4 endplate nodes (mm, from the undeformed mesh), over the whole deck for both codes: FEBio from the node
data files of the parent run (insertion and release) and of the window run, gpufe from the same files of its run folder.
Printed at the step ends and split into parts: seating (t 0 to 2), release (2 to 3), first rotation step (3 to 3.5),
window up to FEBio's evaluation time. The read-out of the verdict chain is the sum of all parts.
usage: python3 fit_path.py <gpufe run dir> <FEBio window dir> <tag>     -> results/gpufe_verify/v2/fit_path_<tag>.json"""
# preflight-env: /opt/tljh/user/bin/python3
import os, sys, glob, json, numpy as np
from prov import AL, OUT, save
if __name__ != '__main__': raise SystemExit(0)
def node_hist(f):
    """{time: mean displacement (3,)} of a FEBio-format node data file"""
    out = {}; t = None; acc = []
    def flush():
        if t is not None and acc: out[t] = np.array(acc, float)[:, 1:4].mean(0)
    with open(f) as h:
        for ln in h:
            if ln.startswith('*'):
                if ln.startswith('*Time'): flush(); t = float(ln.split('=')[1]); acc = []
                continue
            p = ln.split(',')
            if len(p) >= 4: acc.append([float(q) for q in p[:4]])
    flush(); return out
def rel(d):
    a, b = node_hist(os.path.join(d, 'cage_nodes.txt')), node_hist(os.path.join(d, 'C4_endplate_nodes.txt'))
    ts = sorted(set(a) & set(b)); return np.array(ts), np.array([a[t] - b[t] for t in ts])
def parent_of(wd):
    """the FEBio run whose restart file the window started from: same file, or a copy of the same size and time"""
    cd = os.path.dirname(os.path.abspath(wd)); s = os.stat(os.path.join(cd, 'case.dmp'))
    for f in glob.glob(os.path.join(AL, '*', os.path.basename(cd).split('_')[0] + '*', 'case.dmp')):
        q = os.stat(f); d = os.path.dirname(f)
        if ((q.st_dev, q.st_ino) == (s.st_dev, s.st_ino) or (q.st_size, int(q.st_mtime)) == (s.st_size, int(s.st_mtime))) and os.path.exists(os.path.join(d, 'cage_nodes.txt')): return d
    return None
run, wd, tag = sys.argv[1:4]
par = parent_of(wd); tg, ug = rel(run); tw, uw = rel(wd)
if par is None: raise SystemExit('no parent run with node data found for ' + wd)
tp, up = rel(par); tf = np.concatenate([tp[tp < tw[0] - 1e-9], tw]); uf = np.concatenate([up[tp < tw[0] - 1e-9], uw])
fr = os.path.join(OUT, f'fit_read_{tag}.json'); te = json.load(open(fr))['febio'].get('t_eval') if os.path.exists(fr) else None
marks = [1.0, 2.0, 2.01, 2.1, 2.5, 3.0, 3.5] + ([te] if te else []) + [min(tf[-1], tg[-1])]
at = lambda T, U, t: [float(np.interp(t, T, U[:, c])) for c in range(3)]
rows = [dict(t=t, febio=at(tf, uf, t), gpufe=at(tg, ug, t)) for t in marks if max(tf[0], tg[0]) - 1e-9 <= t <= min(tf[-1], tg[-1]) + 1e-9]
for r in rows: r['diff_post_mm'] = -(r['gpufe'][0] - r['febio'][0])
print(f'{tag}: posterior displacement of the cage against C4 (= -u_x, mm); FEBio parent {os.path.relpath(par, AL)} ({len(tp)} times), window {len(tw)} times; gpufe {len(tg)} times')
print('    t      FEBio    gpufe    diff')
for r in rows: print(f"  {r['t']:6.3f} {-r['febio'][0]:8.4f} {-r['gpufe'][0]:8.4f} {r['diff_post_mm']:+8.4f}" + ('   <- FEBio evaluation time' if te and abs(r['t'] - te) < 1e-12 else ''))
seg = lambda a, b: None if (b > min(tf[-1], tg[-1]) + 1e-9 or a < max(tf[0], tg[0]) - 1e-9) else dict(febio=-(at(tf, uf, b)[0] - at(tf, uf, a)[0]), gpufe=-(at(tg, ug, b)[0] - at(tg, ug, a)[0]))
parts = dict(seating_0_to_2=seg(0.0, 2.0), release_2_to_3=seg(2.0, 3.0), rotation_3_to_3p5=seg(3.0, 3.5), window_3p5_to_eval=seg(3.5, te) if te else None)
for k, v in parts.items():
    if v: v['diff'] = v['gpufe'] - v['febio']; print(f"  part {k:20s} FEBio {v['febio']:+.4f}  gpufe {v['gpufe']:+.4f}  diff {v['diff']:+.4f}")
save('fit_path_' + tag, dict(note='development read, no verdict; posterior = -u_x of mean(cage) - mean(C4 endplate), from the undeformed mesh', febio_parent=os.path.relpath(par, AL), t_eval_febio=te, rows=rows, parts=parts,
                             history=dict(febio=[[float(t)] + [float(x) for x in u] for t, u in zip(tf, uf)], gpufe=[[float(t)] + [float(x) for x in u] for t, u in zip(tg, ug)])))
