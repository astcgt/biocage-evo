"""Descriptive (no verdict): per plot state the e04 squeeze numbers (net push, total normal force, mu_squeeze) and the drive
moment of a gpufe window run next to the FEBio window, from t 3.5 on. Written after the registered read-out of the second V20
registration, to see where in the window a difference of mu_squeeze comes from.

usage: v20b_traj.py <FEBio window dir> <gpufe run dir> <tag>      -> v20b_traj_<tag>.json
"""
import os, sys, json, shutil
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
from prov import provenance, save, OUT
if __name__ != '__main__': raise SystemExit(0)                        # imported (load check): no run
ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, os.path.join(ROOT, 'methods')); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, 'common'))
import numpy as np, xml.etree.ElementTree as ET
import e04_dislocation as e4, e03_mu_req as e3, xplt
def traj(cd):
    root=ET.parse(os.path.join(cd,'case.feb')).getroot(); g=root.find('Geometry'); com,X=e4.rigid_com(root)
    blocks=[(eb.get('name'),np.array([[int(v) for v in e.text.split(',')] for e in eb])) for eb in g.findall('Elements')]
    dom={nm:i for i,(nm,_) in enumerate(blocks)}; conn=dict(blocks); ce=np.load(os.path.join(cd,'cage_elems.npz')); K=int(ce['K']); faces=[]; pos={}
    for b,lay in zip(ce['block'],ce['layer']):
        pos[b]=pos.get(b,-1)+1
        if 'biodisc' in b or lay not in (0,K-1): continue
        h=conn[b][pos[b]]; q=h[4:8] if lay==K-1 else h[0:4]; Pq=np.array([X[i] for i in q]); nrm=np.cross(Pq[2]-Pq[0],Pq[3]-Pq[1]); A=0.5*np.linalg.norm(nrm); nrm/=2*A
        sgn=1.0 if lay==K-1 else -1.0
        if nrm[2]*sgn<0: nrm=-nrm
        faces.append((dom[b],pos[b],'top' if lay==K-1 else 'bot',nrm,A,Pq.mean(0)))
    geo=e4.t19_geometry(blocks,X); pf=xplt.read(os.path.join(cd,'case.xplt'))
    c3=e4.read_log(os.path.join(cd,'C3pot.txt')); cn=e4.read_log(os.path.join(cd,'cage_nodes.txt')); c4=e4.read_log(os.path.join(cd,'C4_endplate_nodes.txt'))
    rows=dict((round(t,6),d) for t,d in e3.drive_rows(cd)); out=[]
    for s in pf['states']:
        t=float(s['time'])
        if t<3.5-1e-9: continue
        try: m=e4.metrics_at(s,faces,com,c3,cn,c4,geo)
        except Exception as ex: continue
        M=None
        for k,d in rows.items():
            if abs(k-t)<2e-6 and 1 in d: M=d[1][5]
        out.append(dict(t=t,M=M,mu=m['mu_squeeze'],N=m['N_total'],push=m['net_push_N']))
    return out
fe_dir, gp_run, tag = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), sys.argv[3]
tmp = os.path.join(OUT, 'runs', 'v20btraj_' + tag); shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
skip = ('case.xplt', 'C3pot.txt', 'cage_nodes.txt', 'C4_endplate_nodes.txt', 'drive.txt', 'push_reaction.txt', 'case.log')
for f in os.listdir(fe_dir):
    if f not in skip and not os.path.isdir(os.path.join(fe_dir, f)): os.symlink(os.path.join(fe_dir, f), os.path.join(tmp, f))
for f in ('case.xplt', 'C3pot.txt', 'cage_nodes.txt', 'C4_endplate_nodes.txt', 'drive.txt'): os.symlink(os.path.join(gp_run, f), os.path.join(tmp, f))
F = traj(fe_dir); G = traj(tmp); shutil.rmtree(tmp, ignore_errors=True)
for name, T in (('FEBio', F), ('gpufe', G)):
    print(name)
    for r in T: print('  t %.4f M %s mu %.5f N %.2f push %.3f' % (r['t'], '%.1f' % r['M'] if r['M'] is not None else None, r['mu'], r['N'], r['push']))
print(save('v20b_traj_' + tag, dict(prov=provenance(), febio=F, gpufe=G)))
