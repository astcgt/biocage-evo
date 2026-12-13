"""Plan item V20 / V18, development check of the rigid joint (FEBio 'generic rigid joint', one prescribed rotation, Lagrange
multipliers) in the GPU Newton solver, against FEBio on a small model.

Model: an 8 x 2 x 2 mm bar along x. The slice x 0 - 1 is a rigid base (material 1, held in all six dofs), the slice x 7 - 8
a rigid cap (material 2), the part between is elastic (material 3). The joint prescribes the Ry component of the cap
against the base. The loads on the cap act off the driven axis (force y, moment about x, force x), so the cap also
turns about x and z: the joint condition (a direction cosine, va . vb = cos(pi / 2 + dc)) and 'y component of the
rotation vector = dc' then give different answers, and the check can tell them apart.

Cases
  A  static step with free cap rotations under loads, then a dynamic step in which the joint starts (the cap is already
     turned: the joint condition is absolute, not relative to the start of the step); hex8.
  B  as the load windows of the study: static step with the cap rotations held and an axial force, then a dynamic step
     with the joint (0 -> 1 -> 0) and the axial force; tet4.
  C  one static step with the joint and the loads; hex8, three increments (FEBio's own static solution with this joint stops
     converging at the fourth increment at these tolerances; seen with two load sizes). Also run with the general
     (non-symmetric) matrix; the reduced tangent of that run is compared with central differences of the reduced
     residual (cap columns) at t 0.25. The same comparison in the run with the symmetric matrix must NOT agree (the joint
     block is made symmetric there): it shows that the comparison sees the joint terms.
Compared at every increment: all node displacements, the cap's position and rotation vector, the cap's force and
moment (rigid_body_data Fx..Mz) and the joint moment (rigid_connector_data RCMx..RCMz, written by the patched FEBio).
Pass: largest difference < 1e-3 of the largest FEBio value of the same kind over the run (moments: of the joint moment).
Power: the largest |thy - dc| of FEBio must be > 10 x the tolerance of the rotation (else the case cannot tell the two
conditions apart). Negative control (must FAIL): the two joint axes exchanged (va = e1, vb = R e3).
usage: CUDA_VISIBLE_DEVICES=n python v20_joint_toy.py
"""
# preflight-env: /opt/tljh/user/bin/python3
import os, sys, json, subprocess, numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if __name__ != '__main__': raise SystemExit(0)                        # imported (load check): no run
import torch, feb, model as mdl, newton
from gate1_patch import FEBIO, MKL, read_log, tets_from_hexes
from gate1b_equilibrium import bar
from paths import RESULTS

OUT = os.path.join(RESULTS, 'gpufe_verify/v2'); RUNS = os.path.join(OUT, 'runs', 'v20_joint_toy'); TOL = 1e-3
CTL = '<max_refs>25</max_refs><max_ups>0</max_ups><dtol>1e-7</dtol><etol>1e-9</etol><rtol>0</rtol><lstol>0.9</lstol><symmetric_stiffness>0</symmetric_stiffness>'
JOINT = lambda lc: ('<Constraints><constraint type="generic rigid joint" name="drive"><laugon>2</laugon><body_a>1</body_a><body_b>2</body_b>'
                    f'<joint>7.5,1,1</joint><prescribe_Ry lc="{lc}">-0.1</prescribe_Ry></constraint></Constraints>')
RB = lambda s: f'<Boundary><rigid_body mat="2">{s}</rigid_body></Boundary>'
FIXR = '<fixed bc="Rx"/><fixed bc="Ry"/><fixed bc="Rz"/>'
STAT = lambda n, h: f'<Control><time_steps>{n}</time_steps><step_size>{h}</step_size>{CTL}<analysis type="static"/></Control>'
DYN = lambda n, h: f'<Control><time_steps>{n}</time_steps><step_size>{h}</step_size>{CTL}<analysis type="dynamic"/><rhoi>0</rhoi></Control>'
LC = ('<loadcurve id="1" type="linear"><point>0,0</point><point>1,1</point><point>2,1</point></loadcurve>'
      '<loadcurve id="2" type="linear"><point>1,0.5</point><point>1.5,1.5</point><point>2,0.3</point></loadcurve>'
      '<loadcurve id="3" type="linear"><point>1,1</point><point>1.3,1.6</point><point>2,0.6</point></loadcurve>'
      '<loadcurve id="4" type="linear"><point>1,0</point><point>1.5,1</point><point>2,0</point></loadcurve>')
CASES = dict(
    A=dict(tet=False, steps=[('static', STAT(4, 0.25) + RB('<force bc="y" lc="1">0.5</force><force bc="Rx" lc="1">1.0</force>')),
                             ('dynamic', DYN(20, 0.05) + RB('<force bc="y" lc="3">0.5</force><force bc="Rx" lc="3">1.0</force>') + JOINT(2))]),
    B=dict(tet=True, steps=[('static', STAT(4, 0.25) + RB('<force bc="x" lc="1">-20</force><force bc="y" lc="1">0.5</force>' + FIXR)),
                            ('dynamic', DYN(20, 0.05) + RB('<force bc="x" lc="1">-20</force><force bc="y" lc="3">0.5</force>') + JOINT(4))]),
    C=dict(tet=False, steps=[('static', STAT(3, 0.125) + RB('<force bc="y" lc="1">1.0</force><force bc="Rx" lc="1">2.0</force>') + JOINT(1))]))


def write(path, c):
    X, H = bar(nx=16, L=(8.0, 2.0, 2.0)); cen = X[H].mean(1)[:, 0]
    Hb, Hm, Hc = H[cen < 1.0], H[(cen > 1.0) & (cen < 7.0)], H[cen > 7.0]; E = tets_from_hexes(X, Hm) if c['tet'] else Hm
    L = ['<?xml version="1.0" encoding="ISO-8859-1"?>', '<febio_spec version="2.5">', '<Module type="solid"/>',
         '<Material><material id="1" name="base" type="rigid body"><density>1</density></material>'
         '<material id="2" name="cap" type="rigid body"><density>1</density></material>'
         '<material id="3" name="m" type="neo-Hookean"><density>1</density><E>100</E><v>0.3</v></material></Material>', '<Geometry><Nodes>']
    L += [f'<node id="{i + 1}">{x[0]:.12g},{x[1]:.12g},{x[2]:.12g}</node>' for i, x in enumerate(X)]; L.append('</Nodes>'); n = 0
    for name, mat, typ, EL in (('bar', 3, 'tet4' if c['tet'] else 'hex8', E), ('base', 1, 'hex8', Hb), ('cap', 2, 'hex8', Hc)):
        L.append(f'<Elements type="{typ}" mat="{mat}" name="{name}">')
        L += [f'<elem id="{n + i + 1}">' + ','.join(str(v + 1) for v in e) + '</elem>' for i, e in enumerate(EL)]; n += len(EL); L.append('</Elements>')
    L += ['</Geometry>', '<Boundary><rigid_body mat="1">' + ''.join(f'<fixed bc="{b}"/>' for b in ('x', 'y', 'z', 'Rx', 'Ry', 'Rz')) + '</rigid_body></Boundary>',
          '<LoadData>' + LC + '</LoadData>',
          '<Output><logfile><node_data data="ux;uy;uz" file="u.txt" delim=",">' + ','.join(str(i + 1) for i in range(len(X))) + '</node_data>'
          '<rigid_body_data data="x;y;z;thx;thy;thz;Fx;Fy;Fz;Mx;My;Mz" file="rb.txt" delim=",">2</rigid_body_data>'
          '<rigid_connector_data data="RCFx;RCFy;RCFz;RCMx;RCMy;RCMz" file="drive.txt" delim=",">1</rigid_connector_data></logfile></Output>']
    L += [f'<Step name="{nm}">{body}</Step>' for nm, body in c['steps']] + ['</febio_spec>']
    open(path, 'w').write('\n'.join(L))


def tangent_check(s, h=1e-6):
    """reduced tangent (K = - d g / d u) against central differences of the reduced residual, cap columns."""
    reg, s.o['reg'] = s.o['reg'], 0.0; x = s.x; s._dofmap(x); K = s._assemble(x).toarray().get(); s.o['reg'] = reg; out = {}
    for i, col in s.rcols[2].items():
        du = torch.zeros(s.nd, dtype=x.dtype, device=x.device); du[col] = h; g = []
        for a in (1.0, -1.0):
            xn, saved = s._update(x, du, a); g.append(s._gres(xn)[0].cpu().numpy()); s._restore_rb(saved)
        fd = -(g[0] - g[1]) / (2 * h); out[str(i)] = float(np.abs(fd - K[:, col]).max() / np.abs(K[:, col]).max())
    s._gres(x)
    return out


def run(name, opts=None, mod=None, tangent_at=None):
    c = CASES[name[0]]; d = os.path.join(RUNS, name[0]); os.makedirs(d, exist_ok=True); fp = os.path.join(d, 'case.feb')
    if not os.path.exists(os.path.join(d, 'case.log')):                    # a variant reuses the FEBio run of its case
        write(fp, c); subprocess.run([FEBIO, '-i', 'case.feb', '-silent'], cwd=d, capture_output=True, env=dict(os.environ, LD_LIBRARY_PATH=MKL, OMP_NUM_THREADS='1'))
    ok = 'N O R M A L   T E R M I N A T I O N' in open(os.path.join(d, 'case.log')).read()
    Uf, Rf, Df = (read_log(os.path.join(d, f)) for f in ('u.txt', 'rb.txt', 'drive.txt'))
    m = feb.read(fp); s = newton.NewtonSolver(mdl.build(m), dict(dict(verbose=False, dtol=1e-7, etol=1e-9, res_abs=1e-10, quasi=False), **(opts or {})))
    jd = next(q for st in m['steps'] for q in st['constraints']); rows = {}; tc = {}
    def cb(sol, row):
        t = round(sol.t, 6); u = (sol.x - sol.X0).cpu().numpy(); rb = sol.rb[2]; f = Rf[t][0]
        if mod and sol.joint: mod(sol)
        th = newton.S.R_to_rotvec(rb['R']).cpu().numpy(); Mj = rb['Mj'].cpu().numpy() if sol.joint else np.zeros(3)
        rows[t] = dict(step=row['step'], iters=row['iters'], converged=bool(row['converged']), joint=bool(sol.joint),
                       du=float(np.abs(u - Uf[t]).max()), u=float(np.abs(Uf[t]).max()),
                       dx=float(np.abs(rb['c'].cpu().numpy() - f[:3]).max()), dth=float(np.abs(th - f[3:6]).max()), th=float(np.abs(f[3:6]).max()),
                       dF=float(np.abs(rb['F'].cpu().numpy() - f[6:9]).max()), F=float(np.abs(f[6:9]).max()),
                       dM=float(np.abs(rb['M'].cpu().numpy() - f[9:12]).max()), M=float(np.abs(f[9:12]).max()),
                       dMj=float(np.abs(Mj - Df[t][0][3:6]).max()), Mj=float(np.abs(Df[t][0][3:6]).max()),
                       thy_minus_dc=float(abs(f[4] - jd['scale'] * sol.lc(jd['lc']))) if sol.joint else 0.0, th_off=float(max(abs(f[3]), abs(f[5]))))
        if tangent_at is not None and abs(t - tangent_at) < 1e-9: tc.update(tangent_check(sol))
    if mod: mod(s, True)
    try: s.run(on_increment=cb); err = None
    except Exception as e: err = repr(e)[:200]
    mx = lambda k: max((r[k] for r in rows.values()), default=0.0); scM = max(mx('Mj'), 1e-30)
    rel = dict(u=mx('du') / max(mx('u'), 1e-30), x=mx('dx') / max(mx('u'), 1e-30), th=mx('dth') / max(mx('th'), 1e-30), F=mx('dF') / max(mx('F'), 1e-30),
               M=mx('dM') / scM, Mj=mx('dMj') / scM)
    nt = len([t for t in Rf if t > 0]); power = mx('thy_minus_dc') / max(mx('th'), 1e-30)
    return dict(case=name, options=opts or {}, febio_normal=ok, error=err, times=len(rows), febio_times=nt, rel_err=rel, worst=max(rel.values()),
                scale=dict(u=mx('u'), th=mx('th'), th_off_axis=mx('th_off'), F=mx('F'), M_body=mx('M'), M_joint=mx('Mj')), power_thy_minus_dc_over_th=power,
                max_iters=mx('iters'), tangent_fd_rel_err=tc or None,
                passed=bool(ok and err is None and len(rows) == nt and all(r['converged'] for r in rows.values()) and max(rel.values()) < TOL), per_time=rows)


def swap(sol, setup=False):
    """negative control: the two joint axes exchanged."""
    if setup:
        orig = sol._step_setup
        def ss(*a):
            orig(*a)
            for j in sol.joint.values(): j['va'], j['eb'] = j['eb'].clone(), j['va'].clone()
        sol._step_setup = ss


res = [run('A'), run('B'), run('C', tangent_at=0.25), run('C_general', dict(matrix='general'), tangent_at=0.25), run('A_general', dict(matrix='general'))]
ctl = [run('A_swap', mod=swap), run('C_swap', mod=swap)]
rep = dict(tol=TOL, cases=res, controls=ctl,
           power_ok={r['case']: bool(r['power_thy_minus_dc_over_th'] > 10 * TOL) for r in res if r['case'][0] in 'AC'},
           tangent_ok=bool(max((next(r for r in res if r['case'] == 'C_general')['tangent_fd_rel_err'] or {'-': 1.0}).values()) < 1e-5),
           tangent_sym_differs=bool(max((res[2]['tangent_fd_rel_err'] or {'-': 0.0}).values()) > 1e-5),
           controls_fail=all(not r['passed'] for r in ctl))
rep['passed'] = bool(all(r['passed'] for r in res) and all(rep['power_ok'].values()) and rep['tangent_ok'] and rep['tangent_sym_differs'] and rep['controls_fail'])
json.dump(rep, open(os.path.join(OUT, 'v20_joint_toy.json'), 'w'), indent=1)
for r in res + ctl:
    print(r['case'], 'passed' if r['passed'] else 'FAILED', 'times', r['times'], '/', r['febio_times'], 'rel', {k: f'{v:.1e}' for k, v in r['rel_err'].items()},
          'power', f"{r['power_thy_minus_dc_over_th']:.2e}", 'iters', r['max_iters'], 'err', r['error'], 'tan', r['tangent_fd_rel_err'])
print('scales', {k: f'{v:.3g}' for k, v in res[0]['scale'].items()}, '| power', rep['power_ok'], 'tangent', rep['tangent_ok'], 'sym differs', rep['tangent_sym_differs'], 'controls fail', rep['controls_fail'], '| PASSED' if rep['passed'] else '| FAILED')
