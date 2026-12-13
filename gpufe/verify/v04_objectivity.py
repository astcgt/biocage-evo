"""V4 (objectivity): a rigid rotation and translation added to a deformed state must rotate the internal forces with the
body and must not create forces. The model of a real deck is given a smooth deformation (affine stretch and shear up to
about 10 % plus a quadratic part), then the whole deformed state is rotated by 37 degrees about a skew axis and moved.
Read-outs per element group and for the springs: | f(Q x + c) - Q f(x) | / | f(x) | ; for the whole model also the net
internal force and the net moment of the internal forces about the origin (both must vanish), relative to the sum of the
absolute nodal forces (and that sum times the model size for the moment).
Pass: every read-out <= 1e-8 (plan threshold). Control: the same difference with the reference force NOT rotated must
be above 1e-3 in every element group (the read-out can see a rotation error).
Registered use: results/gpufe_verify/v2/GPUFE_STAGE1A_PREREGISTRATION.md.
usage: CUDA_VISIBLE_DEVICES=n python v04_objectivity.py <case.feb> [tag] [t_for_prestrain]"""
# preflight-env: /opt/tljh/user/bin/python3
import sys, numpy as np, torch
from prov import provenance, save
import feb, model as mdl, newton
from solver import rotvec_to_R
if __name__ != '__main__': raise SystemExit(0)                        # imported (load check): no run
path = sys.argv[1]; tag = sys.argv[2] if len(sys.argv) > 2 else 'deck'; t_eval = float(sys.argv[3]) if len(sys.argv) > 3 else 5.0
s = newton.NewtonSolver(mdl.build(feb.read(path)), dict(verbose=False)); s.t = t_eval             # prestrain ramps are over at t_eval
DT = s.x.dtype; dev = s.x.device; torch.manual_seed(3)
X = s.X0; c0 = X.mean(0); L = float((X - c0).norm(dim=1).max()); Xi = (X - c0) / L
A = torch.eye(3, dtype=DT, device=dev) + 0.1 * (torch.rand(3, 3, dtype=DT, device=dev) - 0.5)
x = c0 + (Xi @ A.T) * L + 0.02 * L * (Xi ** 2) @ (torch.rand(3, 3, dtype=DT, device=dev) - 0.5).T
Q = rotvec_to_R(torch.tensor([0.3, -0.5, 0.4], dtype=DT, device=dev) * (np.deg2rad(37) / np.linalg.norm([0.3, -0.5, 0.4])))
shift = torch.tensor([3.0, -7.0, 11.0], dtype=DT, device=dev); x2 = x @ Q.T + shift
rows = {}; groups = list(s.groups)
def internal_of(gs, y):
    s.groups = gs; f = s.internal(y); s.groups = groups; return f
for g in groups:
    f1 = internal_of([g], x); f2 = internal_of([g], x2)
    rows[f'{g.etype} {g.kind}'] = dict(elements=int(len(g.conn)), rel=float((f2 - f1 @ Q.T).norm() / f1.norm()), force_norm=float(f1.norm()),
                                       control_unrotated=float((f2 - f1).norm() / f1.norm()))   # control: the reference force NOT rotated must differ
if s.spr is not None:
    f1 = torch.zeros_like(x); s.springs_f(x, f1); f2 = torch.zeros_like(x); s.springs_f(x2, f2)
    rows['springs'] = dict(rel=float((f2 - f1 @ Q.T).norm() / f1.norm()), force_norm=float(f1.norm()))
f = s.internal(x2); fs = torch.zeros_like(f); s.springs_f(x2, fs); f = f - fs if s.spr is not None else f      # springs_f adds external-sign forces
tot = float(f.abs().sum())
rows['whole model'] = dict(net_force_rel=float(f.sum(0).norm() / tot), net_moment_rel=float(torch.linalg.cross(x2, f, dim=-1).sum(0).norm() / (tot * L)))
worst = max(max(v for k, v in r.items() if k.endswith('rel')) for r in rows.values())
ctrl = min(r['control_unrotated'] for r in rows.values() if 'control_unrotated' in r)     # the read-out sees a rotation error: must be > 1e-3
for k, r in rows.items(): print(k, {a: (f'{b:.2e}' if isinstance(b, float) else b) for a, b in r.items()})
rep = dict(prov=provenance([path], dict(t_eval=t_eval)), rotation_deg=37, stretch='affine +-5 % per entry, quadratic 2 %', rows=rows, worst=worst, control_min=ctrl, control_ok=bool(ctrl > 1e-3),
           PASS=bool(worst <= 1e-8 and ctrl > 1e-3))
print('saved', save('v04_objectivity_' + tag, rep), 'worst', f'{worst:.2e}', 'control (must be > 1e-3)', f'{ctrl:.2e}', 'PASS', rep['PASS'])
