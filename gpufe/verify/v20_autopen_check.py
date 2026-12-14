"""Automatic contact penalty per facet: what FEBio really used against the two forms in gpufe (no solve).

FEBio writes, for a sliding-elastic interface without augmentation, contact pressure = penalty * gap at every integration
point, so (facet pressure) / (facet gap) in the plot file is the penalty of that facet (the value is constant in time; the
script checks that). gpufe computes the same number in Solver._face_eps, in two forms (option auto_penalty_modulus):

  'exact'  1 / E_n = S_ijkl n_i n_j n_k n_l                     the normal modulus of the owner element
  'febio'  the three shear entries of n n counted twice         what FEContactInterface::AutoPenalty does: tens4ds::inverse()
                                                                inverts the 6 x 6 component matrix and the result is used as
                                                                tensor components

The two forms are equal for a facet normal along a global axis (every gate so far), and differ on a tilted facet: for an
isotropic owner 1 / E_n(febio) = 1 / E + (3 / G) (nx^2 ny^2 + ny^2 nz^2 + nz^2 nx^2).

usage: v20_autopen_check.py <FEBio case dir with case.feb and case.xplt> <tag>
Passes when, for every checked interface, the 'febio' form agrees with FEBio's own penalty (median relative difference
< 1e-4, largest < 5e-3: the plot file is single precision). Control (reported, needs tilted facets): the 'exact' form
differs by more than 5 %, so the check can fail. An interface is checked when at least 50 of its facets are in sliding
contact in a plot state; a design with no such interface gives NO DATA (PASS = null), not a failure.
Limit: the owner materials of the checked surfaces are isotropic at the reference state; the form for an anisotropic owner
follows from the same source lines but is not measured here.
"""
import os, sys, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))
from prov import provenance, save, OUT
import feb, model as mdl, newton
from common import xplt
if __name__ != '__main__': raise SystemExit(0)                        # imported (load check): no run
cd, tag = sys.argv[1], sys.argv[2]; t0 = time.time()
fb = feb.read(os.path.join(cd, 'case.feb')); pf = xplt.read(os.path.join(cd, 'case.xplt')); sid = {v: k for k, v in pf['surfaces'].items()}
X = fb['X']; rep = dict(prov=provenance(), case=os.path.relpath(cd, os.path.dirname(os.path.dirname(os.path.dirname(HERE)))), interfaces={})
eps = {}
for mode in ('exact', 'febio'):
    s = newton.NewtonSolver(mdl.build(fb), dict(verbose=False, log_every=0, auto_penalty_modulus=mode))
    for c in fb['contacts']:
        if c['type'] != 'sliding-elastic' or not c.get('auto_penalty', 0) or c.get('laugon', 0): continue
        eps[(mode, c['name'])] = s._face_eps(fb['surfaces'][fb['pairs'][c['pair']][1]]) * c['penalty']
    del s
first = {}                                                            # the first interface of a facet set is the one FEBio plots
for c in fb['contacts']:
    first.setdefault(fb['pairs'][c['pair']][1], c['name'])
ok_all = True
for c in fb['contacts']:
    if ('exact', c['name']) not in eps: continue
    ss = fb['pairs'][c['pair']][1]
    if first[ss] != c['name'] or ss not in sid: continue
    faces = fb['surfaces'][ss]; per_t = []
    for st in pf['states']:
        g = np.asarray(st['face']['contact gap'][sid[ss]])[:, 0]; p = np.asarray(st['face']['contact pressure'][sid[ss]])[:, 0]
        psf = 1.0 if c.get('penalty_lc') is None else float(np.interp(st['time'], fb['lcs'][c['penalty_lc']].x, fb['lcs'][c['penalty_lc']].y))
        if psf <= 0 or (g > 1e-7).sum() < 50: continue
        per_t.append((float(st['time']), np.where(g > 1e-7, p / np.maximum(g, 1e-30) / psf, np.nan)))
    if not per_t: continue
    tl, ef = per_t[-1]; m = ~np.isnan(ef)
    drift = max([float(np.nanmax(np.abs(e[m] / ef[m] - 1))) for t, e in per_t[:-1] if (~np.isnan(e[m])).any()] or [0.0])
    n = np.array([np.cross(X[f[1]] - X[f[0]], X[f[2]] - X[f[0]]) if len(f) == 3 else np.cross(X[f[2]] - X[f[0]], X[f[3]] - X[f[1]]) for f in faces])
    n /= np.linalg.norm(n, axis=1)[:, None]; tilt = np.degrees(np.arccos(np.clip(np.abs(n).max(1), 0, 1)))
    r = dict(surface=ss, facets=int(len(faces)), facets_checked=int(m.sum()), t=tl, states_used=len(per_t), penalty_constant_in_time_max_rel=drift,
             tilt_from_nearest_axis_deg=dict(median=float(np.median(tilt[m])), max=float(tilt[m].max())))
    for mode in ('exact', 'febio'):
        d = np.abs(ef[m] / eps[(mode, c['name'])][m] - 1)
        r[mode] = dict(ratio_febio_over_gpufe_median=float(np.median(ef[m] / eps[(mode, c['name'])][m])), ratio_min=float((ef[m] / eps[(mode, c['name'])][m]).min()),
                       rel_diff_median=float(np.median(d)), rel_diff_max=float(d.max()))
    r['febio_form_agrees'] = bool(r['febio']['rel_diff_median'] < 1e-4 and r['febio']['rel_diff_max'] < 5e-3 and drift < 1e-5)
    r['exact_form_differs'] = bool(r['exact']['rel_diff_max'] > 5e-2)
    ok_all &= r['febio_form_agrees']; rep['interfaces'][c['name']] = r
    print('%-10s facets %d checked %d  tilt median %.1f max %.1f deg | febio form: median %.1e max %.1e | exact form: ratio median %.3f min %.3f'
          % (c['name'], r['facets'], r['facets_checked'], r['tilt_from_nearest_axis_deg']['median'], r['tilt_from_nearest_axis_deg']['max'],
             r['febio']['rel_diff_median'], r['febio']['rel_diff_max'], r['exact']['ratio_febio_over_gpufe_median'], r['exact']['ratio_min']), flush=True)
rep['no_data'] = len(rep['interfaces']) == 0                       # no cage face has 50 facets in sliding contact in any plot state: nothing to check
rep['PASS'] = None if rep['no_data'] else bool(ok_all)                # the gate: the 'febio' form agrees on every checked interface
rep['control_exact_form_differs'] = any(r['exact_form_differs'] for r in rep['interfaces'].values())   # control (needs tilted facets): the check can fail
rep['wall_s'] = time.time() - t0
save(f'v20_autopen_check_{tag}', rep); print('NO DATA' if rep['no_data'] else ('PASS' if rep['PASS'] else 'FAIL'), '| control (exact form differs):', rep['control_exact_form_differs'], flush=True)
