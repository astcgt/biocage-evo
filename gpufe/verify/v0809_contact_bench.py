"""Plan items V8 (contact patch test) and V9 (Hertz line contact): frictionless contact against an exact solution.

Own decks (FEBio format 2.5, the only format the reader accepts), FEBio 4 and gpufe (NewtonSolver) on the same deck.

patch  Two stacked blocks of the same footprint (4 x 4 x 2 mm each), meshes that do not match at the interface (lower n_l x n_l,
       upper n_u x n_u; upper = slave, one pass). All nodes held in x and y, base held in z, top face pushed down: the exact
       solution is a uniform stress szz. Number: dev = max over the elements of |szz_e - mean| / |mean| (Taylor & Papadopoulos
       1991: a uniform stress must pass the interface unchanged). Control: the same deck with matching meshes (n_u = n_l);
       FEBio must give the uniform stress there (deck valid), and a law passes only if it passes on both decks.
       master=kuhn: the lower block is tet4 (six per cell, conforming), so the master facets are triangles (the bone side of the
       production decks). master=tet (five per cell) is NOT a conforming mesh: it was used by the registered deck reg_patch_t1,
       which is void for that reason; kept only so that the report can be reproduced.
       master=hex: quadrilateral master facets (gpufe splits each into two triangles).
hertz  A rigid cylinder (radius R, all its nodes prescribed) pressed on an elastic block in plane strain (all nodes held in y).
       Slave = block top (fine, flat), master = cylinder, one pass. Each solver is compared with the Hertz solution at its own
       load P' (force per length): a = sqrt(4 P' R / (pi E*)), p0 = 2 P' / (pi a), E* = E / (1 - v^2).
       Numbers: peak = max sampled pressure / p0 - 1; width = (loaded length / 2 - a) in units of the element size h.
       Load: reaction of the prescribed cylinder nodes (FEBio writes no reaction for fixed nodes).
       Sampling: FEBio = 'contact pressure' of the slave facets; gpufe = nodal contact force (= internal force of the free
       surface nodes at equilibrium) / tributary area.

Legs of gpufe (opts of NewtonSolver; everything not named is the shipped default):
  shipped       {}                                          node rule, rounding 0.005 mm (static), absolute floor 0.05 N
  nodes_wide    res_abs='deck'                              node rule, rounding 0.005 mm
  nodes         res_abs='deck', contact_delta=1e-5          node rule, rounding as in the dynamic production steps
  gauss_master  + contact_points='gauss'                    integration points, master normal
  gauss_slave   + contact_normal='slave'                    integration points, slave normal
res_abs='deck' = FEBio's own floor (min_residual of the deck); the shipped floor of 0.05 N is plan item V6, not tested here.
The slave facets are flat and normal to z, so auto_penalty_modulus 'exact' (default) and 'febio' give the same penalty.

usage: v0809_contact_bench.py patch <tag> [nl=4 nu=5 d=0.02 E=400 v=0.3 pen=1 master=hex|kuhn|tet]
       v0809_contact_bench.py hertz <tag> [R=50 d=0.012 h=0.0625 E=400 v=0.3 pen=10 b=10]
       v0809_contact_bench.py read  <prefix> <judged report tags ...> [desc=<tag>,<tag>]   -> v0809_<prefix>_readout.json
       v0809_contact_bench.py meshcheck <tag> [nl=3]                 (FEBio only: is the tet block a valid mesh?)
       febio_only=1 on a patch / hertz line: FEBio alone (facts for choosing the decks; no gpufe run)
out:   results/gpufe_verify/v2/v0809_<tag>.json
"""
import os, sys, json, math, subprocess, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); G = os.path.dirname(HERE); ROOT = os.path.dirname(G)
sys.path.insert(0, G); sys.path.insert(0, HERE)
OUT = os.path.join(ROOT, 'results/gpufe_verify/v2')
TOL_PATCH, TOL_CTL, TOL_PEAK, TOL_WIDTH, P_MIN = 0.01, 1e-3, 0.05, 1.0, 0.02      # frozen in the registration
ONLY_FEBIO = False                                                         # facts mode: FEBio alone, no gpufe run (used to choose the decks before a registration)
LEGS = dict(shipped=dict(), nodes_wide=dict(res_abs='deck'), nodes=dict(res_abs='deck', contact_delta=1e-5),
            gauss_master=dict(res_abs='deck', contact_delta=1e-5, contact_points='gauss'),
            gauss_slave=dict(res_abs='deck', contact_delta=1e-5, contact_points='gauss', contact_normal='slave'))


def grid(gx, gy, gz):
    nx, ny, nz = len(gx) - 1, len(gy) - 1, len(gz) - 1
    X = np.array([[x, y, z] for z in gz for y in gy for x in gx]); i_ = lambda i, j, k: k * (ny + 1) * (nx + 1) + j * (nx + 1) + i
    H = [[i_(i, j, k), i_(i + 1, j, k), i_(i + 1, j + 1, k), i_(i, j + 1, k), i_(i, j, k + 1), i_(i + 1, j, k + 1), i_(i + 1, j + 1, k + 1), i_(i, j + 1, k + 1)]
         for k in range(nz) for j in range(ny) for i in range(nx)]
    return X, np.array(H)


KUHN = ((0, 1, 2, 6), (0, 1, 5, 6), (0, 3, 2, 6), (0, 3, 7, 6), (0, 4, 5, 6), (0, 4, 7, 6))


def kuhn_tets(X, H):
    """six tetrahedra per hexahedron around the diagonal 0-6 (Kuhn): the face diagonals of neighbouring cells match, so the mesh is
    conforming. (gate1_patch.tets_from_hexes uses five tetrahedra with one orientation: neighbouring cells then do NOT share their
    face diagonals; a block of it alone, without contact, does not give a uniform stress. Found 2026-12-14.)"""
    T = []
    for h in H:
        for q in KUHN:
            tt = [h[i] for i in q]; P = X[tt]
            if np.linalg.det(np.c_[P[1] - P[0], P[2] - P[0], P[3] - P[0]]) < 0: tt[1], tt[2] = tt[2], tt[1]
            T.append(tt)
    return np.array(T)


def deck(path, X, parts, mats, sets, fixes, presc, master, slave, pen, steps=10):
    ids = lambda a: ''.join(f'<node id="{i + 1}"/>' for i in a)
    L = ['<?xml version="1.0" encoding="ISO-8859-1"?>', '<febio_spec version="2.5">', '<Module type="solid"/>',
         f'<Control><time_steps>{steps}</time_steps><step_size>{1.0 / steps:.12g}</step_size><max_refs>25</max_refs><max_ups>0</max_ups>'
         '<dtol>1e-5</dtol><etol>1e-6</etol><rtol>0</rtol><lstol>0.9</lstol><min_residual>1e-20</min_residual><analysis type="static"/></Control>',
         '<Material>' + ''.join(mats) + '</Material>', '<Geometry><Nodes>']
    L += [f'<node id="{i + 1}">{x[0]:.12g},{x[1]:.12g},{x[2]:.12g}</node>' for i, x in enumerate(X)]; L.append('</Nodes>'); e0 = 0
    for name, mat, Hx in parts:
        L += [f'<Elements type="{"tet4" if len(Hx[0]) == 4 else "hex8"}" mat="{mat}" name="{name}">'] + [f'<elem id="{e0 + i + 1}">' + ','.join(str(v + 1) for v in e) + '</elem>' for i, e in enumerate(Hx)] + ['</Elements>']; e0 += len(Hx)
    L += [f'<NodeSet name="{k}">' + ids(v) + '</NodeSet>' for k, v in sets.items()]
    for nm, F in (('master', master), ('slave', slave)):
        L.append(f'<Surface name="{nm}">' + ''.join(f'<{"tri3" if len(f) == 3 else "quad4"} id="{k + 1}">' + ','.join(str(v + 1) for v in f) + f'</{"tri3" if len(f) == 3 else "quad4"}>' for k, f in enumerate(F)) + '</Surface>')
    L += ['<SurfacePair name="pair"><master surface="master"/><slave surface="slave"/></SurfacePair>', '</Geometry><Boundary>']
    L += [f'<fix bc="{bc}" node_set="{s}"/>' for bc, s in fixes]
    L += [f'<prescribe bc="{bc}" node_set="{s}"><scale lc="1">{val:.12g}</scale><relative>0</relative></prescribe>' for bc, s, val in presc]
    L += [f'</Boundary><Contact><contact type="sliding-elastic" name="c" surface_pair="pair"><laugon>0</laugon><penalty>{pen:.12g}</penalty>'
          '<auto_penalty>1</auto_penalty><two_pass>0</two_pass><search_tol>0.01</search_tol><search_radius>1.0</search_radius>'
          '<symmetric_stiffness>0</symmetric_stiffness><tension>0</tension><fric_coeff>0</fric_coeff></contact></Contact>',
          '<LoadData><loadcurve id="1" type="linear"><point>0,0</point><point>1,1</point></loadcurve></LoadData>',
          '<Output><plotfile type="febio"><var type="displacement"/><var type="stress"/><var type="contact pressure"/></plotfile><logfile>'
          '<node_data data="Rz" file="react.txt" delim=",">' + ','.join(str(i + 1) for i in sets['react']) + '</node_data>'
          '<element_data data="sz" file="sz.txt" delim=",">' + ','.join(str(i + 1) for i in range(e0)) + '</element_data></logfile></Output></febio_spec>']
    open(path, 'w').write('\n'.join(L))


def run_febio(d):
    from paths import FEBIO, MKL
    subprocess.run([FEBIO, '-i', 'case.feb', '-silent'], cwd=d, capture_output=True, env=dict(os.environ, LD_LIBRARY_PATH=MKL, OMP_NUM_THREADS='1'))
    return 'N O R M A L   T E R M I N A T I O N' in open(os.path.join(d, 'case.log')).read()


def log_last(path):
    from gate1_patch import read_log
    b = read_log(path); t = max(b); return t, b[t][:, 0]


def run_gpufe(fp, opts, X, react, measure):
    if ONLY_FEBIO: return dict(converged=False, skipped=True)
    import torch, feb, model as mdl, newton, contact
    d0 = contact.DELTA
    try:
        s = newton.NewtonSolver(mdl.build(feb.read(fp)), dict(verbose=False, log_every=0, **opts)); hist = s.run()
        x = s.x; conv = bool(all(r['converged'] for r in hist)) and abs(s.t - 1.0) < 1e-9
        fi, sig = s.internal(x, want_stress=True); r = s.residual(x).cpu().numpy(); fi = fi.cpu().numpy()
        sz = np.concatenate([sig[id(g)][:, 2, 2].cpu().numpy() for g in s.groups]); zc = np.vstack([X[g.conn.cpu().numpy()].mean(1) for g in s.groups])
        out = dict(converged=conv, t_end=float(s.t), increments=len(hist), iterations=int(sum(r_['iters'] for r_ in hist)),
                   rounding=float(contact.DELTA), Rz=float(r[react, 2].sum()))
        out.update(measure(sz=sz, zc=zc, fz=fi[:, 2], Rz=out['Rz']))
        return out
    except Exception as e:
        return dict(converged=False, error=type(e).__name__ + ': ' + str(e)[:300])
    finally:
        contact.DELTA = d0


def patch(tag, nl=4, nu=5, d=0.02, E=400.0, v=0.3, pen=1.0, master='hex'):
    nl, nu = int(nl), int(nu); rep = dict(case='patch', params=dict(nl=nl, nu=nu, d=d, E=E, v=v, pen=pen, master=master), tol=dict(dev=TOL_PATCH, control=TOL_CTL), runs={})
    for name, n_up in (('test', nu), ('control', nl)):
        dd = os.path.join(OUT, 'runs', f'v0809_{tag}', name); os.makedirs(dd, exist_ok=True); fp = os.path.join(dd, 'case.feb')
        Xa, Ha = grid(*(np.linspace(0, L, n + 1) for L, n in ((4, nl), (4, nl), (2, 2)))); Xb, Hb = grid(*(np.linspace(0, L, n + 1) for L, n in ((4, n_up), (4, n_up), (2, 2))))
        Xb = Xb + [0, 0, 2.0]; X = np.vstack([Xa, Xb]); Hb = Hb + len(Xa)
        base = np.where(X[:len(Xa), 2] < 1e-9)[0]; top = len(Xa) + np.where(Xb[:, 2] > 4 - 1e-9)[0]
        mf = [[h[4], h[5], h[6], h[7]] for h in Ha if all(X[h[4:8], 2] > 2 - 1e-9)]
        if master in ('tet', 'kuhn'):                                      # lower block of tet4: the master facets are triangles (as the bone side of the production decks)
            from gate1_patch import tets_from_hexes                         # 'tet': five per cell, NOT conforming (kept: the registered deck reg_patch_t1, void); 'kuhn': conforming
            Ha = (tets_from_hexes if master == 'tet' else kuhn_tets)(X, Ha); mf = []
            for q in Ha:
                for f in ((0, 1, 2), (0, 1, 3), (0, 2, 3), (1, 2, 3)):
                    f = [q[i] for i in f]
                    if all(X[f, 2] > 2 - 1e-9): mf.append(f if np.cross(X[f[1]] - X[f[0]], X[f[2]] - X[f[0]])[2] > 0 else [f[0], f[2], f[1]])
        sf = [[h[0], h[3], h[2], h[1]] for h in Hb if all(X[h[0:4], 2] < 2 + 1e-9)]
        mat = f'<material id="1" name="m" type="neo-Hookean"><density>1</density><E>{E:.12g}</E><v>{v:.12g}</v></material>'
        deck(fp, X, [('lower', 1, Ha), ('upper', 1, Hb)], [mat], dict(all=np.arange(len(X)), base=base, top=top, react=top), [('x,y', 'all'), ('z', 'base')], [('z', 'top', -d)], mf, sf, pen)
        def measure(sz, zc, fz, Rz):
            pm = -abs(Rz) / 16.0                                            # mean szz from the top reaction (compressive: negative)
            lay = dict(lower_top=(zc[:, 2] > 1) & (zc[:, 2] < 2), upper_bottom=(zc[:, 2] > 2) & (zc[:, 2] < 3))
            return dict(mean_szz=float(pm), szz_min=float(sz.min()), szz_max=float(sz.max()), dev=float(np.abs(sz / pm - 1).max()), dev_lower=float(np.abs(sz[zc[:, 2] < 2] / pm - 1).max()), dev_upper=float(np.abs(sz[zc[:, 2] > 2] / pm - 1).max()),
                        **{'dev_' + k: float(np.abs(sz[m] / pm - 1).max()) for k, m in lay.items()})
        ok = run_febio(dd); fe = dict(normal_termination=ok)
        if ok:
            t, Rz = log_last(os.path.join(dd, 'react.txt')); _, sz = log_last(os.path.join(dd, 'sz.txt')); 
            fe.update(t_end=t, Rz=float(Rz.sum()), **measure(sz, np.vstack([X[Ha].mean(1), X[Hb].mean(1)]), None, float(Rz.sum())))
        rep['runs'][name] = dict(febio=fe, gpufe={k: run_gpufe(fp, o, X, top, measure) for k, o in LEGS.items()})
    return rep


def hertz(tag, R=50.0, d=0.012, h=0.0625, E=400.0, v=0.3, pen=10.0, b=10.0):
    W, Hh, fine = 10.0, 10.0, 2.0                                          # block half width, height, half width of the fine zone
    def grade(a, n): return a + (W - a) * (np.geomspace(1, 30, n + 1) - 1) / 29           # element size grows 30 times from the fine zone to the edge
    xf = np.arange(-fine, fine + h / 2, h); xo = grade(fine, 14)[1:]; gx = np.concatenate([-xo[::-1], xf, xo])
    zt = np.arange(0, 1.0 + h / 2, h); zo = (1.0 + (Hh - 1.0) * (np.geomspace(1, 30, 13) - 1) / 29)[1:]; gz = Hh - np.concatenate([zt, zo])[::-1]
    Xa, Ha = grid(gx, [0, b], gz)
    hc = 1.28 * h; xm = fine * 1.5; th = np.arcsin(np.arange(-xm, xm + hc / 2, hc) / R); t = 0.5     # cylinder: other element size than the block
    Xc = np.array([[(R - k * t) * math.sin(a), y, Hh + R - (R - k * t) * math.cos(a)] for k in (0, 1) for y in (0, b) for a in th]); n1 = len(th)
    i_ = lambda i, j, k: k * 2 * n1 + j * n1 + i
    Hc = np.array([[i_(i, 0, 0), i_(i + 1, 0, 0), i_(i + 1, 1, 0), i_(i, 1, 0), i_(i, 0, 1), i_(i + 1, 0, 1), i_(i + 1, 1, 1), i_(i, 1, 1)] for i in range(n1 - 1)]) + len(Xa)
    X = np.vstack([Xa, Xc]); cyl = np.arange(len(Xa), len(X)); base = np.where(Xa[:, 2] < 1e-9)[0]; topn = np.where(Xa[:, 2] > Hh - 1e-9)[0]
    sf = [[q[4], q[5], q[6], q[7]] for q in Ha if all(X[q[4:8], 2] > Hh - 1e-9)]; mf = [[q[0], q[3], q[2], q[1]] for q in Hc]
    dd = os.path.join(OUT, 'runs', f'v0809_{tag}'); os.makedirs(dd, exist_ok=True); fp = os.path.join(dd, 'case.feb')
    mats = [f'<material id="1" name="m" type="neo-Hookean"><density>1</density><E>{E:.12g}</E><v>{v:.12g}</v></material>',
            f'<material id="2" name="c" type="neo-Hookean"><density>1</density><E>{1000 * E:.12g}</E><v>0.3</v></material>']
    deck(fp, X, [('block', 1, Ha), ('cyl', 2, Hc)], mats, dict(all=np.arange(len(X)), base=base, cyl=cyl, react=cyl), [('y', 'all'), ('x,z', 'base'), ('x', 'cyl')], [('z', 'cyl', -d)], mf, sf, pen)
    Es = E / (1 - v * v); xs = np.unique(np.round(X[topn, 0], 9)); trib = np.concatenate([[xs[1] - xs[0]], xs[2:] - xs[:-2], [xs[-1] - xs[-2]]]) / 2
    def against(xp, p, w, P):                                               # samples at xp with pressure p and length w; load per length P
        a = math.sqrt(4 * P * R / (math.pi * Es)); p0 = 2 * P / (math.pi * a); on = p > P_MIN * p0; ph = p0 * np.sqrt(np.clip(1 - (xp / a) ** 2, 0, None)); ins = np.abs(xp) < a
        return dict(P_per_length=float(P), a_hertz=float(a), p0_hertz=float(p0), a_over_h=float(a / h), p_max=float(p.max()), peak=float(p.max() / p0 - 1),
                    a_num=float(w[on].sum() / 2), width_in_h=float((w[on].sum() / 2 - a) / h), profile_rms=float(np.sqrt(np.mean(((p - ph)[ins] / p0) ** 2))),
                    load_from_pressure=float((p * w).sum() / P - 1), strain_scale=float(a / R))
    def measure(sz, zc, fz, Rz):
        f = np.array([np.abs(fz[topn][np.abs(X[topn, 0] - x) < 1e-7]).sum() for x in xs]); return against(xs, f / (b * trib), trib, abs(Rz) / b)
    ok = run_febio(dd); fe = dict(normal_termination=ok)
    if ok:
        sys.path.insert(0, os.path.join(os.path.dirname(ROOT), 'biocage_simulation_test_oct2026', 'scripts'))
        from common import xplt
        pl = xplt.read(os.path.join(dd, 'case.xplt')); st = pl['states'][-1]; sid = {v_: k for k, v_ in pl['surfaces'].items()}['slave']
        pr = np.asarray(st['face']['contact pressure'][sid]).reshape(-1); F = np.asarray(sf); t_, Rz = log_last(os.path.join(dd, 'react.txt'))
        fe.update(t_end=float(st['time']), Rz=float(Rz.sum()), **against(X[F][:, :, 0].mean(1), pr, np.ptp(X[F][:, :, 0], axis=1), abs(Rz.sum()) / b))
    rep = dict(case='hertz', params=dict(R=R, d=d, h=h, E=E, v=v, pen=pen, b=b), tol=dict(peak=TOL_PEAK, width_in_h=TOL_WIDTH, p_min=P_MIN), mesh=dict(nodes=len(X), block_elements=len(Ha), cylinder_elements=len(Hc), h_cylinder=hc),
               runs=dict(test=dict(febio=fe, gpufe={k: run_gpufe(fp, o, X, cyl, measure) for k, o in LEGS.items()})))
    return rep


def meshcheck(tag, nl=3):
    """is the tet4 block of the patch deck a valid mesh? (1) every interior triangle belongs to two tetrahedra: the boundary then has
    two triangles per boundary quadrilateral; (2) FEBio on the block alone (no contact, same constraints, top face pushed down)
    gives a uniform szz. For both splitters: 'tet' (gate1_patch.tets_from_hexes, five per cell) and 'kuhn' (six per cell)."""
    import collections
    from gate1_patch import tets_from_hexes, read_log
    from paths import FEBIO, MKL
    nl = int(nl); X, H = grid(*(np.linspace(0, L, n + 1) for L, n in ((4, nl), (4, nl), (2, 2)))); out = dict(case='meshcheck', params=dict(nl=nl), splitters={})
    base = np.where(X[:, 2] < 1e-9)[0]; top = np.where(X[:, 2] > 2 - 1e-9)[0]; ids = lambda a: ''.join(f'<node id="{i + 1}"/>' for i in a)
    for name, fn in (('tet', tets_from_hexes), ('kuhn', kuhn_tets)):
        T = fn(X, H); cnt = collections.Counter(tuple(sorted(q[list(f)])) for q in T for f in ((0, 1, 2), (0, 1, 3), (0, 2, 3), (1, 2, 3)))
        dd = os.path.join(OUT, 'runs', f'v0809_{tag}', name); os.makedirs(dd, exist_ok=True)
        L = ['<?xml version="1.0" encoding="ISO-8859-1"?>', '<febio_spec version="2.5">', '<Module type="solid"/>',
             '<Control><time_steps>10</time_steps><step_size>0.1</step_size><max_refs>25</max_refs><max_ups>0</max_ups><dtol>1e-5</dtol><etol>1e-6</etol><rtol>0</rtol><lstol>0.9</lstol><analysis type="static"/></Control>',
             '<Material><material id="1" name="m" type="neo-Hookean"><density>1</density><E>400</E><v>0.3</v></material></Material>', '<Geometry><Nodes>']
        L += [f'<node id="{i + 1}">{x[0]:.12g},{x[1]:.12g},{x[2]:.12g}</node>' for i, x in enumerate(X)] + ['</Nodes>', '<Elements type="tet4" mat="1" name="b">']
        L += [f'<elem id="{i + 1}">' + ','.join(str(v + 1) for v in e) + '</elem>' for i, e in enumerate(T)] + ['</Elements>']
        L += [f'<NodeSet name="all">{ids(range(len(X)))}</NodeSet>', f'<NodeSet name="base">{ids(base)}</NodeSet>', f'<NodeSet name="top">{ids(top)}</NodeSet>', '</Geometry><Boundary>',
              '<fix bc="x,y" node_set="all"/>', '<fix bc="z" node_set="base"/>', '<prescribe bc="z" node_set="top"><scale lc="1">-0.015</scale><relative>0</relative></prescribe>', '</Boundary>',
              '<LoadData><loadcurve id="1" type="linear"><point>0,0</point><point>1,1</point></loadcurve></LoadData>',
              '<Output><logfile><element_data data="sz" file="sz.txt" delim=",">' + ','.join(str(i + 1) for i in range(len(T))) + '</element_data></logfile></Output></febio_spec>']
        open(os.path.join(dd, 'case.feb'), 'w').write('\n'.join(L)); ok = run_febio(dd); b = read_log(os.path.join(dd, 'sz.txt')); sz = b[max(b)][:, 0]
        nb = sum(1 for v in cnt.values() if v == 1); want = 2 * (2 * nl * nl + 4 * nl * 2); dev = float(np.abs(sz / sz.mean() - 1).max())
        out['splitters'][name] = dict(tets=len(T), per_cell=len(T) / len(H), boundary_triangles=nb, boundary_triangles_of_a_conforming_mesh=want, faces_in_more_than_two=sum(1 for v in cnt.values() if v > 2),
                                      febio_normal=ok, block_alone_dev=dev, valid=bool(nb == want and ok and dev <= TOL_CTL))
    return out


def verdict(rep):
    """per solver and leg: 'pass' / 'fail' / 'not computable' (a gate failed)."""
    T = rep['runs']['test']; rows = dict(febio=T['febio'], **T['gpufe']); out = {}
    for k, r in rows.items():
        if r.get('skipped'): out[k] = 'not run'; continue
        done = r.get('normal_termination', r.get('converged', False)) and abs(r.get('t_end', 0) - 1) < 1e-6
        if rep['case'] == 'patch':
            c = rep['runs']['control']; cr = c['febio'] if k == 'febio' else c['gpufe'][k]; cdone = cr.get('normal_termination', cr.get('converged', False))
            valid = c['febio'].get('normal_termination', False) and c['febio'].get('dev', 1) <= TOL_CTL     # deck and number valid: FEBio on matching meshes gives the uniform stress
            out[k] = 'not computable' if not (done and cdone and valid) else ('pass' if max(r['dev'], cr['dev']) <= TOL_PATCH else 'fail')   # a law must pass with matching meshes too
        else:
            out[k] = 'not computable' if not done else ('pass' if abs(r['peak']) <= TOL_PEAK and abs(r['width_in_h']) <= TOL_WIDTH else 'fail')
    if rep['case'] == 'hertz' and out['febio'] != 'pass': out = {k: (v_ if k == 'febio' or v_ == 'not run' else 'not computable') for k, v_ in out.items()}   # deck not shown to be valid
    return out


if __name__ == '__main__':
    from prov import provenance
    mode, tag = sys.argv[1], sys.argv[2]
    if mode == 'read':                                                     # judged reports first; 'desc=<tag>,<tag>' = reports that are shown and not judged
        desc = [x for a in sys.argv[3:] if a.startswith('desc=') for x in a[5:].split(',')]; judged = [a for a in sys.argv[3:] if not a.startswith('desc=')]
        reps = {t: json.load(open(os.path.join(OUT, f'v0809_{t}.json'))) for t in judged}; res = dict(prov=provenance(), reports=judged, described=desc, items={})
        res['described_numbers'] = {t: json.load(open(os.path.join(OUT, f'v0809_{t}.json')))['runs'] for t in desc}
        for item, case in (('V8', 'patch'), ('V9', 'hertz')):
            rs = {t: r['verdict'] for t, r in reps.items() if r['case'] == case}; legs = {}
            for k in ['febio'] + list(LEGS):
                v_ = [r[k] for r in rs.values()]; legs[k] = 'not computable' if (not v_ or 'not computable' in v_) else ('pass' if all(x == 'pass' for x in v_) else 'fail')
            res['items'][item] = dict(reports=rs, legs=legs)
        json.dump(res, open(os.path.join(OUT, f'v0809_{tag}_readout.json'), 'w'), indent=1); print(json.dumps(res['items'], indent=1)); raise SystemExit(0)
    if mode == 'meshcheck':
        rep = meshcheck(tag, **{a.split('=')[0]: float(a.split('=')[1]) for a in sys.argv[3:]}); rep['prov'] = provenance()
        json.dump(rep, open(os.path.join(OUT, f'v0809_{tag}.json'), 'w'), indent=1); print(json.dumps(rep['splitters'], indent=1)); raise SystemExit(0)
    kw = {a.split('=')[0]: (a.split('=')[1] if a.split('=')[0] == 'master' else float(a.split('=')[1])) for a in sys.argv[3:]}
    ONLY_FEBIO = bool(kw.pop('febio_only', 0))
    rep = (patch if mode == 'patch' else hertz)(tag, **kw); rep['prov'] = provenance(); rep['legs'] = LEGS; rep['febio_only'] = ONLY_FEBIO; rep['verdict'] = verdict(rep)
    json.dump(rep, open(os.path.join(OUT, f'v0809_{tag}.json'), 'w'), indent=1)
    for nm, run in rep['runs'].items():
        for k, r in dict(febio=run['febio'], **run['gpufe']).items():
            keys = ('dev', 'dev_lower', 'dev_upper', 'mean_szz') if mode == 'patch' else ('P_per_length', 'a_over_h', 'peak', 'width_in_h', 'profile_rms', 'load_from_pressure')
            print(f"{nm:8s} {k:13s} " + (' '.join(f"{q} {r[q]:.5g}" for q in keys if q in r) if 'error' not in r else r['error']) + f" | conv {r.get('converged', r.get('normal_termination'))} it {r.get('iterations', '-')}")
    print('verdict', rep['verdict'])
