"""Controls of V3, V4 and V5b with an injected error of twice the threshold (plan section 2, rule 4: the injection of a
negative control is twice the threshold of the test and the test must catch it). Each read-out is the one of the
registered script; the error is put into the output of the tested code (element forces, spring forces, contact force,
material constants), and the size of the injection is fixed beforehand from the threshold, not from the read-out.
Three rows per case: no injection (must repeat the registered value), 2 x threshold (must be flagged: read-out above
the threshold), 0.5 x threshold (must not be flagged: read-out at or below the threshold).

v4  <case.feb> <registered tag> <tag> [t]   threshold 1e-8. Defects: (a) the x component of every nodal force of a group
    (or of the springs) times 1 + eps, in the fixed frame, in both evaluations: the read-out becomes
    eps |f Q^T M - f M Q^T| / |f| with M = diag(1, 0, 0), so eps = c x 1e-8 / that factor, the factor taken from the
    forces of the unrotated state; (b) net force: every nodal force gets eps |f_node| e_x; (c) net moment: defect (a) on
    the whole model. c = 2 and 0.5.
v5b <tag>                                  threshold 1 %. Defect: the normal force returned by contact.sliding_fn times
    1 + eps for a node that is not in stick, eps = c x 0.01 / (1 - c x 0.01): the spread (max - min) / max between the
    stick and the slip states becomes c x 1 %. Rows without contact force or without a slip state have nothing to
    inject and are counted apart.
v3  <registered tag> <tag>                 threshold 1e-6. Defect: every modulus of the material (E, E1, E2, E3, G12, G23,
    G31, G, k) times 1 + c x 1e-6 in the one-element model of the registered run (results/gpufe_verify/v2/runs/
    v03_<registered tag>/mat*/case.feb); the stress of these materials is linear in the set of moduli, so the stress
    error is c x 1e-6 of the stress. Reference: the FEBio stress file stored by the registered run (FEBio is not run).
Registered use: results/gpufe_verify/v2/GPUFE_CTL2X_PREREGISTRATION.md (run at commit 870170f; this line was added afterwards).
usage: CUDA_VISIBLE_DEVICES=n python v_ctl2x.py v4|v5b|v3 ..."""
# preflight-env: /opt/tljh/user/bin/python3
import os, sys, json, glob, numpy as np, torch, xml.etree.ElementTree as ET
from prov import provenance, save, OUT
import feb, model as mdl, newton, contact, solver as slv
from solver import rotvec_to_R
if __name__ != '__main__': raise SystemExit(0)                        # imported (load check): no run
mode = sys.argv[1]; CS = (2.0, 0.5)
reg = lambda name: json.load(open(os.path.join(OUT, name + '.json')))


def verdict(rows, thr, base_ok):
    """rows: dicts with keys c (2.0 / 0.5) and value. 2 x must be above thr, 0.5 x at or below."""
    hi = [r for r in rows if r['c'] == 2.0]; lo = [r for r in rows if r['c'] == 0.5]
    return dict(n_2x=len(hi), n_2x_flagged=sum(r['value'] > thr for r in hi), n_half=len(lo), n_half_not_flagged=sum(r['value'] <= thr for r in lo),
                base_repeats_registered=bool(base_ok), PASS=bool(base_ok and hi and lo and all(r['value'] > thr for r in hi) and all(r['value'] <= thr for r in lo)))


if mode == 'v4':
    path, regtag, tag = sys.argv[2], sys.argv[3], sys.argv[4]; t_eval = float(sys.argv[5]) if len(sys.argv) > 5 else 5.0; THR = 1e-8
    s = newton.NewtonSolver(mdl.build(feb.read(path)), dict(verbose=False)); s.t = t_eval
    DT = s.x.dtype; dev = s.x.device; torch.manual_seed(3)                                  # the same state as verify/v04_objectivity.py
    X = s.X0; c0 = X.mean(0); L = float((X - c0).norm(dim=1).max()); Xi = (X - c0) / L
    A = torch.eye(3, dtype=DT, device=dev) + 0.1 * (torch.rand(3, 3, dtype=DT, device=dev) - 0.5)
    x = c0 + (Xi @ A.T) * L + 0.02 * L * (Xi ** 2) @ (torch.rand(3, 3, dtype=DT, device=dev) - 0.5).T
    Q = rotvec_to_R(torch.tensor([0.3, -0.5, 0.4], dtype=DT, device=dev) * (np.deg2rad(37) / np.linalg.norm([0.3, -0.5, 0.4])))
    shift = torch.tensor([3.0, -7.0, 11.0], dtype=DT, device=dev); x2 = x @ Q.T + shift
    M = torch.zeros(3, 3, dtype=DT, device=dev); M[0, 0] = 1.0; groups = list(s.groups); rows = []; base = {}

    def internal_of(gs, y):
        s.groups = gs; f = s.internal(y); s.groups = groups; return f

    def gain(f, eps): return f + eps * (f @ M)                                              # defect (a): x component times 1 + eps
    def one(name, f1, f2):
        base[name] = float((f2 - f1 @ Q.T).norm() / f1.norm()); fac = float(((f1 @ Q.T) @ M - (f1 @ M) @ Q.T).norm() / f1.norm())
        for c in CS:
            eps = c * THR / fac; a, b = gain(f1, eps), gain(f2, eps)
            rows.append(dict(row=name, c=c, eps=eps, factor=fac, value=float((b - a @ Q.T).norm() / a.norm())))
    for g in groups: one(f'{g.etype} {g.kind}', internal_of([g], x), internal_of([g], x2))
    if s.spr is not None:
        f1 = torch.zeros_like(x); s.springs_f(x, f1); f2 = torch.zeros_like(x); s.springs_f(x2, f2); one('springs', f1, f2)
    f = s.internal(x2); fs = torch.zeros_like(f); s.springs_f(x2, fs); f = f - fs if s.spr is not None else f
    tot = float(f.abs().sum()); base['net force'] = float(f.sum(0).norm() / tot); base['net moment'] = float(torch.linalg.cross(x2, f, dim=-1).sum(0).norm() / (tot * L))
    ex = torch.zeros(3, dtype=DT, device=dev); ex[0] = 1.0; fn_ = f.norm(dim=1)
    facF = float(fn_.sum() / tot); facM = float(torch.linalg.cross(x2, f @ M, dim=-1).sum(0).norm() / (tot * L))
    for c in CS:
        eps = c * THR / facF; fb = f + eps * fn_[:, None] * ex                              # defect (b)
        rows.append(dict(row='net force', c=c, eps=eps, factor=facF, value=float(fb.sum(0).norm() / float(fb.abs().sum()))))
        eps = c * THR / facM; fb = gain(f, eps)                                              # defect (c)
        rows.append(dict(row='net moment', c=c, eps=eps, factor=facM, value=float(torch.linalg.cross(x2, fb, dim=-1).sum(0).norm() / (float(fb.abs().sum()) * L))))
    R = reg('v04_objectivity_' + regtag); worst = max(base.values())
    base_ok = worst <= THR and abs(worst - R['worst']) <= 0.5 * R['worst']                   # the same state and code: the largest value repeats (rounding level, so within a factor)
    rep = dict(prov=provenance([path], dict(t_eval=t_eval, registered='v04_objectivity_' + regtag)), threshold=THR, base=base, base_worst=worst, registered_worst=R['worst'], rows=rows, **verdict(rows, THR, base_ok))
    for r in rows: print(f"{r['row']:22s} c {r['c']:.1f} eps {r['eps']:.3e} factor {r['factor']:.3f} read-out {r['value']:.3e} {'flagged' if r['value'] > THR else 'not flagged'}")
    print('saved', save('v_ctl2x_v4_' + tag, rep), 'base worst', f'{worst:.2e}', 'registered', f"{R['worst']:.2e}", 'PASS', rep['PASS'])

elif mode == 'v5b':
    tag = sys.argv[2]; THR = 0.01; DT = torch.float64; MU, K = 0.3, 1.0e4                    # the same set-up as verify/v05b_stick_slip_normal.py
    x = torch.tensor([[0.3, 0.3, 0.0], [0, 0, 0], [2, 0, 0], [0, 2, 0], [2, 2, 0]], dtype=DT)
    tri_all = torch.tensor([[1, 2, 3], [2, 4, 3]]); s = torch.tensor([0]); T = tri_all[None]; k = torch.tensor([K], dtype=DT)
    aL = torch.tensor([[0.7, 0.15, 0.15]], dtype=DT); a_tri = tri_all[:1]; ok = torch.tensor([True]); lam = torch.zeros(1, dtype=DT)
    gaps = [-0.004, -0.002, -5.4e-5, 0.0, 5.4e-5, 1e-3, 2.5e-3, 5e-3, 1e-2, 2e-2]; rows = []; base = []; skipped = 0
    for delta in (0.005, 1e-4, 1e-5):
        contact.DELTA = delta
        for g in gaps:
            def force(off, eps=0.0):
                y = x.clone(); y[0, 2] = -g; y[0, 0] = 0.3 + off
                f, fs, fn, stick, gap = contact.sliding_fn(y, s, T, k, 1.0, torch.tensor(MU, dtype=DT), a_tri, aL, ok, 5, lam, tri_all, 0.2, True)
                return float(fn[0]) * (1.0 if bool(stick[0]) else 1.0 + eps), bool(stick[0])   # defect: normal force of a node not in stick times 1 + eps
            fn0, st0 = force(0.0); lim = MU * fn0 / K
            offs = [0.0] + ([lim * c for c in (0.5, 0.999999, 1.000001, 2.0, 100.0)] if fn0 > 0 else [1e-6, 1e-3])
            def spread(eps):
                res = [force(o, eps) for o in offs]; fns = [r[0] for r in res]
                return ((max(fns) - min(fns)) / max(fns) if max(fns) > 0 else 0.0), any(r[1] for r in res) and not all(r[1] for r in res)
            b, mixed = spread(0.0); base.append(b)
            if not (fn0 > 0 and mixed): skipped += 1; continue                               # no contact force or no stick and slip pair: nothing to inject
            for c in CS:
                eps = c * THR / (1.0 - c * THR); rows.append(dict(delta=delta, gap=g, c=c, eps=eps, value=spread(eps)[0]))
    R = reg('v05b_stick_slip_normal_' + sys.argv[3]) if len(sys.argv) > 3 else None
    base_ok = max(base) <= THR and (R is None or max(base) == R['worst_normal_rel_spread'])
    rep = dict(prov=provenance([], dict(mu=MU, k=K, registered=(sys.argv[3] if R else None))), threshold=THR, base_worst=max(base), registered_worst=(R['worst_normal_rel_spread'] if R else None),
               rows_without_injection=skipped, rows=rows, **verdict(rows, THR, base_ok))
    for r in rows: print(f"delta {r['delta']:.0e} gap {r['gap']:+.2e} c {r['c']:.1f} read-out {r['value']:.6f} {'flagged' if r['value'] > THR else 'not flagged'}")
    print('saved', save('v_ctl2x_v5b_' + tag, rep), 'base worst', max(base), 'rows without injection', skipped, 'PASS', rep['PASS'])

elif mode == 'v3':
    regtag, tag = sys.argv[2], sys.argv[3]; THR = 1e-6; NS = 200; MODULI = ('E', 'E1', 'E2', 'E3', 'G12', 'G23', 'G31', 'G', 'k')
    R = reg('v03_materials_' + regtag); WORK = os.path.join(OUT, 'runs', 'v03_' + regtag); rows = []; base = {}; mats = {}

    def read_log(p):
        out, t = {}, None
        for line in open(p):
            if line.startswith('*Time'): t = float(line.split('=')[1]); out[t] = []
            elif line[:1].isdigit() and t is not None: out[t].append([float(v) for v in line.split(',')[1:]])
        return {k_: np.array(v) for k_, v in out.items()}

    def gpu_stress(path_):
        mm = feb.read(path_); ss = slv.Solver(mdl.build(mm), dict(verbose=False)); ss._step_setup(mm['steps'][0], 0.0, float(NS)); out = []
        for k_ in range(1, NS + 1):
            ss.t = float(k_); ss._update_fixed_val(); f, sig = ss.internal(ss.fixed_val.clone(), want_stress=True)
            Sg = list(sig.values())[0].cpu().numpy(); out.append(np.c_[Sg[:, 0, 0], Sg[:, 1, 1], Sg[:, 2, 2], Sg[:, 0, 1], Sg[:, 1, 2], Sg[:, 0, 2]])
        return out
    for d in sorted(glob.glob(os.path.join(WORK, 'mat*')), key=lambda p: int(os.path.basename(p)[3:])):
        mid = int(os.path.basename(d)[3:]); fp = os.path.join(d, 'case.feb'); Sf = read_log(os.path.join(d, 'stress.txt'))   # FEBio stress of the registered run
        scs = [float(np.abs(Sf[float(k_)]).max()) for k_ in range(1, NS + 1)]; floor = 1e-6 * max(scs)
        err = lambda Sv: max(float(np.abs(Sv[k_ - 1] - Sf[float(k_)]).max() / max(scs[k_ - 1], floor)) for k_ in range(1, NS + 1))
        base[mid] = err(gpu_stress(fp)); tree = ET.parse(fp); pars = [a for a in tree.getroot().find('Material').iter() if a.tag in MODULI and len(a) == 0]
        vals = [float(a.text) for a in pars]; mats[mid] = sorted({a.tag for a in pars})
        for c in CS:
            for a, v in zip(pars, vals): a.text = repr(v * (1.0 + c * THR))
            fc = os.path.join(d, f'ctl2x_{c}.feb'); tree.write(fc); rows.append(dict(mat=mid, c=c, moduli=mats[mid], value=err(gpu_stress(fc))))
    regw = sorted(r['worst_rel'] for r in R['materials'].values()); mine = sorted(base.values())
    base_ok = len(regw) == len(mine) and all(abs(a - b) <= 1e-3 * max(a, b) + 1e-13 for a, b in zip(regw, mine)) and max(mine) <= THR
    rep = dict(prov=provenance([], dict(registered='v03_materials_' + regtag, febio_run=False)), threshold=THR, base={str(k_): v for k_, v in base.items()}, registered_worst=regw, rows=rows, **verdict(rows, THR, base_ok))
    for r in rows: print(f"mat {r['mat']:3d} {','.join(r['moduli']):24s} c {r['c']:.1f} read-out {r['value']:.4e} {'flagged' if r['value'] > THR else 'not flagged'}  (no injection {base[r['mat']]:.2e})")
    print('saved', save('v_ctl2x_v3_' + tag, rep), 'PASS', rep['PASS'])
