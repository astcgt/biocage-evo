"""Plan item V20, check of the FEBio reference: does a FEBio restart keep a tied-elastic contact that was formed at
'init_time'? (FEBio only, CPU, a few seconds; no gpufe.)

Why: the tied load windows of the platform are FEBio restarts from the checkpoint at the end of the preload. The tie
of the cage faces is formed at init_time (BIOCAGE patch of FETiedElasticInterface). The flag that says 'the tie is
formed' (m_binit) is written to the memory copy that a retried increment uses, but not to the restart file. If the flag
is lost, the first contact update after the restart forms the tie again in the loaded configuration: the stretch of
the penalty springs is forgotten, the interface force starts from zero and is built up again by a second stretch.

Model: two 2 x 2 x 1 mm elastic blocks, one on the other, separate nodes at the common face, tied-elastic contact with
a pure penalty (laugon 0, auto_penalty 0) and init_time 0.5. The bottom is fixed; the top face is pushed down 0.1 mm
between t 0.5 and t 1 and then held. Step 1 is t 0 - 1, step 2 (t 1 - 2) only holds.
  continuous: both steps in one run.            restart: step 1 with a checkpoint (-dump=2), step 2 by 'febio4 -r'.
Read at t 1 and t 2: the overlap of the two faces (mean uz of the lower face - mean uz of the upper face) and the sum of
the reaction force on the top face. Nothing is loaded in step 2, so both must stay as they are at t 1.
Second part: the continuous deck in gpufe, with the fixed penalty and with auto_penalty 1 (penalty 10, as the cage
ties of the study): the overlap (the stretch of the tie) must equal FEBio's within 1e-3.
Expected if the tie is formed again: the overlap about doubles and the force drops (linear estimate from the run itself:
the blocks' stiffness k and the tie stretch g at t 1 give the new force f' = (d - g) / (1 / k + g / f)); the report gives
the measured and the estimated ratios. 'tie_formed_again_at_restart' = the measured overlap ratio is within 0.01 of the
estimate while the continuous run keeps the overlap.
usage: CUDA_VISIBLE_DEVICES=n python v20_febio_restart_tie.py
"""
import os, sys, json, shutil, subprocess, numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if __name__ != '__main__': raise SystemExit(0)                        # imported (load check): no run
from gate1_patch import FEBIO, MKL, read_log
from paths import RESULTS

OUT = os.path.join(RESULTS, 'gpufe_verify/v2'); RUNS = os.path.join(OUT, 'runs', 'v20_febio_restart_tie'); EPS = 1000.0
CTL = '<max_refs>25</max_refs><max_ups>0</max_ups><dtol>1e-7</dtol><etol>1e-9</etol><rtol>0</rtol><lstol>0.9</lstol><analysis type="static"/>'
STEP = lambda name: f'<Step name="{name}"><Control><time_steps>10</time_steps><step_size>0.1</step_size>{CTL}</Control></Step>'


def block(z0, off):
    g = np.linspace(0, 2, 3); X = np.array([[x, y, z0 + z] for z in (0.0, 1.0) for y in g for x in g]); n = lambda i, j, k: off + k * 9 + j * 3 + i
    H = [[n(i, j, 0), n(i + 1, j, 0), n(i + 1, j + 1, 0), n(i, j + 1, 0), n(i, j, 1), n(i + 1, j, 1), n(i + 1, j + 1, 1), n(i, j + 1, 1)] for j in range(2) for i in range(2)]
    return X, np.array(H)


X1, H1 = block(0.0, 0); X2, H2 = block(1.0, 18); X = np.vstack([X1, X2])
low_top = [h[4:8].tolist() for h in H1]; up_bot = [h[[0, 3, 2, 1]].tolist() for h in H2]          # outward normals (+z, -z)
bottom = np.where(X[:18, 2] < 1e-9)[0]; top = 18 + np.where(X[18:, 2] > 2 - 1e-9)[0]
f_low = np.unique(np.array(low_top)); f_up = np.unique(np.array(up_bot))


def deck(path, steps, penalty=EPS, auto=0, nu=0.3):
    L = ['<?xml version="1.0" encoding="ISO-8859-1"?>', '<febio_spec version="2.5">', '<Module type="solid"/>',
         '<Material>' + ''.join(f'<material id="{i}" name="m{i}" type="neo-Hookean"><density>1</density><E>100</E><v>{nu}</v></material>' for i in (1, 2)) + '</Material>',
         '<Geometry><Nodes>'] + [f'<node id="{i + 1}">{x[0]:.12g},{x[1]:.12g},{x[2]:.12g}</node>' for i, x in enumerate(X)] + ['</Nodes>']
    for nm, mat, H, o in (('low', 1, H1, 0), ('up', 2, H2, 4)):
        L += [f'<Elements type="hex8" mat="{mat}" name="{nm}">'] + [f'<elem id="{o + i + 1}">' + ','.join(str(v + 1) for v in e) + '</elem>' for i, e in enumerate(H)] + ['</Elements>']
    for nm, ids in (('bottom', bottom), ('top', top)): L.append(f'<NodeSet name="{nm}">' + ''.join(f'<node id="{i + 1}"/>' for i in ids) + '</NodeSet>')
    for nm, F in (('s_low', low_top), ('s_up', up_bot)):
        L.append(f'<Surface name="{nm}">' + ''.join(f'<quad4 id="{i + 1}">' + ','.join(str(v + 1) for v in q) + '</quad4>' for i, q in enumerate(F)) + '</Surface>')
    L += ['<SurfacePair name="tie"><master surface="s_low"/><slave surface="s_up"/></SurfacePair>', '</Geometry>',
          '<Boundary><fix bc="x,y,z" node_set="bottom"/><fix bc="x,y" node_set="top"/><prescribe bc="z" node_set="top"><scale lc="1">-0.1</scale><relative>0</relative></prescribe></Boundary>',
          f'<Contact><contact type="tied-elastic" name="tie" surface_pair="tie"><laugon>0</laugon><penalty>{penalty}</penalty><auto_penalty>{auto}</auto_penalty><two_pass>0</two_pass>'
          '<search_tol>0.01</search_tol><search_radius>1.0</search_radius><symmetric_stiffness>0</symmetric_stiffness><knmult>1</knmult><init_time>0.5</init_time></contact></Contact>',
          '<LoadData><loadcurve id="1" type="linear"><point>0,0</point><point>0.5,0</point><point>1,1</point><point>2,1</point></loadcurve></LoadData>',
          '<Output><logfile><node_data data="ux;uy;uz" file="u.txt" delim=",">' + ','.join(str(i + 1) for i in range(len(X))) + '</node_data>'
          '<node_data data="Rx;Ry;Rz" file="react.txt" delim=",">' + ','.join(str(i + 1) for i in top) + '</node_data></logfile></Output>']
    L += [STEP(s) for s in steps] + ['</febio_spec>']
    open(path, 'w').write('\n'.join(L))


def febio(cwd, args):
    subprocess.run([FEBIO] + args + ['-silent'], cwd=cwd, capture_output=True, env=dict(os.environ, LD_LIBRARY_PATH=MKL, OMP_NUM_THREADS='1'))
    return 'N O R M A L   T E R M I N A T I O N' in open(os.path.join(cwd, 'case.log')).read()


def read(d):
    U = read_log(os.path.join(d, 'u.txt')); R = read_log(os.path.join(d, 'react.txt'))
    return {t: dict(overlap_mm=float(U[t][f_low, 2].mean() - U[t][f_up, 2].mean()), top_force_N=float(R[t][:, 2].sum())) for t in U if t in R}


shutil.rmtree(RUNS, ignore_errors=True); c = os.path.join(RUNS, 'continuous'); r = os.path.join(RUNS, 'restart'); w = os.path.join(r, 'w')
for d in (c, w): os.makedirs(d)
deck(os.path.join(c, 'case.feb'), ('load', 'hold')); ok_c = febio(c, ['-i', 'case.feb'])
deck(os.path.join(r, 'case.feb'), ('load',)); ok_r1 = febio(r, ['-i', 'case.feb', '-dump=2'])
open(os.path.join(w, 'restart.feb'), 'w').write("<?xml version='1.0' encoding='ISO-8859-1'?>\n<febio_restart version=\"2.0\"><Archive>../case.dmp</Archive>" + STEP('hold') + '</febio_restart>')
shutil.copy(os.path.join(r, 'case.xplt'), w)                           # the restart reopens the plot file named in the archive (as the platform does)
subprocess.run([FEBIO, '-r', 'restart.feb', '-o', 'case.log', '-silent'], cwd=w, capture_output=True, env=dict(os.environ, LD_LIBRARY_PATH=MKL, OMP_NUM_THREADS='1'))
ok_r2 = 'N O R M A L   T E R M I N A T I O N' in open(os.path.join(w, 'case.log')).read()
C = read(c); R1 = read(r); R2 = read(w); a, b, e = C[1.0], C[2.0], R2[max(R2)]
rep = dict(febio=os.path.relpath(FEBIO, os.path.dirname(os.path.dirname(RESULTS))), penalty=EPS, normal_termination=dict(continuous=ok_c, restart_step1=ok_r1, restart_step2=ok_r2),
           continuous=dict(t1=a, t2=b), restart=dict(t1=R1[1.0], t_first=dict(t=min(R2), **R2[min(R2)]), t2=dict(t=max(R2), **e)),
           continuous_hold_changes=dict(overlap_ratio=b['overlap_mm'] / a['overlap_mm'], force_ratio=b['top_force_N'] / a['top_force_N']),
           restart_hold_changes=dict(overlap_ratio=e['overlap_mm'] / a['overlap_mm'], force_ratio=e['top_force_N'] / a['top_force_N']))
k = abs(a['top_force_N']) / (0.1 - a['overlap_mm'])                     # stiffness of the two blocks in series, from the run itself
f2 = (0.1 - a['overlap_mm']) / (1 / k + a['overlap_mm'] / abs(a['top_force_N'])); rep['expected_if_tie_formed_again'] = dict(force_ratio=f2 / abs(a['top_force_N']), overlap_ratio=1 + f2 / abs(a['top_force_N']))
rep['tie_kept_in_continuous_run'] = bool(abs(rep['continuous_hold_changes']['overlap_ratio'] - 1) < 1e-6)
rep['tie_formed_again_at_restart'] = bool(abs(rep['restart_hold_changes']['overlap_ratio'] - rep['expected_if_tie_formed_again']['overlap_ratio']) < 0.01 and rep['tie_kept_in_continuous_run'])
# second part: the same continuous deck in gpufe, with the fixed penalty and with auto_penalty 1 (penalty 10, as the cage ties of the study)
import torch, feb, model as mdl, newton
rep['gpufe_vs_febio_continuous'] = {}
for name, pen, auto, nu in (('fixed_penalty', EPS, 0, 0.3), ('auto_penalty', 10.0, 1, 0.3), ('fixed_penalty_uniform_stress', EPS, 0, 0.0), ('auto_penalty_uniform_stress', 10.0, 1, 0.0)):
    d = os.path.join(RUNS, 'gp_' + name); os.makedirs(d); deck(os.path.join(d, 'case.feb'), ('load', 'hold'), pen, auto, nu); okf = febio(d, ['-i', 'case.feb']); Ff = read(d)
    sv = newton.NewtonSolver(mdl.build(feb.read(os.path.join(d, 'case.feb'))), dict(verbose=False, dtol=1e-7, etol=1e-9, res_abs=1e-10, quasi=False)); G = {}
    def cb(sol, row):
        u = (sol.x - sol.X0).cpu().numpy(); G[round(sol.t, 6)] = float(u[f_low, 2].mean() - u[f_up, 2].mean()); G['f'] = float(sum(p.force_t[:, 2].sum() for p in sol.passes if p.kind == 'tied'))
    sv.run(on_increment=cb)
    rep['gpufe_vs_febio_continuous'][name] = dict(febio_normal=okf, overlap_febio_t2=Ff[2.0]['overlap_mm'], overlap_gpufe_t2=G[2.0], top_force_febio_t2=Ff[2.0]['top_force_N'], tie_force_gpufe_t2=G['f'],
                                                  overlap_rel_diff_max=max(abs(G[t] - Ff[t]['overlap_mm']) for t in Ff if 0.6 <= t) / abs(Ff[2.0]['overlap_mm']))
rep['gpufe_tie_stretch_equals_febio'] = {k_: bool(v['overlap_rel_diff_max'] < 1e-3) for k_, v in rep['gpufe_vs_febio_continuous'].items()}
json.dump(rep, open(os.path.join(OUT, 'v20_febio_restart_tie.json'), 'w'), indent=1)
print(json.dumps({k_: v for k_, v in rep.items() if k_ != 'febio'}, indent=1))
