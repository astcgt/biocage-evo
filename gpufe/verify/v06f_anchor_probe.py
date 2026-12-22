"""V6 development (no verdict): where does the residual at the START of an increment come from?

What: starts a production deck from a stored solver state (as v06e_stall_probe.py: state at the step start, then a jump to a
      stored state inside the step), prepares the next increment as the solver does, and reads the residual at the
      unchanged positions under five anchor rules of the friction contact, without solving:
        old         the anchors of the last increment (no update: the converged state itself at the new time),
        projection  the solver's default rule (a node that slipped is anchored at its closest point),
        return_map  the solver's option (a node that slipped keeps the stretch ft / k; split with the FACET normal),
        law_return  as return_map, but the split of the force and the offset use the normal of the force law (the
                    interpolated vertex normal) and the anchor is put on the facet plane along that normal,
        law_proj    as projection, but the anchor is the point of the facet plane along the normal of the force law.
Why:  the first residual of an increment in the release step does not shrink with the increment size (stall log).
How:  hooks only; the two 'law' rules are computed here, the solver files are not changed.
usage: v06f_anchor_probe.py <case.feb> <state at a step start .pt> <tag> ff=<state inside the step> dt=<increment> [solver options]
"""
# preflight-env: /opt/tljh/user/bin/python3
import os, sys, json
if __name__ != "__main__": raise SystemExit(0)                        # imported (load check): no run
HERE = os.path.dirname(os.path.abspath(__file__))
G = os.environ.get('GPUFE_DIR') or os.path.dirname(HERE)
sys.path[:0] = [G, os.path.join(G, 'verify')]
import torch, numpy as np
import feb, model as mdl, newton, contact
from prov import OUT
sys.path.insert(0, HERE)
import v06g_anchor_law_hook as anchor_law

path, snap, tag = sys.argv[1:4]
O = dict(verbose=False, log_every=0)
for a in sys.argv[4:]:
    k, v = a.split('=', 1)
    try: O[k] = json.loads(v)
    except ValueError: O[k] = v
FF = O.pop('ff', None); DT_ = float(O.pop('dt')); OUTDIR = O.pop('out', None) or OUT
T0 = float(torch.load(FF or snap, map_location='cpu')[1]); O['time_points'] = [T0, T0 + DT_]
s = newton.NewtonSolver(mdl.build(feb.read(path)), O)
Sff = torch.load(FF, map_location=s.dev) if FF else None
rep = dict(case=path, state=snap, ff=FF, t0=T0, dt=DT_, options={k: v for k, v in O.items()}, rules={})
fr = [(i, p) for i, p in enumerate(s.passes) if p.kind == 'sliding' and p.fric and not p.pt]
orig, orig_commit = s.relax, s._kin_commit
cur = {}


class Done(Exception): pass


def bary(P, a, b, c):
    v0, v1, v2 = b - a, c - a, P - a
    d00, d01, d11, d20, d21 = (v0 * v0).sum(-1), (v0 * v1).sum(-1), (v1 * v1).sum(-1), (v2 * v0).sum(-1), (v2 * v1).sum(-1)
    den = (d00 * d11 - d01 * d01).clamp_min(1e-300); v = (d11 * d20 - d01 * d21) / den; w = (d00 * d21 - d01 * d20) / den
    return torch.stack([1 - v - w, v, w], 1)


def law_anchor(p, x, keep_stretch):
    """anchor rule with the normal of the force law. Reads the pass state of the last converged increment."""
    tri, L, q, nf, d = p.project(x); ps = p.pos(x)
    vn = contact.vertex_normals(x, p.tri)
    g, n, W = contact.gap_normal(ps, q, L, vn[tri[:, 0]], vn[tri[:, 1]], vn[tri[:, 2]], p.l0)
    keep = p.stick & p.anchor_ok
    slipped = p.anchor_ok & ~p.stick & (p.force_n > 0) & (d < p.R)
    fs = p.force_t; ft = fs - (fs * n).sum(-1, keepdim=True) * n
    tau = torch.where(slipped[:, None], ft / (p.k * p.psf_last).clamp_min(1e-300)[:, None], torch.zeros_like(ft)) if keep_stretch else torch.zeros_like(ft)
    a, b, c = x[tri[:, 0]], x[tri[:, 1]], x[tri[:, 2]]
    y = ps + tau; al = -((y - a) * nf).sum(-1) / (n * nf).sum(-1).clamp_min(1e-12)
    Ln = bary(y + al[:, None] * n, a, b, c)
    out_tri = int(((Ln < -1e-9).any(1) & (d < p.R)).sum())
    p.anchor_tri = torch.where(keep[:, None], p.anchor_tri, tri); p.anchor_L = torch.where(keep[:, None], p.anchor_L, Ln)
    p.anchor_ok = keep | (d < p.R)
    ang = torch.rad2deg(torch.acos((n * nf).sum(-1).clamp(-1, 1)))
    act = p.force_n > 0
    return dict(anchor_outside_facet=out_tri, normal_angle_deg_active=[float(torch.quantile(ang[act], q_)) for q_ in (0.5, 0.9, 1.0)] if bool(act.any()) else None)


def relax(label=''):
    if Sff is None: cur['ff'] = True
    if not cur.get('ff') and abs(s.t - T0) < 1e-9:
        s._restore(Sff); cur['ff'] = True; cur['skip'] = True
        return dict(iters=1, augmentations=0, factorizations=0, converged=True, conv_by='stored', seconds=0.0, res=0.0, cycle_amp=None, why=None)
    if not cur.get('ff'): return orig(label)
    tn = s.t; S = s._snap()
    prev = [dict(stick=int((p.stick & (p.force_n > 0)).sum()), slip=int((~p.stick & (p.force_n > 0) & p.anchor_ok).sum()), contact=int((p.force_n > 0).sum()),
                 sum_fn=float(p.force_n.clamp_min(0).sum())) for _, p in fr]
    s._inc_begin(); s._update_fixed_val(); s._update_friction()
    x = torch.where(s.fixed, s.fixed_val, s.x); s._prescribe_rigid(); s._apply_rigid(x)
    for p in s.passes:
        if p.kind != 'tied': p.search(x)
    s._dofmap(x)
    fs_old = [p.force_t.clone() for _, p in fr]
    g_old = None; dgs = {}
    # mechanism test, per active node: spurious stretch of an anchor at the closest point = k |gap vector| sin(angle between
    # the facet normal and the law normal), against the friction limit mu pn
    mech = []
    for i, p in fr:
        tri, L, q, nf, d, ps, g_, n = anchor_law.geometry(p, x); act = (p.force_n > 0) & (d < p.R)
        dv = q - ps; sp = (dv - (dv * n).sum(-1, keepdim=True) * n).norm(dim=-1) * p.k * p.psf_last
        lim = float(s.o.get('mu_override') or p.mu) * p.force_n
        ratio = (sp / lim.clamp_min(1e-300))[act]
        mech.append(dict(pass_=f'{i} {getattr(p, "name", "")}', active=int(act.sum()), gap_abs_median=float(dv.norm(dim=-1)[act].median()), spurious_force_sum=float(sp[act].sum()), limit_sum=float(lim[act].sum()),
                         ratio_quantiles=[float(torch.quantile(ratio, q_)) for q_ in (0.1, 0.5, 0.9)], nodes_above_limit=int((ratio > 1).sum()), contact_delta=float(contact.DELTA), step_dynamic=s.dyn is not None))
    rep['mechanism'] = mech; print('mechanism', json.dumps(mech), flush=True)
    for rule in ('old', 'projection', 'return_map', 'law_return', 'law_proj'):
        s._restore(S); s.t = tn
        for p in s.passes:
            if p.kind != 'tied': p.search(x)
        info = {}
        for (i, p), fo in zip(fr, fs_old):
            if rule == 'projection': p.rmap = False; p.set_anchor(x)
            elif rule == 'return_map': p.rmap = True; p.set_anchor(x)
            elif rule in ('law_return', 'law_proj'): info[f'pass {i} {getattr(p, "name", "")}'] = law_anchor(p, x, rule == 'law_return')
        g, _ = s._gres(x)
        if rule == 'old': g_old = g.clone()
        dgs[rule] = (g - g_old).clone()
        row = dict(res=float(g.norm()), res_max=float(g.abs().max()), res_change_from_old=float((g - g_old).norm()), passes=[])
        for (i, p), fo, pv in zip(fr, fs_old, prev):
            act = (p.force_n > 0) | (fo.norm(dim=1) > 0)
            dfv = (p.force_t - fo).norm(dim=1)
            row['passes'].append(dict(pass_=f'{i} {getattr(p, "name", "")}', contact=int((p.force_n > 0).sum()), stick=int((p.stick & (p.force_n > 0)).sum()),
                                      before=dict(contact=pv['contact'], stick=pv['stick'], slip=pv['slip'], sum_fn=pv['sum_fn']),
                                      force_change_sum=float(dfv[act].sum()), force_change_max=float(dfv.max()), force_sum_before=float(fo.norm(dim=1).sum())))
        if info: row['anchor_info'] = info
        row['res_repr'] = repr(float(g.norm())); rep['rules'][rule] = row
        print(rule, json.dumps({k: (float('%.4g' % v) if isinstance(v, float) else v) for k, v in row.items() if k != 'passes'}),
              [(q['contact'], q['stick'], float('%.3g' % q['force_change_sum']), float('%.3g' % q['force_sum_before'])) for q in row['passes']], flush=True)
    rep['force_scale'] = float(s.internal_scale)
    cs = float((dgs['projection'] @ dgs['return_map']) / (dgs['projection'].norm() * dgs['return_map'].norm()).clamp_min(1e-300))
    rep['cosine_projection_return_map'] = cs; rep['diff_projection_return_map'] = float((dgs['projection'] - dgs['return_map']).norm())
    print('projection', rep['rules']['projection']['res_repr'], 'return_map', rep['rules']['return_map']['res_repr'], 'cosine of the two residual changes', cs, 'norm of their difference', rep['diff_projection_return_map'], flush=True)
    raise Done()


def kin_commit():
    if cur.pop('skip', False): return
    orig_commit()


s.relax = relax; s._kin_commit = kin_commit
try: s.run(t_stop=T0 + DT_, resume=torch.load(snap, map_location=s.dev)); rep['stop'] = 'finished'
except Done: rep['stop'] = 'read'
OUT = os.path.join(OUTDIR, f'anchor_probe_{tag}.json'); json.dump(rep, open(OUT, 'w'), indent=1)
print('saved', OUT, rep['stop'])
