"""Production friction read-out of one window for both codes (no solve): the quantity that the friction verdict of the
platform reads (ops/fric_compare.py), computed for the FEBio window folder and for a gpufe run of the same deck
(v20_window.py with plot=1).
  posterior = minus the x component of (mean displacement of the logged cage nodes - mean displacement of the logged C4
  endplate nodes), mm; u_h = the horizontal size of that vector.
  Evaluation point, the rule of the verdict chain: the state of the target moment 1.5 N m when the window reaches it
  (methods/e04_dislocation.py, interpolated bracket); else the state where the C3 rotation reaches the rotation of the
  intact segment (flexion 0.1009 rad, extension 0.1286 rad; linear between the valid logged states); else none.
  Class of the window: fail when u_h > 1.0 or posterior > 0.55; grey when 0.45 <= posterior <= 0.55; else pass.
The intact-rotation part is a copy of at_intact_rom() of ops/fric_compare.py (that file runs the whole verdict chain when
it is imported). The copy is checked here on the FEBio folder: when results/method/fric/verdicts.json adopted this very
window folder, the FEBio numbers of this program must equal the stored ones (report key febio_equals_stored).
Each code is read at its OWN evaluation point (a predictor has no FEBio time to borrow); the report also gives the
difference at FEBio's evaluation time when the gpufe run reaches it.
usage: python3 fit_read.py <gpufe run dir> <FEBio window dir> <tag>        -> results/gpufe_verify/v2/fit_read_<tag>.json"""
# preflight-env: /opt/tljh/user/bin/python3
import os, sys, json, math, shutil, numpy as np
from prov import OUT, ROOT, provenance, save
if __name__ != '__main__': raise SystemExit(0)
sys.path[:0] = [os.path.join(ROOT, 'common'), os.path.join(ROOT, 'methods')]
import e03_mu_req as e3, e04_dislocation as e4
INTACT = dict(flexion=0.1009, extension=0.1286, LB_right=0.0713, LB_left=0.0717, AR_left=0.0905, AR_right=0.0907)   # ops/fric_compare.py
LIM_ANY, GREY_LO, GREY_HI = 1.0, 0.45, 0.55
rund, cd, tag = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), sys.argv[3]
wn = os.path.basename(cd)[2:]


def history(d):
    sch = json.load(open(os.path.join(d, 'physio_schedule.json')))
    br = e3.target_bracket(d, sch)[wn]; c3 = e4.read_log(os.path.join(d, 'C3pot.txt')); cn = e4.read_log(os.path.join(d, 'cage_nodes.txt')); c4 = e4.read_log(os.path.join(d, 'C4_endplate_nodes.txt'))
    pts = []
    for t in br['valid_times']:
        th = float(np.linalg.norm(e4.nearest(c3, t)[0][2][3:6])); u = np.array(list(e4.nearest(cn, t)[0].values())).mean(0) - np.array(list(e4.nearest(c4, t)[0].values())).mean(0)
        pts.append((th, t, float(np.hypot(u[0], u[1])), float(-u[0])))
    return pts


def at_intact_rom(pts):
    R0 = INTACT[wn]; k = next((i for i, p in enumerate(pts) if p[0] >= R0), None)
    if k is None: return dict(rom_reached=False, rot_max_deg=float(np.degrees(pts[-1][0])) if pts else None, u_h_at_rom=pts[-1][2] if pts else None, post_at_rom=pts[-1][3] if pts else None)
    a, b = (pts[k - 1], pts[k]) if k > 0 else (pts[k], pts[k]); fr = (R0 - a[0]) / (b[0] - a[0]) if b[0] > a[0] else 0
    return dict(rom_reached=True, rot_max_deg=float(np.degrees(pts[-1][0])), t_rom=a[1] + fr * (b[1] - a[1]), u_h_at_rom=a[2] + fr * (b[2] - a[2]), post_at_rom=a[3] + fr * (b[3] - a[3]))


def read(d):
    w = e4.main(d)['windows'][wn]
    if not isinstance(w, dict): return dict(note=str(w), eval_point=None, post_mm=None, u_h_mm=None, cls='open')
    u = w['cage_translation_tied_mm']; pts = history(d); r = at_intact_rom(pts)
    r.update(target_reached=bool(w['target_reached']), M_at_target=w['M_at_target'], t_e04=w['t'], u_h_at_1p5Nm=math.hypot(u[0], u[1]), post_at_1p5Nm=-u[0],
             n_valid=len(pts), window_check=w.get('window_check'))
    ev = '1.5Nm' if r['target_reached'] else ('ROM' if r['rom_reached'] else None)
    uh, post = (r['u_h_at_1p5Nm'], r['post_at_1p5Nm']) if ev == '1.5Nm' else ((r['u_h_at_rom'], r['post_at_rom']) if ev == 'ROM' else (None, None))
    cls = 'open' if ev is None else 'fail' if (uh > LIM_ANY or post > GREY_HI) else 'grey' if GREY_LO <= post <= GREY_HI else 'pass'
    r.update(eval_point=ev, post_mm=post, u_h_mm=uh, cls=cls, t_eval=(w['t'] if ev == '1.5Nm' else r.get('t_rom')), history=[[round(x, 9) for x in p] for p in pts])
    return r


gp = os.path.join(OUT, 'runs', 'fitread_' + tag); shutil.rmtree(gp, ignore_errors=True); os.makedirs(gp)
OWN = ('case.xplt', 'C3pot.txt', 'cage_nodes.txt', 'C4_endplate_nodes.txt', 'drive.txt', 'push_reaction.txt', 'case.log')
for f in os.listdir(cd):
    if f not in OWN and not os.path.isdir(os.path.join(cd, f)): os.symlink(os.path.join(cd, f), os.path.join(gp, f))
for f in ('case.xplt', 'C3pot.txt', 'cage_nodes.txt', 'C4_endplate_nodes.txt', 'drive.txt'):
    if os.path.exists(os.path.join(rund, f)): os.symlink(os.path.join(rund, f), os.path.join(gp, f))
rep = dict(prov=provenance(), run_dir=os.path.relpath(rund, OUT), case=os.path.relpath(cd, os.path.dirname(ROOT)), window=wn, design=os.path.basename(os.path.dirname(cd))[:4])
rep['febio'] = fe = read(cd)
try: rep['gpufe'] = gf = read(gp)
except Exception as ex: rep['gpufe'] = gf = dict(error=repr(ex)[:300], eval_point=None, post_mm=None, u_h_mm=None, cls='open')
shutil.rmtree(gp, ignore_errors=True)
V = json.load(open(os.path.join(ROOT, 'results/method/fric/verdicts.json'))).get(rep['design'], {}).get('windows', {}).get(wn)
if V and os.path.join(V['set'], V['case_dir'], 'w_' + wn) == os.path.relpath(cd, os.path.join(os.path.dirname(ROOT), 'biocage_simulation_test_oct2026/human_study/al_v2')):
    st = V.get('post_at_1p5Nm') if V.get('eval_point') == '1.5Nm' else V.get('post_at_rom')
    rep['stored'] = dict(eval_point=V.get('eval_point'), post_mm=st, design_verdict=json.load(open(os.path.join(ROOT, 'results/method/fric/verdicts.json')))[rep['design']]['verdict'])
    rep['febio_equals_stored'] = bool(fe['eval_point'] == V.get('eval_point') and st is not None and fe['post_mm'] is not None and abs(fe['post_mm'] - st) < 1e-9)
else: rep['stored'] = None; rep['febio_equals_stored'] = None
if fe.get('post_mm') is not None and gf.get('post_mm') is not None:
    rep['diff_post_mm'] = gf['post_mm'] - fe['post_mm']; rep['diff_u_h_mm'] = gf['u_h_mm'] - fe['u_h_mm']; rep['same_eval_point'] = gf['eval_point'] == fe['eval_point']; rep['same_class'] = gf['cls'] == fe['cls']
    h = gf.get('history') or []
    if h and fe.get('t_eval') is not None and h[0][1] <= fe['t_eval'] <= h[-1][1]:
        rep['diff_post_at_febio_time_mm'] = float(np.interp(fe['t_eval'], [p[1] for p in h], [p[3] for p in h])) - fe['post_mm']
wr = os.path.join(OUT, 'v20_window_' + os.path.basename(rund) + '.json')
if os.path.exists(wr):
    q = json.load(open(wr)); rep['gpufe_run'] = dict(stop=q.get('stop'), t_end=q.get('t_end'), total_wall_s=q.get('total_wall_s'), counts=q.get('counts'), resumed_from=q.get('resumed_from'))
rs = os.path.join(os.path.dirname(cd), 'resources' + ('' if wn == 'extension' else '_' + wn) + '.json')
if os.path.exists(rs):
    q = json.load(open(rs)); rep['febio_window_resources'] = {k: q.get(k) for k in ('wall_s', 'cores', 'core_h', 'gpu_h', 'exit', 'normal')}
show = lambda r: {k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items() if k in ('eval_point', 'post_mm', 'u_h_mm', 'cls', 't_eval', 'rot_max_deg', 'target_reached', 'rom_reached', 'error', 'note')}
print(json.dumps(dict(design=rep['design'], window=wn, febio=show(fe), gpufe=show(gf), febio_equals_stored=rep['febio_equals_stored'], diff_post_mm=rep.get('diff_post_mm'),
                      diff_post_at_febio_time_mm=rep.get('diff_post_at_febio_time_mm'), same_class=rep.get('same_class'), gpufe_wall_s=(rep.get('gpufe_run') or {}).get('total_wall_s'),
                      febio_window=rep.get('febio_window_resources')), indent=1)); print(save('fit_read_' + tag, rep))
