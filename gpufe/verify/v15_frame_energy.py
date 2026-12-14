"""Plan item V15: the friction contact does not depend on the coordinate frame, and its energy books balance.

Decks (FEBio 2.5 format, static steps):
  block   an upper block (E_up) on a clamped lower block (400 MPa), sliding-elastic contact, mu 0.3, automatic penalty; a rigid
          plate on top carries the normal force Fn (t 0-0.4) and the tangential force T = ratio * mu * Fn (t 0.4-0.5, then held).
          Force control. The whole deck (nodes and force vector) can be written rotated by theta about the y axis.
  slide   the deck of gate 1c (gate1c_friction.write): the top face is pressed and dragged by a prescribed displacement.

Checks (thresholds of the plan: slip 0.001 mm, energy 1 %):
  A  frame, whole solver: the block deck rotated by 10 degrees gives the rotated answer. Read-out: the plate displacement of the
     rotated run, turned back, minus the plate displacement of the unrotated run; largest length over all increments <= 0.001 mm.
  B  frame, contact law: at the end state x of a run the contact forces f(x) are evaluated again at Q x + b (Q = 10 degrees
     about the axis (1, 2, 3), b = (0.3, -0.2, 0.1) mm). Objective law: f(Q x + b) = Q f(x), same stick flags, same gaps.
     Read-out: largest |Q^T f(Q x + b) - f(x)| / largest |f(x)| <= 1e-9; flags equal; largest gap difference <= 1e-9 mm.
  C1 energy balance (block): W_ext + W_c = U_el. W_ext = work of the plate force (trapezoid rule over the increments), W_c = work
     of the nodal contact forces on the two blocks (trapezoid), U_el = strain energy of the two blocks from the nodal positions
     (neo-Hookean energy written out in this file, 2 x 2 x 2 Gauss points). Read-out: largest |W_ext + W_c - U_el| over the
     increments / largest |W_ext| <= 0.01.
  C2 dissipation is not negative (block and slide): D = -W_c - U_spring, with U_spring = energy stored in the penalty springs
     (normal: integral of the rounded penalty law; tangential: |f_t|^2 / 2k). D must not fall: the largest drop of D between
     two increments and the lowest D are >= -0.01 * largest |W_ext| (block) or >= -0.01 * D at the end (slide).
  C3 sliding dissipation (slide): in the sliding window (t >= 0.85) the growth of D equals mu * normal force * travel of the top
     face (trapezoid) within 1 %.
A leg passes a report if every check of the report passes and every run converged to t 1.
Controls on the read-outs (a report whose controls do not fire is 'not computable'): A without turning the answer back must exceed
0.001 mm; B without turning the forces back must exceed 1e-6; C1 with the strain energy 10 % too high must exceed 1 %; C2 with the
contact work of the wrong sign must fall below -1 %; C3 with mu 5 % too high must exceed 1 %.

Legs of gpufe (opts of NewtonSolver; everything not named is the shipped default):
  shipped  {}                                  rmap  friction_anchor='return_map'
FEBio 4 runs the rotated and the unrotated block deck (check A only); its numbers are facts and do not enter the verdict.

usage: v15_frame_energy.py block <tag> E=10 ratio=0.5 [Fn=6 n=20 febio_only=1]   -> v2/v15_<tag>.json
       v15_frame_energy.py slide <tag> mu=0.3 [press=0.04 drag=0.3]              -> v2/v15_<tag>.json
       v15_frame_energy.py read <prefix> <report tags ...>                       -> v2/v15_<prefix>_readout.json
"""
import os, sys, json, subprocess, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); G = os.path.dirname(HERE); ROOT = os.path.dirname(G)
sys.path.insert(0, G); sys.path.insert(0, HERE)
OUT = os.path.join(ROOT, 'results/gpufe_verify/v2')
TOL_SLIP, TOL_E, TOL_OBJ, THETA, MU, T_SLIDE = 1e-3, 0.01, 1e-9, 10.0, 0.3, 0.85                       # frozen in the registration
LEGS = dict(shipped=dict(), rmap=dict(friction_anchor='return_map'))
START = {}          # contact state at the reference configuration of the run in progress (development read-out, see books_from_start)


def roty(deg):
    c, s = np.cos(np.radians(deg)), np.sin(np.radians(deg)); return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def block_deck(path, E_up, n, ratio, Fn, theta):
    """the block deck of plan item V12 (same mesh, materials and contact keys), written rotated by theta degrees about y."""
    from gate1b_equilibrium import bar
    Xa, Ha = bar(4, 4, 2, (4.0, 4.0, 2.0)); Xb, Hb = bar(3, 3, 3, (2.0, 2.0, 1.5)); Xb = Xb + np.array([1.0, 1.0, 2.0])
    X0 = np.vstack([Xa, Xb]); Hb = Hb + len(Xa); zc = X0[Hb].mean(1)[:, 2]; Hd, Hr = Hb[zc < 3.0], Hb[zc >= 3.0]
    base = np.where(X0[:, 2] < 1e-9)[0]; Q = roty(theta); X = X0 @ Q.T
    mf = [[h[4], h[5], h[6], h[7]] for h in Ha if all(X0[h[4:8], 2] > 2.0 - 1e-9)]; sf = [[h[0], h[3], h[2], h[1]] for h in Hd if all(X0[h[0:4], 2] < 2.0 + 1e-9)]
    tb = (0.0, 0.4, 0.5, 1.0); Fv = [Q @ np.array([ratio * MU * Fn * (0.0, 0.0, 1.0, 1.0)[i], 0.0, -Fn * (0.0, 1.0, 1.0, 1.0)[i]]) for i in range(4)]
    lc = lambda j: ''.join(f'<point>{t:.12g},{F[j]:.15g}</point>' for t, F in zip(tb, Fv))
    L = ['<?xml version="1.0" encoding="ISO-8859-1"?>', '<febio_spec version="2.5">', '<Module type="solid"/>',
         f'<Control><time_steps>{n}</time_steps><step_size>{1.0 / n:.12g}</step_size><max_refs>50</max_refs><max_ups>0</max_ups>'
         '<dtol>1e-6</dtol><etol>1e-8</etol><rtol>0</rtol><lstol>0.9</lstol><analysis type="static"/></Control>',
         '<Material><material id="1" name="lo" type="neo-Hookean"><density>1</density><E>400</E><v>0.3</v></material>'
         f'<material id="2" name="up" type="neo-Hookean"><density>1</density><E>{E_up}</E><v>0.3</v></material>'
         '<material id="3" name="plate" type="rigid body"><density>1</density></material></Material>', '<Geometry><Nodes>']
    L += [f'<node id="{i + 1}">{x[0]:.15g},{x[1]:.15g},{x[2]:.15g}</node>' for i, x in enumerate(X)]; L.append('</Nodes>'); eid = 1
    for name, mat, H in (('lower', 1, Ha), ('upper', 2, Hd), ('plate', 3, Hr)):
        L.append(f'<Elements type="hex8" mat="{mat}" name="{name}">')
        for e in H: L.append(f'<elem id="{eid}">' + ','.join(str(v + 1) for v in e) + '</elem>'); eid += 1
        L.append('</Elements>')
    L += ['<NodeSet name="base">' + ''.join(f'<node id="{i + 1}"/>' for i in base) + '</NodeSet>',
          '<Surface name="master">' + ''.join(f'<quad4 id="{k + 1}">' + ','.join(str(v + 1) for v in f) + '</quad4>' for k, f in enumerate(mf)) + '</Surface>',
          '<Surface name="slave">' + ''.join(f'<quad4 id="{k + 1}">' + ','.join(str(v + 1) for v in f) + '</quad4>' for k, f in enumerate(sf)) + '</Surface>',
          '<SurfacePair name="pair"><master surface="master"/><slave surface="slave"/></SurfacePair>', '</Geometry><Boundary>', '<fix bc="x,y,z" node_set="base"/>',
          '<rigid_body mat="3"><fixed bc="y"/><fixed bc="Rx"/><fixed bc="Ry"/><fixed bc="Rz"/><force bc="x" lc="1">1</force><force bc="z" lc="2">1</force></rigid_body>',
          '</Boundary><Contact><contact type="sliding-elastic" name="c" surface_pair="pair"><laugon>0</laugon><penalty>1</penalty>'
          '<auto_penalty>1</auto_penalty><two_pass>0</two_pass><search_tol>0.01</search_tol><search_radius>1.0</search_radius>'
          f'<symmetric_stiffness>0</symmetric_stiffness><tension>0</tension><fric_coeff>{MU}</fric_coeff></contact></Contact>',
          f'<LoadData><loadcurve id="1" type="linear">{lc(0)}</loadcurve><loadcurve id="2" type="linear">{lc(2)}</loadcurve></LoadData>',
          '<Output><logfile><rigid_body_data data="x;y;z" file="rb.txt" delim=",">3</rigid_body_data></logfile></Output></febio_spec>']
    open(path, 'w').write('\n'.join(L))
    force = lambda t: np.array([np.interp(t, tb, [F[j] for F in Fv]) for j in range(3)])
    return dict(X=X, groups=[(Ha, 400.0), (Hd, float(E_up))], force=force, Q=Q)


GP = np.array([[a, b, c] for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)]) / np.sqrt(3.0)
SG = np.array([[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1], [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]], float)


def strain_energy(X, x, groups, nu=0.3):
    """neo-Hookean strain energy (FEBio: W = mu/2 (I1 - 3) - mu ln J + lam/2 (ln J)^2) of hex8 groups, 2 x 2 x 2 Gauss points."""
    U = 0.0
    for H, E in groups:
        mu, lam = E / (2 * (1 + nu)), E * nu / ((1 + nu) * (1 - 2 * nu)); Xe, xe = X[H], x[H]
        for gp in GP:
            dN = SG * (1 + SG[:, [1, 2, 0]] * gp[[1, 2, 0]]) * (1 + SG[:, [2, 0, 1]] * gp[[2, 0, 1]]) / 8.0       # (8, 3) dN/dxi
            J0 = np.einsum('eai,aj->eij', Xe, dN); dNX = np.einsum('aj,eji->eai', dN, np.linalg.inv(J0)); F = np.einsum('eai,eaj->eij', xe, dNX)
            J = np.linalg.det(F); I1 = np.einsum('eij,eij->e', F, F); lj = np.log(J)
            U += float(((mu / 2 * (I1 - 3) - mu * lj + lam / 2 * lj * lj) * np.linalg.det(J0)).sum())
    return U


def record(sol):
    """state of one converged increment: nodal positions, nodal contact forces, penalty-spring energy, normal force, stick."""
    import torch, contact
    x = sol.x; f = torch.zeros_like(x); Us = 0.0; Fn = 0.0; fade = 0.0; d = float(contact.DELTA)
    for p in sol.passes:
        p.forces(x, f, p.psf_last); k = p.k * p.psf_last; g = torch.where(p.gap > -0.5, p.gap, torch.full_like(p.gap, -1e9)); fs, fn = p.force_t, p.force_n
        zc = (g + 0.5 * d).clamp_min(0.0); psi = torch.where(zc < d, zc ** 3 / (6 * d), d * d / 6 + (zc * zc - d * d) / 2 - d / 2 * (zc - d))
        Us += float((k * psi).sum() + (((fs * fs).sum(-1) - fn * fn).clamp_min(0.0) / (2 * k)).sum()); Fn += float(fn.sum())
        fade = max(fade, float((fn - k * contact.smooth_pos(g)).abs().max()))
    return dict(x=x.detach().cpu().numpy().copy(), f=f.detach().cpu().numpy().copy(), Us=Us, Fn=Fn, fade=fade,
                stick=[p.stick.detach().cpu().numpy().copy() for p in sol.passes], gap=[p.gap.detach().cpu().numpy().copy() for p in sol.passes])


def objectivity(sol):
    """check B at the current state of the solver."""
    import torch
    ax = np.array([1.0, 2.0, 3.0]); ax /= np.linalg.norm(ax); a = np.radians(THETA); K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
    Q = torch.as_tensor(np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K, dtype=sol.x.dtype, device=sol.x.device); b = torch.as_tensor([0.3, -0.2, 0.1], dtype=sol.x.dtype, device=sol.x.device)
    x = sol.x; f0 = torch.zeros_like(x); f1 = torch.zeros_like(x); st0, g0, st1, g1 = [], [], [], []
    for p in sol.passes: p.forces(x, f0, p.psf_last); st0.append(p.stick.clone()); g0.append(p.gap.clone())
    xr = x @ Q.T + b
    for p in sol.passes: p.forces(xr, f1, p.psf_last); st1.append(p.stick.clone()); g1.append(p.gap.clone())
    for p in sol.passes: p.forces(x, torch.zeros_like(x), p.psf_last)                                   # leave the passes as they were
    err = float((f1 @ Q - f0).norm(dim=-1).max() / f0.norm(dim=-1).max().clamp_min(1e-300)); ctl = float((f1 - f0).norm(dim=-1).max() / f0.norm(dim=-1).max().clamp_min(1e-300))
    return dict(force_rel=err, control_not_turned_back=ctl, control_ok=bool(ctl > 1e3 * TOL_OBJ), flags_equal=bool(all(bool((u == v).all()) for u, v in zip(st0, st1))), gap_diff=float(max((u - v).abs().max() for u, v in zip(g0, g1))),
                in_contact=int(sum(int((p.force_n > 0).sum()) for p in sol.passes)), sticking=int(sum(int(s_.sum()) for s_ in st0)),
                **{'pass': bool(err <= TOL_OBJ and all(bool((u == v).all()) for u, v in zip(st0, st1)) and max((u - v).abs().max() for u, v in zip(g0, g1)) <= TOL_OBJ)})


def books(recs, Wext):
    """W_c, D and their read-outs from the list of increment records (the reference state has no contact force and no spring energy)."""
    Wc = [0.0]; x0 = recs[0]['X']; fp = np.zeros_like(x0); xp = x0
    for r in recs[1:]:
        Wc.append(Wc[-1] + float((0.5 * (fp + r['f']) * (r['x'] - xp)).sum())); fp, xp = r['f'], r['x']
    D = [-w - (r.get('Us', 0.0)) for w, r in zip(Wc, recs)]
    return np.array(Wc), np.array(D)


def books_from_start(recs):
    """development read-out added after the registered run: the same books with the contact force and the spring energy that the
    reference state already carries (the registered books start from zero force and zero energy). Returns the lowest value of
    D and of its change between two records."""
    r0 = dict(recs[0], f=START['f'], Us=START['Us']); Wc, D = books([r0] + list(recs[1:]), None); D = D + START['Us']
    return float(min(np.diff(D).min(), D.min())), float(np.abs(START['f']).sum(0)[2] / 2), float(START['Us'])


def gpu_run(fp, opts, on):
    import feb, model as mdl, newton, contact
    d0 = contact.DELTA
    try:
        s0 = newton.NewtonSolver(mdl.build(feb.read(fp)), dict(verbose=False, log_every=0, **opts)); START.clear(); START.update(record(s0)); del s0   # the reference state: surfaces that touch carry the rounded penalty force
        s = newton.NewtonSolver(mdl.build(feb.read(fp)), dict(verbose=False, log_every=0, **opts)); rows = []
        def cb(sol, r_): rows.append(dict(t=round(sol.t, 6), converged=bool(r_['converged']), iters=int(r_['iters']), **on(sol, r_)))
        s.run(on_increment=cb); obj = objectivity(s)
        return rows, obj, None
    except Exception as e:
        return [], None, type(e).__name__ + ': ' + str(e)[:300]
    finally:
        contact.DELTA = d0


def block(tag, E, ratio, Fn=6.0, n=20, febio_only=0):
    from paths import FEBIO, MKL
    from gate1_patch import read_log
    n = int(n); rep = dict(kind='block', params=dict(E_up=E, ratio=ratio, Fn=Fn, n=n, mu=MU, theta=THETA), febio_only=bool(febio_only), febio={}, gpufe={}); dk = {}
    for th in (0.0, THETA):
        d = os.path.join(OUT, 'runs', f'v15_{tag}', f'theta{th:g}'); os.makedirs(d, exist_ok=True); fp = os.path.join(d, 'case.feb'); dk[th] = dict(block_deck(fp, E, n, ratio, Fn, th), fp=fp)
        subprocess.run([FEBIO, '-i', 'case.feb', '-silent'], cwd=d, capture_output=True, env=dict(os.environ, LD_LIBRARY_PATH=MKL, OMP_NUM_THREADS='1'))
        ok = 'N O R M A L   T E R M I N A T I O N' in open(os.path.join(d, 'case.log')).read(); R = read_log(os.path.join(d, 'rb.txt')) if os.path.exists(os.path.join(d, 'rb.txt')) else {}
        dk[th]['febio'] = (ok, {round(t, 6): np.array(v[0][:3]) for t, v in R.items()})
    (ok0, R0), (ok1, R1) = dk[0.0]['febio'], dk[THETA]['febio']
    if ok0 and ok1 and R0 and set(R0) == set(R1):
        p0 = R0[min(R0)]; ts = sorted(R0)                                                                    # rigid_body_data x;y;z = position of the centre of mass
        rep['febio'] = dict(normal_termination=True, frame_diff=float(max(np.linalg.norm(dk[THETA]['Q'].T @ R1[t] - R0[t]) for t in ts)), x_end=float(R0[ts[-1]][0] - R0[ts[0]][0]), first_time=ts[0])
    else: rep['febio'] = dict(normal_termination=bool(ok0 and ok1))
    for name, o in ({} if febio_only else LEGS).items():
        res = {}
        for th in (0.0, THETA):
            k = dk[th]; rows, obj, err = gpu_run(k['fp'], o, lambda sol, r_: dict(u=np.array(r_['rigid'][3]['x'], float)[:3].copy(), **record(sol)))
            res[th] = (rows, obj, err)
        (r0, o0, e0), (r1, o1, e1) = res[0.0], res[THETA]
        if e0 or e1 or not r0 or not r1: rep['gpufe'][name] = dict(converged=False, error=e0 or e1); continue
        conv = all(r['converged'] for r in r0 + r1) and abs(r0[-1]['t'] - 1) < 1e-9 and abs(r1[-1]['t'] - 1) < 1e-9 and len(r0) == len(r1)
        out = dict(converged=bool(conv), increments=len(r0), iterations=[sum(r['iters'] for r in r0), sum(r['iters'] for r in r1)])
        if conv:
            k = dk[0.0]; Qm = dk[THETA]['Q']; uref = r0[0]['u'] * 0                                           # the solver reports the plate displacement
            A = float(max(np.linalg.norm(Qm.T @ b['u'] - a['u']) for a, b in zip(r0, r1))); Actl = float(max(np.linalg.norm(b['u'] - a['u']) for a, b in zip(r0, r1)))
            recs = [dict(X=k['X'], x=k['X'], f=np.zeros_like(k['X']), Us=0.0)] + r0; ts = [0.0] + [r['t'] for r in r0]; us = [uref] + [r['u'] for r in r0]
            We = np.concatenate([[0.0], np.cumsum([0.5 * (k['force'](ts[i]) + k['force'](ts[i + 1])) @ (us[i + 1] - us[i]) for i in range(len(r0))])])
            Ue = np.array([strain_energy(k['X'], r['x'], k['groups']) for r in recs]); Wc, D = books(recs, We); sc = float(np.abs(We).max())
            C1 = float(np.abs(We + Wc - Ue).max() / sc); C2 = float(min(np.diff(D).min(), D.min()) / sc)
            C1ctl = float(np.abs(We + Wc - 1.1 * Ue).max() / sc); Dw = Wc - np.array([r.get('Us', 0.0) for r in recs]); C2ctl = float(min(np.diff(Dw).min(), Dw.min()) / sc)   # controls: strain energy 10 % too high; contact work with the wrong sign
            ctl = dict(A_not_turned_back=Actl, C1_energy_10pct_high=C1ctl, C2_wrong_sign=C2ctl, B=o0['control_not_turned_back'], ok=bool(Actl > TOL_SLIP and C1ctl > TOL_E and C2ctl < -TOL_E and o0['control_ok'] and o1['control_ok']))
            out.update(A_frame_diff=A, A_pass=bool(A <= TOL_SLIP), B=o0, B_rotated_deck=o1, C1_balance=C1, C1_pass=bool(C1 <= TOL_E), C2_lowest_over_Wext=C2, C2_pass=bool(C2 >= -TOL_E),
                       W_ext_end=float(We[-1]), U_el_end=float(Ue[-1]), U_spring_end=float(r0[-1]['Us']), D_end=float(D[-1]), x_end=float(r0[-1]['u'][0]), stick_end=float(np.mean([s_.mean() for s_ in r0[-1]['stick']])),
                       fade_max=float(max(r['fade'] for r in r0)))
            lo, f0, u0 = books_from_start(recs); out['dev_C2_books_from_start'] = dict(lowest_over_Wext=lo / sc, contact_force_at_reference_N=f0, spring_energy_at_reference=u0, plate_z_first_increment=float(r0[0]['u'][2]))
            out['controls'] = ctl; out['pass'] = bool(out['A_pass'] and o0['pass'] and o1['pass'] and out['C1_pass'] and out['C2_pass'])
        rep['gpufe'][name] = out
    rep['verdict'] = {k: ('not computable' if (not v.get('converged')) or not v['controls']['ok'] else ('pass' if v['pass'] else 'fail')) for k, v in rep['gpufe'].items()}
    return rep


def slide(tag, mu, press=0.04, drag=0.3):
    import gate1c_friction as g1c
    d = os.path.join(OUT, 'runs', f'v15_{tag}'); os.makedirs(d, exist_ok=True); fp = os.path.join(d, 'case.feb'); top = g1c.write(fp, mu, drag=drag, press=press)
    rep = dict(kind='slide', params=dict(mu=mu, press=press, drag=drag), t_slide=T_SLIDE, gpufe={})
    for name, o in LEGS.items():
        rows, obj, err = gpu_run(fp, o, lambda sol, r_: dict(xt=float(sol.x[top[0], 0]), **record(sol)))
        if err or not rows: rep['gpufe'][name] = dict(converged=False, error=err); continue
        conv = all(r['converged'] for r in rows) and abs(rows[-1]['t'] - 1) < 1e-9; out = dict(converged=bool(conv), increments=len(rows), iterations=sum(r['iters'] for r in rows))
        if conv:
            import feb
            X = np.array(feb.read(fp)['X'], float)
            recs = [dict(X=X, x=X, f=np.zeros_like(rows[0]['x']), Us=0.0)] + rows; Wc, D = books(recs, None); D = D[1:]
            i0 = next(i for i, r in enumerate(rows) if r['t'] >= T_SLIDE - 1e-9)
            ref = float(sum(mu * 0.5 * (abs(rows[i]['Fn']) + abs(rows[i + 1]['Fn'])) * abs(rows[i + 1]['xt'] - rows[i]['xt']) for i in range(i0, len(rows) - 1)))
            C3 = float(abs((D[-1] - D[i0]) / ref - 1)); C2 = float(min(np.diff(np.concatenate([[0.0], D])).min(), D.min()) / D[-1])
            C3ctl = float(abs((D[-1] - D[i0]) / (1.05 * ref) - 1)); Dw = Wc[1:] - np.array([r['Us'] for r in rows]); C2ctl = float(min(np.diff(np.concatenate([[0.0], Dw])).min(), Dw.min()) / D[-1])   # controls: mu 5 % too high; wrong sign
            out['controls'] = dict(C3_mu_5pct_high=C3ctl, C2_wrong_sign=C2ctl, B=obj['control_not_turned_back'], ok=bool(C3ctl > TOL_E and C2ctl < -TOL_E and obj['control_ok']))
            out.update(B=obj, C2_lowest_over_D_end=C2, C2_pass=bool(C2 >= -TOL_E), C3_window_dissipation=float(D[-1] - D[i0]), C3_reference=ref, C3_err=C3, C3_pass=bool(C3 <= TOL_E), D_end=float(D[-1]),
                       stick_max_sliding=float(max(np.mean([s_.mean() for s_ in r['stick']]) for r in rows[i0:])), fade_max=float(max(r['fade'] for r in rows)))
            out['pass'] = bool(obj['pass'] and out['C2_pass'] and out['C3_pass'])
        rep['gpufe'][name] = out
    rep['verdict'] = {k: ('not computable' if (not v.get('converged')) or not v['controls']['ok'] else ('pass' if v['pass'] else 'fail')) for k, v in rep['gpufe'].items()}
    return rep


if __name__ == '__main__':
    from prov import provenance
    mode, tag = sys.argv[1], sys.argv[2]
    if mode == 'read':
        reps = {t: json.load(open(os.path.join(OUT, f'v15_{t}.json'))) for t in sys.argv[3:]}; legs = {}
        for k in LEGS:
            vv = [r['verdict'].get(k, 'not computable') for r in reps.values()]; legs[k] = 'not computable' if 'not computable' in vv else ('pass' if all(x == 'pass' for x in vv) else 'fail')
        keys = ('A_frame_diff', 'C1_balance', 'C2_lowest_over_Wext', 'C2_lowest_over_D_end', 'C3_err', 'controls')
        res = dict(prov=provenance(), reports={t: dict(kind=r['kind'], params=r['params'], verdict=r['verdict'], febio=r.get('febio'),
                                                       numbers={k: dict({q: v[q] for q in keys if q in v}, B_force_rel=(v.get('B') or {}).get('force_rel'), B_pass=(v.get('B') or {}).get('pass')) for k, v in r['gpufe'].items()}) for t, r in reps.items()}, legs=legs)
        json.dump(res, open(os.path.join(OUT, f'v15_{tag}_readout.json'), 'w'), indent=1); print(json.dumps(res['legs'])); raise SystemExit(0)
    kw = {a.split('=')[0]: float(a.split('=')[1]) for a in sys.argv[3:]}
    rep = (block if mode == 'block' else slide)(tag, **kw); rep['prov'] = provenance(); rep['legs'] = LEGS
    rep['tol'] = dict(slip_mm=TOL_SLIP, energy=TOL_E, objectivity=TOL_OBJ)
    json.dump(rep, open(os.path.join(OUT, f'v15_{tag}.json'), 'w'), indent=1)
    print('febio', rep.get('febio'))
    for k, v in rep['gpufe'].items(): print(k, json.dumps({q: (round(w, 8) if isinstance(w, float) else w) for q, w in v.items()}))
    print('verdict', rep['verdict'])
