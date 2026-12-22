"""V2a (same internal forces for the same state): a state that FEBio solved is given to gpufe as it is, and the two codes
must compute the same stresses and the same assembled forces from it.

What: FEBio runs a copy of a production deck that asks for three more log records (node positions, element stresses,
      reaction forces; FEBio prints log values with 12 digits). For every output time of that run gpufe takes the
      printed node positions and computes
        A  the Cauchy stress of every element, as the plain mean over its integration points (what FEBio's log record
           holds), per element block:  max |difference| / max |stress component of the block|;
        B  the force and the moment (about the body's position) that the deformable elements and the springs put on the
           driven rigid body, against FEBio's own rigid force record:  |difference| / |FEBio value|.
      Noise floor of each read-out: the same gpufe computation with the node positions changed in the 12th digit
      (three seeds), against the unchanged one.
      Control: gpufe with the first stiffness parameter of one material times 1.001 must be read as a failure.
Why:  plan item V2a. V3 tested each material law on one element with a homogeneous deformation; this item tests the
      whole chain on the real mesh (element geometry, integration, prestrain state, assembly, springs).
How:  the stress per integration point is taken from the kernel's own first Piola-Kirchhoff stress P (captured at the
      kernel's call of assemble) as P F^T / J; gpufe's own stress output is a volume-weighted mean and FEBio's is a
      plain mean, so the kernel output cannot be compared directly on distorted hexahedra.
usage: v02a_state_forces.py deck <src case.feb> <run dir>          (writes the copy, no computation)
       v02a_state_forces.py compare <run dir> <tag> [rigid=<material id of the driven body>] [control=<material id>,<material id>...|all]
                                    [times=a,b,...  (exact)] [near=a,b,...  (the recorded state nearest to each)]
"""
# preflight-env: /opt/tljh/user/bin/python3
import os, re, sys, json
if __name__ != '__main__': raise SystemExit(0)                        # imported (load check): no run
HERE = os.path.dirname(os.path.abspath(__file__))
G = os.environ.get('GPUFE_DIR') or os.path.dirname(HERE)
sys.path[:0] = [G, os.path.join(G, 'verify')]

REC = ('<node_data data="x;y;z" file="v2a_x.txt" delim=","></node_data>'
       '<element_data data="sx;sy;sz;sxy;syz;sxz" file="v2a_s.txt" delim=","></element_data>'
       '<node_data data="Rx;Ry;Rz" file="v2a_R.txt" delim=","></node_data>')

if sys.argv[1] == 'deck':
    src, out = sys.argv[2], sys.argv[3]; os.makedirs(out, exist_ok=True)
    s = open(src, encoding='ISO-8859-1').read()
    assert s.count('<logfile>') == 1 and 'output_stride' not in s and 'output_level' not in s
    s = s.replace('<logfile>', '<logfile>' + REC); n = s.count('<Control>')
    s = s.replace('<Control>', '<Control><output_stride>10</output_stride>')
    import hashlib
    raw = open(src, 'rb').read(); back = s.replace('<Control><output_stride>10</output_stride>', '<Control>').replace('<logfile>' + REC, '<logfile>')
    same = back.encode('ISO-8859-1') == raw                            # the copy without the two additions is the source, byte for byte
    open(os.path.join(out, 'case.feb'), 'w', encoding='ISO-8859-1').write(s)
    json.dump(dict(source=os.path.abspath(src), source_sha256=hashlib.sha256(raw).hexdigest(), copy_minus_additions_equals_source=bool(same), control_blocks=n, added_records=REC,
                   added_control='<output_stride>10</output_stride>'), open(os.path.join(out, 'v2a_deck.json'), 'w'), indent=1)
    if not same: raise SystemExit('copy minus the additions differs from the source')
    print('written', os.path.join(out, 'case.feb'), 'Control blocks', n); raise SystemExit(0)

import numpy as np, torch
import feb, model as mdl, solver as slv, kern
from prov import provenance, save

run, tag = sys.argv[2], sys.argv[3]
O = dict(a.split('=', 1) for a in sys.argv[4:]); RIGID = int(O.get('rigid', 2)); CTL = O.get('control', '')
NEAR = [float(v) for v in O['near'].split(',')] if 'near' in O else None
DEV = O.get('dev', 'cuda'); ONLY = [float(v) for v in O['times'].split(',')] if 'times' in O else None
deck = os.path.join(run, 'case.feb')


def read_log(p, ncol):
    """{time: (ids, values)} of a FEBio data record file."""
    out, t, rows = {}, None, None
    for line in open(p):
        if line.startswith('*Time'): t = float(line.split('=')[1]); rows = out.setdefault(t, [])
        elif line[:1].isdigit() and t is not None: rows.append(line)
    res, n0 = {}, None
    for t, rows in out.items():
        if n0 is None: n0 = len(rows)
        try: a = np.array([r.split(',') for r in rows], dtype=float)
        except ValueError: continue                                    # a record cut off when FEBio was stopped
        if a.ndim != 2 or len(rows) != n0: continue                    # same: fewer rows than the first record
        if a.shape[1] != ncol + 1: raise ValueError(f'{p}: {a.shape[1] - 1} columns, expected {ncol}')
        res[t] = (a[:, 0].astype(np.int64), a[:, 1:])
    return res


m = feb.read(deck)
LX, LS = read_log(os.path.join(run, 'v2a_x.txt'), 3), read_log(os.path.join(run, 'v2a_s.txt'), 6)
rb_file = re.search(r'<rigid_body_data data="([^"]*)" file="([^"]*)"[^>]*>\s*%d\s*<' % RIGID, open(deck, encoding='ISO-8859-1').read())
if rb_file:
    cols = rb_file.group(1).split(';'); RB = read_log(os.path.join(run, rb_file.group(2)), len(cols))
else: cols, RB = [], {}


def build(mm):
    s = slv.Solver(mdl.build(mm, dev=DEV), dict(verbose=False))
    return s


def evaluate(s, x, t):
    """stress per element (plain mean over the integration points) per block, and the force / moment of elements + springs
    on the rigid body RIGID."""
    s.t = float(t); cap = []
    orig = kern.assemble
    def spy(P, G_, w, conn, N):
        cap.append(P); return orig(P, G_, w, conn, N)
    kern.assemble = spy
    try: f = s.internal(x)
    finally: kern.assemble = orig
    if len(cap) != len(s.groups): raise RuntimeError('one call of assemble per element group expected')
    blocks = {}
    for g, P in zip(s.groups, cap):
        F = kern.defgrad(x[g.conn], g.G); J = torch.linalg.det(F)
        sig = (P @ F.transpose(-1, -2) / J[..., None, None]).mean(1)                    # (E, 3, 3)
        v = torch.stack([sig[:, 0, 0], sig[:, 1, 1], sig[:, 2, 2], sig[:, 0, 1], sig[:, 1, 2], sig[:, 0, 2]], 1).cpu().numpy()
        for name, off, n, eid in g.blocks: blocks[name] = (np.asarray(eid), v[off:off + n], g.etype, g.kind)
    r = -f; s.springs_f(x, r)                                                          # forces on the nodes: - internal + springs
    return blocks, r


def rigid_sum(s, r, c, x):
    nodes = s.rb[RIGID]['nodes']; fr = r[nodes]; cc = torch.tensor(c, dtype=fr.dtype, device=fr.device)
    return fr.sum(0).cpu().numpy(), torch.linalg.cross(x[nodes] - cc, fr).sum(0).cpu().numpy()


s = build(m); N = s.m['N']
rep = dict(prov=provenance([deck], dict(run=os.path.relpath(run, os.path.dirname(os.path.dirname(HERE))) if run.startswith('/') else run, rigid=RIGID, control=CTL)),
           times=[], n_nodes=N, febio_log_digits=12)
def pick(mat):
    """first stiffness-like number of a material (its own, else of a nested material)"""
    for k, v in mat.items():
        if isinstance(v, float) and v > 0 and k != 'density': return mat, k
    for v in mat.values():
        if isinstance(v, dict):
            r_ = pick(v)
            if r_: return r_


BMAT = {b['name']: int(b['mat']) for b in m['blocks']}                 # material of every element block
SC = {}; rep['controls'] = {}; rep['block_material'] = BMAT
CTL = sorted({v for k, v in BMAT.items() if m['mats'][v].get('type') != 'rigid body'}) if CTL == 'all' else [int(v) for v in CTL.split(',') if v]
for c_ in CTL:                                                          # one model per control: ONE material number times 1.001
    mc = feb.read(deck); tgt, key = pick(mc['mats'][c_]); tgt[key] = tgt[key] * 1.001; SC[c_] = build(mc)
    rep['controls'][str(c_)] = dict(material=c_, name=mc['mats'][c_].get('name'), parameter=key, factor=1.001)
avail = sorted(set(LX) & set(LS))
if NEAR is not None:
    times = sorted({min(avail, key=lambda t: abs(t - q)) for q in NEAR}); rep['near'] = NEAR
else: times = [t for t in avail if ONLY is None or any(abs(t - q) < 1e-6 for q in ONLY)]
rep['available_times'] = avail
for t in times:
    ids, xv = LX[t]
    if len(ids) != N or not np.array_equal(ids, np.arange(1, N + 1)): raise ValueError(f't {t}: node record does not list nodes 1..{N} in order')
    s_x = torch.tensor(xv, dtype=s.X0.dtype, device=s.dev)
    eids, sv = LS[t]; pos = {int(e): i for i, e in enumerate(eids)}
    blocks, r = evaluate(s, s_x, t)
    row = dict(t=t, blocks={}, move_max=float((s_x - s.X0).norm(dim=1).max()))
    # noise floor: positions changed in the 12th significant digit
    noise = {}
    nz_rb = []
    for seed in (1, 2, 3):
        gen = torch.Generator(device='cpu').manual_seed(seed)
        xp = s_x * (1 + 1e-12 * (torch.rand(s_x.shape, generator=gen, dtype=s_x.dtype) - 0.5).to(s.dev))
        bn, rn = evaluate(s, xp, t)
        for name, (eid, v, _, _) in bn.items(): noise[name] = max(noise.get(name, 0.0), float(np.abs(v - blocks[name][1]).max()))
        nz_rb.append((rn, xp))
    CB = {c_: evaluate(SC[c_], s_x, t) for c_ in CTL}
    for name, (eid, v, etype, kind) in blocks.items():
        idx = np.array([pos[int(e)] for e in eid]); fv = sv[idx]; scale = float(np.abs(fv).max())
        d = np.abs(v - fv); per_el = d.max(1); worst = int(per_el.argmax())
        b = dict(etype=etype, kind=kind, material=BMAT.get(name), elements=len(eid), stress_scale=scale, max_abs_diff=float(d.max()), rel=float(d.max() / scale) if scale > 0 else None,
                 noise_abs=noise[name], noise_rel=(noise[name] / scale) if scale > 0 else None, worst_element=int(eid[worst]),
                 median_abs_diff=float(np.median(per_el)), gpufe_scale=float(np.abs(v).max()))
        if CTL: b['control_rel'] = {str(c_): (float(np.abs(CB[c_][0][name][1] - fv).max() / scale) if scale > 0 else None) for c_ in CTL}
        row['blocks'][name] = b
    if t in RB and all(c in cols for c in ('x', 'y', 'z', 'Fx', 'Fy', 'Fz', 'Mx', 'My', 'Mz')):
        vals = dict(zip(cols, RB[t][1][0])); c = [vals['x'], vals['y'], vals['z']]
        Ff = np.array([vals['Fx'], vals['Fy'], vals['Fz']]); Mf = np.array([vals['Mx'], vals['My'], vals['Mz']])
        Fg, Mg = rigid_sum(s, r, c, s_x)
        nF = nM = 0.0
        for rn, xp in nz_rb:
            Fn, Mn = rigid_sum(s, rn, c, xp)
            nF = max(nF, float(np.linalg.norm(Fn - Fg))); nM = max(nM, float(np.linalg.norm(Mn - Mg)))
        row['rigid'] = dict(febio_F=Ff.tolist(), febio_M=Mf.tolist(), gpufe_F=Fg.tolist(), gpufe_M=Mg.tolist(), position=c,
                            F_diff_plus=float(np.linalg.norm(Fg + Ff)), F_diff_minus=float(np.linalg.norm(Fg - Ff)), F_norm=float(np.linalg.norm(Ff)),
                            M_diff_plus=float(np.linalg.norm(Mg + Mf)), M_diff_minus=float(np.linalg.norm(Mg - Mf)), M_norm=float(np.linalg.norm(Mf)),
                            noise_F=nF, noise_M=nM)
        for c_ in CTL:
            Fc, Mc = rigid_sum(SC[c_], CB[c_][1], c, s_x); row['rigid'].setdefault('control', {})[str(c_)] = dict(F=Fc.tolist(), M=Mc.tolist())
    rep['times'].append(row)
    print(f"t {t:g} move {row['move_max']:.3g} mm  " + '  '.join(f"{k}: {b['rel']:.1e} (noise {b['noise_rel']:.0e})" if b['rel'] is not None else f'{k}: no stress' for k, b in row['blocks'].items()), flush=True)
    if 'rigid' in row: print('   rigid', {k: (float('%.4g' % v) if isinstance(v, float) else [float('%.6g' % q) for q in v]) for k, v in row['rigid'].items() if k not in ('position', 'control')}, flush=True)
print('saved', save('v02a_' + tag, rep))
