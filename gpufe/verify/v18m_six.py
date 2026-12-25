"""V18, moment-controlled part: the intact C3-C4 segment in one of six directions against the stored FEBio reference
run of the same input file (snapshot/reference/fsu_intact/<direction>/fsu.feb: prestrain t 0 to 1, pure moment of
1.5 N m on the C3 potting t 1 to 2; FEBio's rigid-body history in C3pot_rigid.txt).
What is compared, at FEBio's output times of the moment phase (gpufe history interpolated linearly in time):
  main-axis rotation of C3 (the registered read-out: end value, and the largest deviation along the curve as a fraction
  of FEBio's end value); the two coupled rotations and the three translations of C3 (report only); the facet contact
  force per side at the end against the value stored with the references (fsu_refined_vs_full.json, report only: FEBio
  uses augmented Lagrangian facets, gpufe plain penalty, and gpufe's number is the sum of the node force magnitudes of
  the first pass of each facet pair).
This is NOT the rotation-controlled check that the plan names for V18 (that one needs new FEBio reference runs); it is
the earlier criterion of gate 2 (end rotation within 5 %), now for all six directions with the present solver.
usage: CUDA_VISIBLE_DEVICES=n python3 v18m_six.py <direction> <tag> [increments=20] [solver option key=value ...]
       direction: flex_pos_y flex_neg_y lb_pos_x lb_neg_x ar_pos_z ar_neg_z     -> results/gpufe_verify/v2/v18m_<tag>_<direction>.json"""
# preflight-env: /opt/tljh/user/bin/python3
import os, sys, json, time, numpy as np
from prov import ROOT, provenance, save
import feb, model as mdl, newton
if __name__ != '__main__': raise SystemExit(0)
d, tag = sys.argv[1], sys.argv[2]; OPT = dict(verbose=False); inc = 20
for a in sys.argv[3:]:
    k, v = a.split('=', 1)
    if k == 'increments': inc = int(v)
    else: OPT[k] = json.loads(v)
AX = dict(x=0, y=1, z=2)[d[-1]]; LIM = 0.05
ref_dir = os.path.join(ROOT, 'snapshot/reference/fsu_intact', d); deck = os.path.join(ref_dir, 'fsu.feb')
ref = []; t = None
for line in open(os.path.join(ref_dir, 'C3pot_rigid.txt')):
    if line.startswith('*Time'): t = float(line.split('=')[1])
    elif line[:1].isdigit() and t is not None: ref.append([t] + [float(v) for v in line.split(',')[1:]])
ref = np.array(ref)                                                   # t, x y z, thx thy thz, Mx My Mz
side = json.load(open(os.path.join(ROOT, 'snapshot/reference/fsu_intact/fsu_refined_vs_full.json')))
fac_ref = next((v[f'facet_{d}_fsu_N'] for v in side.values() if f'facet_{d}_fsu_N' in v), None)
rep = dict(prov=provenance([deck], dict(OPT, increments=inc)), direction=d, increments=inc, limit=LIM, stop=None, verdict='no answer')
t0 = time.time(); hist = []
try:
    s = newton.NewtonSolver(mdl.build(feb.read(deck)), dict(OPT, increments_per_step=inc)); rep['setup_s'] = time.time() - t0
    s.run(on_increment=lambda sl, row: hist.append(row)); rep['stop'] = 'finished'
except Exception as ex: rep['stop'] = repr(ex)[:300]
rep['seconds'] = time.time() - t0; rep['t_end'] = hist[-1]['t'] if hist else None; rep['iters'] = [h['iters'] for h in hist]; rep['cuts'] = int(sum(h.get('cuts', 0) for h in hist))
if hist:
    rk = [k for k, v in hist[0]['rigid'].items() if v['name'] != 'Fixed' and np.abs(np.array(hist[-1]['rigid'][k]['th'])).max() > 0] or list(hist[0]['rigid'])
    k = rk[0]; tg = np.array([h['t'] for h in hist]); th = np.array([h['rigid'][k]['th'] for h in hist]); xx = np.array([h['rigid'][k]['x'] for h in hist])
    rep['body'] = hist[0]['rigid'][k]['name']
    mom = (ref[:, 0] >= 1.0) & (ref[:, 0] <= tg[-1] + 1e-9); rt = ref[mom, 0]
    gi = lambda col: np.interp(rt, tg, col)
    rep['curve'] = dict(t=rt.tolist(), febio_main=ref[mom, 4 + AX].tolist(), gpufe_main=gi(th[:, AX]).tolist())
    if rep['stop'] == 'finished' and abs(tg[-1] - ref[-1, 0]) < 1e-9:
        e_ref, e_g = float(ref[-1, 4 + AX]), float(th[-1, AX]); dev = np.abs(gi(th[:, AX]) - ref[mom, 4 + AX]) / abs(e_ref)
        rep.update(febio_end_rot_deg=float(np.degrees(e_ref)), gpufe_end_rot_deg=float(np.degrees(e_g)), end_rel_err=abs(e_g - e_ref) / abs(e_ref), max_curve_dev_of_end=float(dev.max()))
        oth = [a for a in range(3) if a != AX]
        rep['coupled_rot_deg'] = {'xyz'[a]: dict(febio=float(np.degrees(ref[-1, 4 + a])), gpufe=float(np.degrees(th[-1, a]))) for a in oth}
        rep['translation_mm'] = {'xyz'[a]: dict(febio=float(ref[-1, 1 + a] - ref[0, 1 + a]), gpufe=float(xx[-1, a] - xx[0, a])) for a in range(3)}
        fac = {}
        for p in s.passes:
            if p.kind == 'sliding' and p.name not in fac: fac[p.name] = float(p.force_t.norm(dim=-1).sum())
        rep['facet_force_N'] = dict(gpufe_first_pass=fac, febio_reference=fac_ref)
        rep['verdict'] = 'pass' if (rep['end_rel_err'] < LIM and rep['max_curve_dev_of_end'] < LIM) else 'fail'
p = save(f'v18m_{tag}_{d}', rep)
print(json.dumps({k: v for k, v in rep.items() if k not in ('curve', 'prov', 'iters')}), flush=True); print('saved', p)
