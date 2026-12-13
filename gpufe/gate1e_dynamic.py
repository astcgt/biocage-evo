"""Credibility gate 1e (solver verification): dynamic step, GPU Newton solver vs FEBio 4, same time integration.

A 6 x 2 x 2 mm bar clamped at x = 0 carries a rigid cap (x 6 - 7) that is free in all six dofs. Step 1 (static, t 0 - 1)
loads the cap with a force; step 2 (dynamic, rhoi 0, t 1 - 2, 20 equal increments, no time stepper) changes the force and
adds a second force and a moment, so the bar vibrates and the cap translates and rotates about all axes. This tests, with
inertia that matters (the travel time of a wave along the bar is of the order of the step): the consistent element mass by
the element's integration rule (hex8 8 points, tet4 1 point), the density of a prestrained material (density / det Fp),
the mass and moment of inertia of a rigid body about its reference point (computed centre / a given, offset
center_of_mass), the generalized-alpha update of FEBio (rhoi 0: alpha_f 1, alpha_m 2, beta 1, gamma 1.5), zero velocity
and acceleration at the first dynamic increment after a static step.
Compared at every increment: all node displacements and the cap's position and rotation vector (FEBio thx, thy, thz).
Pass: largest difference < 1e-3 of the largest FEBio value of the same kind over the run, in both steps.
Negative controls (must FAIL, they show that the gate sees each ingredient): rigid body started from rest at the dynamic
step; prestrained density not divided by det Fp; tet4 mass by the exact (4-point) rule instead of FEBio's 1-point rule.
"""
import os, sys, json, subprocess, numpy as np, torch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import feb, model as mdl, newton
from gate1_patch import FEBIO, MKL, read_log, tets_from_hexes
from gate1b_equilibrium import bar
from paths import RESULTS

OUT = os.path.join(RESULTS, 'gpufe_verify/gate1e')
CTL = ('<max_refs>25</max_refs><max_ups>0</max_ups><dtol>1e-7</dtol><etol>1e-9</etol><rtol>0</rtol><lstol>0.9</lstol>')


def write(path, X, E_bar, etype, H_cap, mat_xml, cap_xml, F):
    clamp = np.where(X[:, 0] < 1e-9)[0]
    L = ['<?xml version="1.0" encoding="ISO-8859-1"?>', '<febio_spec version="2.5">', '<Module type="solid"/>',
         '<Material>' + mat_xml + cap_xml + '</Material>', '<Geometry><Nodes>']
    L += [f'<node id="{i + 1}">{x[0]:.12g},{x[1]:.12g},{x[2]:.12g}</node>' for i, x in enumerate(X)]
    L += ['</Nodes>', f'<Elements type="{etype}" mat="1" name="bar">']
    L += [f'<elem id="{i + 1}">' + ','.join(str(v + 1) for v in e) + '</elem>' for i, e in enumerate(E_bar)]
    L += ['</Elements>', '<Elements type="hex8" mat="2" name="cap">']
    L += [f'<elem id="{len(E_bar) + i + 1}">' + ','.join(str(v + 1) for v in e) + '</elem>' for i, e in enumerate(H_cap)]
    L += ['</Elements>', '<NodeSet name="clamp">' + ''.join(f'<node id="{i + 1}"/>' for i in clamp) + '</NodeSet>', '</Geometry>',
          '<Boundary><fix bc="x,y,z" node_set="clamp"/></Boundary>',
          '<LoadData><loadcurve id="1" type="linear"><point>0,0</point><point>1,1</point></loadcurve>'
          '<loadcurve id="2" type="linear"><point>1,1</point><point>1.2,2</point><point>2,2</point></loadcurve>'
          '<loadcurve id="3" type="linear"><point>1,0</point><point>1.3,1</point><point>2,1</point></loadcurve></LoadData>',
          '<Output><logfile><node_data data="ux;uy;uz" file="u.txt" delim=",">' + ','.join(str(i + 1) for i in range(len(X))) + '</node_data>'
          '<rigid_body_data data="x;y;z;thx;thy;thz" file="rb.txt" delim=",">2</rigid_body_data></logfile></Output>',
          f'<Step name="static"><Control><time_steps>4</time_steps><step_size>0.25</step_size>{CTL}<analysis type="static"/></Control>'
          f'<Boundary><rigid_body mat="2"><force bc="z" lc="1">{F[0]}</force></rigid_body></Boundary></Step>',
          f'<Step name="dynamic"><Control><time_steps>20</time_steps><step_size>0.05</step_size>{CTL}<analysis type="dynamic"/><rhoi>0</rhoi></Control>'
          f'<Boundary><rigid_body mat="2"><force bc="z" lc="2">{F[0]}</force><force bc="y" lc="3">{F[1]}</force><force bc="Rx" lc="3">{F[2]}</force>'
          '</rigid_body></Boundary></Step>', '</febio_spec>']
    open(path, 'w').write('\n'.join(L))


def run(name, tet, mat_xml, cap_xml, F, opts=None, mod=None, reuse=None):
    d = os.path.join(OUT, reuse or name); os.makedirs(d, exist_ok=True); fp = os.path.join(d, 'case.feb')
    X, H = bar(nx=14, L=(7.0, 2.0, 2.0)); cen = X[H].mean(1)[:, 0]
    Hb, Hc = H[cen < 6.0], H[cen > 6.0]
    if not reuse:                                                         # a negative control reuses the FEBio run of its case
        write(fp, X, tets_from_hexes(X, Hb) if tet else Hb, 'tet4' if tet else 'hex8', Hc, mat_xml, cap_xml, F)
        subprocess.run([FEBIO, '-i', 'case.feb', '-silent'], cwd=d, capture_output=True, env=dict(os.environ, LD_LIBRARY_PATH=MKL, OMP_NUM_THREADS='1'))
    ok = 'N O R M A L   T E R M I N A T I O N' in open(os.path.join(d, 'case.log')).read()
    Uf = read_log(os.path.join(d, 'u.txt')); Rf = read_log(os.path.join(d, 'rb.txt'))
    s = newton.NewtonSolver(mdl.build(feb.read(fp)), dict(dict(verbose=False, dtol=1e-7, etol=1e-9, res_abs=1e-10, quasi=False), **(opts or {})))
    if mod: mod(s)
    rows = {}
    def cb(sol, row):
        t = round(sol.t, 6); u = (sol.x - sol.X0).cpu().numpy(); rb = sol.rb[2]
        b = np.array(rb['c'].tolist() + newton.S.R_to_rotvec(rb['R']).tolist())       # FEBio logs the reference point and the rotation vector
        rows[t] = dict(du=float(np.abs(u - Uf[t]).max()), u=float(np.abs(Uf[t]).max()), dx=float(np.abs(b[:3] - Rf[t][0][:3]).max()),
                       x=float(np.abs(Rf[t][0][:3] - Rf[0.0][0][:3]).max()), dth=float(np.abs(b[3:] - Rf[t][0][3:]).max()), th=float(np.abs(Rf[t][0][3:]).max()),
                       iters=row['iters'], converged=bool(row['converged']), step=row['step'])
    s.run(on_increment=cb)
    sc = {k: max(r[k] for r in rows.values()) for k in ('u', 'x', 'th')}
    err = {st: {k: max(r['d' + k] for r in rows.values() if r['step'] == st) / sc[k] for k in sc} for st in ('static', 'dynamic')}
    # how much the inertia matters: displacement at the end against the static answer under the final loads is not known
    # here; the size of the oscillation after the loads stop changing (t >= 1.3) stands in for it
    late = [Rf[t][0][2] for t in sorted(Rf) if t >= 1.3 - 1e-9]
    worst = max(max(v.values()) for v in err.values())
    return dict(case=name, febio_normal=ok, rel_err=err, worst=worst, scale=sc, febio_cap_z_range_after_load_change=[float(min(late)), float(max(late))],
                times=len(rows), passed=bool(ok and worst < 1e-3 and all(r['converged'] for r in rows.values()) and len(rows) == 24), per_time=rows)


def main():
    os.makedirs(OUT, exist_ok=True)
    neo = '<material id="1" name="m" type="neo-Hookean"><density>1</density><E>100</E><v>0.3</v></material>'
    gent = ('<material id="1" name="cage" type="uncoupled prestrain elastic"><elastic type="Gent"><density>3</density><G>105.984</G>'
            '<Jm>0.7</Jm><k>671.234</k></elastic><prestrain type="prestrain gradient"><ramp lc="1">0.5</ramp><F0>1,0,0,0,1,0,0,0,1.25</F0></prestrain>'
            '<density>3</density></material>')
    orth = ('<material id="1" name="Cortical" type="orthotropic elastic"><mat_axis type="vector"><a>0.952720,0.000000,0.303840</a>'
            '<d>0.000000,1.000000,0.000000</d></mat_axis><density>50</density><E1>8000</E1><E2>8000</E2><E3>12000</E3><G12>2857</G12>'
            '<G23>3677</G23><G31>444</G31><v12>0.4</v12><v23>0.3</v23><v31>0.35</v31></material>')
    cap = lambda rho, com: (f'<material id="2" name="cap" type="rigid body"><density>{rho}</density>'
                            + (f'<center_of_mass>{com}</center_of_mass>' if com else '') + '</material>')
    cases = [run('neo_hex_cap_computed_centre', False, neo, cap(5, None), (1.0, 0.5, 2.0)),
             run('gent_prestrain_hex_cap_offset_centre', False, gent, cap(15, '6.2,0.4,1.5'), (3.0, 1.5, 6.0)),
             run('ortho_tet_cap_offset_centre', True, orth, cap(250, '6.8,1.6,0.3'), (60.0, 30.0, 150.0))]
    def no_jp(s):                                                         # density of the prestrained material without 1 / det Fp
        s._mass_blocks = lambda: [torch.einsum('eg,ga,gb->eab', g.w * g.rho[:, None], g.H, g.H) for g in s.groups]
    def tet_exact(s):                                                     # exact consistent tet mass: rho V / 20 (1 + delta_ab)
        s._mass_blocks = lambda: [(g.rho * g.w[:, 0] / 20)[:, None, None] * (1 + torch.eye(4, dtype=g.w.dtype, device=g.w.device)) for g in s.groups]
    c = cases
    controls = [run('control_rigid_from_rest', False, None, None, None, opts=dict(rigid_static_kin=False), reuse=c[0]['case']),
                run('control_density_without_det_Fp', False, None, None, None, mod=no_jp, reuse=c[1]['case']),
                run('control_tet_mass_exact_rule', True, None, None, None, mod=tet_exact, reuse=c[2]['case'])]
    for k in controls: k['passed'] = not k['passed']; k['control'] = True             # a control passes when the comparison fails
    rep = dict(gate='1e dynamic step (GPU Newton, FEBio time integration) vs FEBio', all_passed=all(c['passed'] for c in cases + controls),
               cases=cases, negative_controls=[{k_: v for k_, v in k.items() if k_ != 'per_time'} for k in controls])
    json.dump(rep, open(os.path.join(OUT, 'gate1e_report.json'), 'w'), indent=1)
    for c in cases:
        print(f"{c['case']:38s} static {max(c['rel_err']['static'].values()):.2e} dynamic {max(c['rel_err']['dynamic'].values()):.2e} "
              f"(u {c['rel_err']['dynamic']['u']:.1e} x {c['rel_err']['dynamic']['x']:.1e} th {c['rel_err']['dynamic']['th']:.1e}) scale {({k: round(v, 3) for k, v in c['scale'].items()})} "
              f"cap z after load change {np.round(c['febio_cap_z_range_after_load_change'], 3).tolist()} {'PASS' if c['passed'] else 'FAIL'}")
    for k in controls: print(f"{k['case']:38s} worst {k['worst']:.2e} (must be > 1e-3) {'PASS' if k['passed'] else 'FAIL'}")
    print('ALL PASSED' if rep['all_passed'] else 'SOME FAILED')


if __name__ == '__main__':
    main()
