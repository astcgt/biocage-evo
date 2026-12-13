"""V5b (the contact force is continuous across the stick / slip switch): at one position the normal force of a node in
stick and of the same node in slip must be the same. One slave node over a flat master facet; the gap is swept from
open to 4 x DELTA of penetration (it includes 5.4e-5 mm, the value at which the law before 2026-12-13 left 0.5 % of the
normal force in the slip branch); for each gap the tangential offset from the stick point is swept from 0 (stick) through
the Coulomb limit to 100 x the limit (slip). Read-outs: the largest relative difference of the normal force between the
stick and the slip states of one gap; the jump of the tangential force at the Coulomb limit; F_t / F_n in slip.
Pass: normal force difference <= 1 % (plan threshold). Two auxiliary checks: the tangential force has no jump at the
Coulomb limit (the two samples are 2e-6 of the limit apart, so their forces may differ by at most 2e-6 of mu F_n; the
first version of this script asked for 1e-6, less than the spacing of its own samples, and failed on that alone);
F_t / F_n = mu in slip (<= 1e-9).
usage: python v05b_stick_slip_normal.py"""
import sys, numpy as np, torch
from prov import provenance, save
import contact
DT = torch.float64; MU, K = 0.3, 1.0e4
x = torch.tensor([[0.3, 0.3, 0.0], [0, 0, 0], [2, 0, 0], [0, 2, 0], [2, 2, 0]], dtype=DT)       # slave, then a 2 x 2 master square
tri_all = torch.tensor([[1, 2, 3], [2, 4, 3]]); s = torch.tensor([0]); T = tri_all[None]; k = torch.tensor([K], dtype=DT)
aL = torch.tensor([[0.7, 0.15, 0.15]], dtype=DT); a_tri = tri_all[:1]; ok = torch.tensor([True]); lam = torch.zeros(1, dtype=DT)
gaps = [-0.004, -0.002, -5.4e-5, 0.0, 5.4e-5, 1e-3, 2.5e-3, 5e-3, 1e-2, 2e-2]; rows = []
for g in gaps:
    def force(off):
        y = x.clone(); y[0, 2] = -g; y[0, 0] = 0.3 + off                       # normal of the master is +z: penetration g > 0 is z < 0
        f, fs, fn, stick, gap = contact.sliding_fn(y, s, T, k, 1.0, torch.tensor(MU, dtype=DT), a_tri, aL, ok, 5, lam, tri_all, 0.2, True)
        return float(fn[0]), float(fs[0, :2].norm()), bool(stick[0])
    fn0, ft0, st0 = force(0.0); lim = MU * fn0 / K                             # tangential offset at the Coulomb limit
    offs = [0.0] + ([lim * c for c in (0.5, 0.999999, 1.000001, 2.0, 100.0)] if fn0 > 0 else [1e-6, 1e-3])
    res = [force(o) for o in offs]
    fns = [r[0] for r in res]; rel = (max(fns) - min(fns)) / max(fns) if max(fns) > 0 else 0.0
    row = dict(gap=g, normal_force=fn0, states=[r[2] for r in res], normal_rel_spread=rel)
    if fn0 > 0:
        row['tangential_jump_at_limit'] = abs(res[3][1] - res[2][1]) / (MU * fn0); row['slip_ratio_err'] = max(abs(r[1] / r[0] - MU) for r in res[3:])
    rows.append(row); print(row)
ok_ = all(r['normal_rel_spread'] <= 0.01 for r in rows) and all(r.get('tangential_jump_at_limit', 0) <= 2e-6 and r.get('slip_ratio_err', 0) <= 1e-9 for r in rows) \
      and any(r['normal_force'] > 0 and r['states'][0] and not r['states'][-1] for r in rows)
rep = dict(prov=provenance([], dict(mu=MU, k=K, delta=contact.DELTA)), rows=rows, PASS=bool(ok_))
print('saved', save('v05b_stick_slip_normal', rep), 'PASS', rep['PASS'])
