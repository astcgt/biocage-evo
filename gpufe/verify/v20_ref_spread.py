"""How well a FEBio window resolves its own read-out: state-to-state spread of the verdict number near the read-out time.

FEBio only (no gpufe solve): the per-state value of e04 mu_squeeze (methods/e04_dislocation.metrics_at) over the plot states
of one window directory, and the spread J between the two plot states that the read-out uses:

  window that reaches its target moment : the two states that bracket the target (e04 interpolates between them)
  window that does not reach it         : the last two plot states (e04 reads the last one)

  J = |mu_squeeze(state b) - mu_squeeze(state a)| / |mu_squeeze(read-out)| , read-out = the linear interpolation at the
      target moment (reached) or state b (not reached)

A reference whose own two read-out states differ by more than the comparison tolerance cannot test that tolerance: the
registration of plan item V20 uses J as its reference-validity rule.

usage: v20_ref_spread.py <window directory> <tag>      (the target moment comes from physio_schedule.json of the directory)
"""
import os, sys, json, time, numpy as np, xml.etree.ElementTree as ET
HERE = os.path.dirname(os.path.abspath(__file__)); EVO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, os.path.join(EVO, 'methods')); sys.path.insert(0, os.path.join(EVO, 'common'))
from prov import provenance, save
import e04_dislocation as e4, e03_mu_req as e3, xplt
if __name__ != '__main__': raise SystemExit(0)                        # imported (load check): no run
cd, tag = sys.argv[1], sys.argv[2]; t0 = time.time()
root = ET.parse(os.path.join(cd, 'case.feb')).getroot(); g = root.find('Geometry'); com, X = e4.rigid_com(root)
blocks = [(eb.get('name'), np.array([[int(v) for v in e.text.split(',')] for e in eb])) for eb in g.findall('Elements')]
dom = {nm: i for i, (nm, _) in enumerate(blocks)}; conn = dict(blocks); ce = np.load(os.path.join(cd, 'cage_elems.npz')); K = int(ce['K']); faces, pos = [], {}
for b, lay in zip(ce['block'], ce['layer']):                          # the cage faces, as methods/e04_dislocation builds them
    pos[b] = pos.get(b, -1) + 1
    if 'biodisc' in b or lay not in (0, K - 1): continue
    h = conn[b][pos[b]]; q = h[4:8] if lay == K - 1 else h[0:4]
    Pq = np.array([X[i] for i in q]); nrm = np.cross(Pq[2] - Pq[0], Pq[3] - Pq[1]); A = 0.5 * np.linalg.norm(nrm); nrm /= 2 * A
    if nrm[2] * (1.0 if lay == K - 1 else -1.0) < 0: nrm = -nrm
    faces.append((dom[b], pos[b], 'top' if lay == K - 1 else 'bot', nrm, A, Pq.mean(0)))
geo = e4.t19_geometry(blocks, X)
st = xplt.read(os.path.join(cd, 'case.xplt'))['states']; c3 = e4.read_log(cd + '/C3pot.txt'); cn = e4.read_log(cd + '/cage_nodes.txt'); c4 = e4.read_log(cd + '/C4_endplate_nodes.txt')
drive = {round(t, 6): d[1][5] for t, d in e3.drive_rows(cd)}        # joint moment about y at each logged time
sched = json.load(open(os.path.join(cd, 'physio_schedule.json'))) if os.path.exists(os.path.join(cd, 'physio_schedule.json')) else {}
step = root.findall('Step')[-1].get('name'); t_win = sum(int(s.find('Control/time_steps').text) * float(s.find('Control/step_size').text) for s in root.findall('Step')[:-1])
rows = []
for s in st:
    if s['time'] < t_win - 1e-9: continue
    m = e4.metrics_at(s, faces, com, c3, cn, c4, geo); rows.append(dict(t=float(s['time']), M=float(drive.get(round(s['time'], 6), float('nan'))), mu_squeeze=float(m['mu_squeeze']), N_total=float(m['N_total'])))
target = float(sched['target_moment_Nmm']) if 'target_moment_Nmm' in sched else None          # the window reaches its target when |M| crosses it
rep = dict(prov=provenance([os.path.join(cd, 'case.feb')]), window_dir=os.path.relpath(os.path.abspath(cd), os.path.dirname(EVO)), step=step, t_window_start=t_win, states=rows, target_moment=target)
ia = None
if target is not None:
    for i in range(1, len(rows)):
        if (abs(rows[i - 1]['M']) - target) * (abs(rows[i]['M']) - target) <= 0 and rows[i]['M'] != rows[i - 1]['M']: ia = i - 1; break
if ia is not None:
    a, b = rows[ia], rows[ia + 1]; w = (target - abs(a['M'])) / (abs(b['M']) - abs(a['M'])); ro = a['mu_squeeze'] + w * (b['mu_squeeze'] - a['mu_squeeze']); reached = True
else:
    a, b = rows[-2], rows[-1]; ro = b['mu_squeeze']; reached = False
rep.update(reached=reached, state_a=a, state_b=b, mu_squeeze_readout=ro, J=abs(b['mu_squeeze'] - a['mu_squeeze']) / abs(ro) if ro else None, wall_s=time.time() - t0)
save(f'v20_ref_spread_{tag}', rep)
print(f"{tag}: reached {reached} t_a {a['t']:.4f} t_b {b['t']:.4f} mu_a {a['mu_squeeze']:.5f} mu_b {b['mu_squeeze']:.5f} read-out {ro:.5f} J {rep['J']:.4f}", flush=True)
