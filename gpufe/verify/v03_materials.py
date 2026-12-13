"""V3 (every material is right over the strain range of production): for each material of a deck that has elements, 200
deformation gradients are taken from a solved state of that deck (the integration points of the material's elements:
the 20 most strained ones and 180 spread evenly over the rest by strain), and a one-element FEBio model with the
material's own XML is driven through them (every node prescribed, homogeneous deformation, one F per time step). The
Cauchy stress of FEBio (log file, 12 digits) is compared with the stress gpufe computes for the same input file.
Read-out per material: largest |stress difference| / max(largest |stress component| of that time step, 1e-6 x the largest
stress of the material over its 200 samples), over the 200 steps. The floor in the denominator is needed because the
sample holds undeformed elements (stress 1e-12 MPa): there the rounding of the prescribed displacements (1e-12 MPa) is
the whole stress and a ratio to the step's own stress has no meaning (found in development: 0.63 at a stress of 2e-12
MPa, 1e-12 everywhere else).
Pass: <= 1e-6 for every material (plan threshold). Control per material: the gpufe stress of the same samples with the
first stiffness parameter of the material raised by 1e-4 must differ from FEBio by more than 1e-6 (the read-out can see
a wrong material constant).
Registered use: results/gpufe_verify/v2/GPUFE_V3_PREREGISTRATION.md.
The solved state comes from gpufe (final.pt of verify/v20_window.py), not from the FEBio plot file as the plan first
said: the plot file holds float32 strains, the gpufe state gives the deformation gradients at the integration points
themselves, and the purpose is only to cover the range the solver meets.
usage: CUDA_VISIBLE_DEVICES=n python v03_materials.py <case.feb> <state.pt> [tag]"""
# preflight-env: /opt/tljh/user/bin/python3
import os, sys, copy, subprocess, numpy as np, torch, xml.etree.ElementTree as ET
from prov import provenance, save, OUT
import feb, model as mdl, newton, solver as slv
from paths import FEBIO, MKL
if __name__ != '__main__': raise SystemExit(0)                        # imported (load check): no run


def read_log(p):
    out, t = {}, None
    for line in open(p):
        if line.startswith('*Time'): t = float(line.split('=')[1]); out[t] = []
        elif line[:1].isdigit() and t is not None: out[t].append([float(v) for v in line.split(',')[1:]])
    return {k: np.array(v) for k, v in out.items()}


path, state = sys.argv[1], sys.argv[2]; tag = sys.argv[3] if len(sys.argv) > 3 else 'deck'; NS = 200
m = feb.read(path); s = newton.NewtonSolver(mdl.build(m), dict(verbose=False))
S = torch.load(state, map_location=s.dev); x = S[0]; t_state = S[1]
root = ET.parse(path).getroot(); mat_xml = {int(e.get('id')): e for e in root.find('Material')}
blk_mat = {b['name']: b['mat'] for b in m['blocks']}
HEX = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0], [0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1]], float); TET = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]], float)
WORK = os.path.join(OUT, 'runs', 'v03_' + tag); os.makedirs(WORK, exist_ok=True)
rep = dict(prov=provenance([path], dict(state=os.path.relpath(state, os.path.dirname(OUT)), t_state=t_state, samples=NS)), materials={})


def samples(F):
    """NS deformation gradients (numpy) from F (n, 3, 3): the 20 with the largest |C - I| and the rest evenly by rank."""
    C = F.transpose(1, 2) @ F; e = (C - torch.eye(3, dtype=F.dtype, device=F.device)).flatten(1).norm(dim=1)
    o = torch.argsort(e); n = len(o); top = o[-20:]; rest = o[torch.linspace(0, n - 21, NS - 20, device=F.device).long()] if n > 20 else o[:0]
    idx = torch.cat([rest, top]); return F[idx].cpu().numpy(), e[idx].cpu().numpy()


def deck(fp, Xn, etype, mx, Fs, lc_ids):
    U = np.stack([Xn @ (F - np.eye(3)).T for F in Fs])                       # (NS, nodes, 3)
    L = ['<?xml version="1.0" encoding="ISO-8859-1"?>', '<febio_spec version="2.5">', '<Module type="solid"/>',
         f'<Control><time_steps>{NS}</time_steps><step_size>1</step_size><max_refs>15</max_refs><max_ups>0</max_ups><dtol>1e-6</dtol><etol>1e-8</etol>'
         '<rtol>0</rtol><lstol>0.9</lstol><analysis type="static"/></Control>', '<Material>' + mx + '</Material>', '<Geometry><Nodes>']
    L += [f'<node id="{i + 1}">{v[0]:.12g},{v[1]:.12g},{v[2]:.12g}</node>' for i, v in enumerate(Xn)]
    L += ['</Nodes>', f'<Elements type="{etype}" mat="1" name="part"><elem id="1">' + ','.join(str(i + 1) for i in range(len(Xn))) + '</elem></Elements>']
    L += [f'<NodeSet name="n{i + 1}"><node id="{i + 1}"/></NodeSet>' for i in range(len(Xn))]
    L.append('</Geometry><Boundary>'); lcs = []; nid = len(lc_ids)          # FEBio 2.5 wants the load curve ids 1, 2, ... without a gap
    for i in range(len(Xn)):
        for d, c in enumerate('xyz'):
            nid += 1; L.append(f'<prescribe bc="{c}" node_set="n{i + 1}"><scale lc="{nid}">1</scale><relative>0</relative></prescribe>')
            lcs.append(f'<loadcurve id="{nid}" type="linear"><point>0,0</point>' + ''.join(f'<point>{k + 1},{U[k, i, d]:.15g}</point>' for k in range(NS)) + '</loadcurve>')
    L.append('</Boundary><LoadData>' + ''.join(f'<loadcurve id="{i}" type="linear"><point>0,1</point><point>{NS},1</point></loadcurve>' for i in lc_ids) + ''.join(lcs) + '</LoadData>')
    L.append('<Output><logfile><element_data data="sx;sy;sz;sxy;syz;sxz" file="stress.txt" delim=",">1</element_data></logfile></Output></febio_spec>')
    open(fp, 'w').write('\n'.join(L))


for g in s.groups:
    Fg = torch.einsum('eni,egnj->egij', x[g.conn], g.G)                      # deformation gradient at the integration points
    for name, off, n, eid in g.blocks:
        mid = blk_mat[name]; key = f"mat {mid} {m['mats'][mid]['name']} ({g.etype} {g.kind})"
        if key in rep['materials']: Fprev = rep['materials'][key].pop('_F'); Fall = torch.cat([Fprev, Fg[off:off + n].reshape(-1, 3, 3)])
        else: Fall = Fg[off:off + n].reshape(-1, 3, 3)
        rep['materials'][key] = dict(_F=Fall, mid=mid, etype=g.etype, elements=rep['materials'].get(key, {}).get('elements', 0) + n)
for key, r in rep['materials'].items():
    Fs, e = samples(r.pop('_F')); mid = r.pop('mid'); el = copy.deepcopy(mat_xml[mid]); el.set('id', '1')
    lc_ids = sorted({int(a.get('lc')) for a in el.iter() if a.get('lc')})        # prestrain ramp curve: constant 1 (fully ramped, as at the state)
    for a in el.iter():                                                         # renumber the material's curves to 1, 2, ...
        if a.get('lc'): a.set('lc', str(lc_ids.index(int(a.get('lc'))) + 1))
    lc_ids = list(range(1, len(lc_ids) + 1))
    d = os.path.join(WORK, f'mat{mid}'); os.makedirs(d, exist_ok=True); fp = os.path.join(d, 'case.feb')
    deck(fp, HEX if r['etype'] == 'hex8' else TET, r['etype'], ET.tostring(el, encoding='unicode'), Fs, lc_ids)
    subprocess.run([FEBIO, '-i', 'case.feb', '-silent'], cwd=d, capture_output=True, env=dict(os.environ, LD_LIBRARY_PATH=MKL, OMP_NUM_THREADS='1'))
    ok = 'N O R M A L   T E R M I N A T I O N' in open(os.path.join(d, 'case.log')).read(); Sf = read_log(os.path.join(d, 'stress.txt'))
    def gpu_stress(path_):
        mm = feb.read(path_); ss = slv.Solver(mdl.build(mm), dict(verbose=False)); ss._step_setup(mm['steps'][0], 0.0, float(NS)); out = []
        for k in range(1, NS + 1):
            ss.t = float(k); ss._update_fixed_val(); f, sig = ss.internal(ss.fixed_val.clone(), want_stress=True)
            Sg = list(sig.values())[0].cpu().numpy(); out.append(np.c_[Sg[:, 0, 0], Sg[:, 1, 1], Sg[:, 2, 2], Sg[:, 0, 1], Sg[:, 1, 2], Sg[:, 0, 2]])
        return out
    Sv = gpu_stress(fp); scs = [float(np.abs(Sf[float(k)]).max()) for k in range(1, NS + 1)]; floor = 1e-6 * max(scs)
    errs = [float(np.abs(Sv[k - 1] - Sf[float(k)]).max() / max(scs[k - 1], floor)) for k in range(1, NS + 1)]
    # control: first stiffness parameter of the material + 1e-4 (gpufe only), against the same FEBio stress
    el2 = copy.deepcopy(el); par = next(a for a in el2.iter() if a.tag not in ('density',) and len(a) == 0 and a.text and a.text.strip().replace('.', '', 1).replace('e-', '', 1).replace('e+', '', 1).isdigit() and float(a.text) > 0)
    par.text = repr(float(par.text) * 1.0001); fc = os.path.join(d, 'control.feb'); deck(fc, HEX if r['etype'] == 'hex8' else TET, r['etype'], ET.tostring(el2, encoding='unicode'), Fs, lc_ids)
    Sc = gpu_stress(fc); cerr = max(float(np.abs(Sc[k - 1] - Sf[float(k)]).max() / max(scs[k - 1], floor)) for k in range(1, NS + 1))
    r.update(control_parameter=par.tag, control_rel=cerr, control_ok=bool(cerr > 1e-6), denominator_floor=floor)
    r['per_step'] = [[sc_, er_] for sc_, er_ in zip(scs, errs)]
    r.update(febio_normal=ok, worst_rel=max(errs), median_rel=float(np.median(errs)), strain_measure_range=[float(e.min()), float(e.max())],
             stress_scale_range=[min(scs), max(scs)], passed=bool(ok and max(errs) <= 1e-6 and cerr > 1e-6))
    print(f"{key:52s} elements {r['elements']:6d} |C-I| {e.min():.1e}..{e.max():.1e} stress {min(scs):.2e}..{max(scs):.2e} worst rel {max(errs):.2e} control ({par.tag} + 1e-4) {cerr:.2e} {'PASS' if r['passed'] else 'FAIL'}", flush=True)
rep['PASS'] = all(r['passed'] for r in rep['materials'].values()); rep['worst_rel'] = max(r['worst_rel'] for r in rep['materials'].values())
rep['control_min'] = min(r['control_rel'] for r in rep['materials'].values())
print('saved', save('v03_materials_' + tag, rep), 'PASS', rep['PASS'])
