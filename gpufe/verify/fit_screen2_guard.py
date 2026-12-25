"""Guards of the second screen check, by a written rule from the tuning windows (no solve).
Windows read: the 26 tuning windows run with the screen's option set before 2026-12-25 21:30 (11 flexion, 15 extension;
the fixed lists FLE and EXT below). They SET the guards, so they are no test of them.
Under-read of a window = FEBio value - gpufe value of the quantity its limit uses (extension: posterior displacement
at the intact rotation; flexion: horizontal displacement at the target moment), each code at its own evaluation point.
Rule: per quantity, a straight line of the under-read against the FEBio value (least squares), then the one-sided
upper tolerance bound of the line at the limit of the verdict chain (flexion 1.0 mm, extension 0.45 mm) for a content
of 99 % at a confidence of 95 % (normal residuals; factor from the noncentral t distribution,
k = d * t'(0.95; n - 2, z_0.99 / d), d^2 = 1 / n + (x0 - mean x)^2 / Sxx; Krishnamoorthy and Mathew, Statistical
Tolerance Regions, Wiley 2009, section 3.2). The guard is the bound rounded UP to the next 0.01 mm.
Why at the limit: a non-pass design is settled only when the under-read exceeds the guard plus the distance of the
FEBio value above the limit, so the limit is the worst place.
The levels: the first computation (2026-12-25, an exploring script that is not kept in the repository) printed the bound
for a content of 90, 95, 99 and 99.9 % in one run, beside the count of settled test designs from FEBio values for three
pairs of guards. 99 % / 95 % was the pair named before that run, but the order cannot be checked from the repository.
Reasons that can be checked: at a content of 95 % the extension bound (0.0454 mm) lies below the largest under-read
already seen (0.0458 mm), so a guard at that level would be smaller than a seen error; 99 % / 95 % is the stricter of
the two usual pairs for a design value from a small sample (the other is 90 % / 95 %); 99.9 % has no such use.
Beside it (report only): the count of test designs that would be settled if gpufe equalled FEBio, from FEBio values
that were already seen (no gpufe run of a test design is read here: none exists).
usage: python3 fit_screen2_guard.py     -> results/gpufe_verify/v2/fit_screen2_guard.json"""
# preflight-env: /opt/tljh/user/bin/python3
import os, sys, json, math, numpy as np
from prov import OUT, save
if __name__ != '__main__': raise SystemExit(0)
from scipy import stats
CONTENT, CONFIDENCE = 0.99, 0.95
LIM = dict(flexion=1.0, extension=0.45); Q = dict(flexion='u_h_mm', extension='post_mm'); KIND = dict(flexion='1.5Nm', extension='ROM')
FLE = ['dev_fit3_p026_fle', 'dev_fit3_p051_fle', 'dev_fit3_p062_fle', 'dev_fit3_p093_fle', 'dev_fit4_p039_fle', 'dev_fit4_p060_fle', 'dev_fit4_p072_fle', 'dev_fit4_p075_fle',
       'dev_fit4_p086_fle', 'dev_fit4_p117_fle', 'dev_fit4_p121_fle']
EXT = ['dev_fit3_%s_ext' % p for p in 'p014 p026 p036 p051 p060 p062 p066 p072 p075 p076 p086 p093 p117'.split()] + ['dev_fit4_p039_ext', 'dev_fit4_p121_ext']
sp = json.load(open(os.path.join(OUT, 'fit_split.json'))); D = sp['designs']; jl = lambda n: json.load(open(os.path.join(OUT, n)))


def rows(tags, w):
    out = []
    for t in tags:
        rd = jl(f'fit_read_{t}.json'); run = jl(f'v20_window_{t}.json'); p = rd['design']; fw = D[p]['windows'][w]; g = rd['gpufe']
        assert p in sp['groups']['tuning'], t
        assert g['eval_point'] == KIND[w] == fw['eval_point'], t
        assert run['prov']['opts'].get('rigid_force_sum') is True and str(run['stop']) == 'finished', t
        out.append(dict(tag=t, design=p, deck_set=fw['set'], resumed=bool(run.get('resumed_from')), febio=fw[Q[w]], gpufe=g[Q[w]], under=fw[Q[w]] - g[Q[w]]))
    return out


def bound(R, x0):
    x = np.array([r['febio'] for r in R]); y = np.array([r['under'] for r in R]); n = len(x); xb = x.mean(); Sxx = float(((x - xb) ** 2).sum())
    b = float(((x - xb) * (y - y.mean())).sum() / Sxx); a = float(y.mean() - b * xb); res = y - (a + b * x); s = float(np.sqrt((res ** 2).sum() / (n - 2)))
    d = math.sqrt(1 / n + (x0 - xb) ** 2 / Sxx); k = float(d * stats.nct.ppf(CONFIDENCE, n - 2, stats.norm.ppf(CONTENT) / d)); ub = a + b * x0 + k * s
    return dict(n=n, slope=b, intercept=a, residual_sd=s, x_range=[float(x.min()), float(x.max())], at=x0, fitted_at_limit=a + b * x0, factor_k=k, bound=ub,
                guard=math.ceil(ub * 100 - 1e-9) / 100, largest_under_read=float(y.max()), largest_over_read=float(-y.min()),
                shapiro_p_of_residuals=float(stats.shapiro(res).pvalue), limit_inside_x_range=bool(x.min() <= x0 <= x.max()))


W = dict(flexion=rows(FLE, 'flexion'), extension=rows(EXT, 'extension')); B = {w: bound(W[w], LIM[w]) for w in W}
G_U, G_POST = B['flexion']['guard'], B['extension']['guard']
fam = lambda R: {k: sum(1 for r in R if r['deck_set'].startswith(k)) for k in sorted({r['deck_set'][:10] for r in R})}
pair = {t: jl(f'fit_read_{t}.json')['gpufe']['u_h_mm'] for t in ('dev_fit3_p051_fle', 'dev_fit3_p051_fle_full')}
# count from FEBio values only (seen before): test designs settled if gpufe equalled FEBio, and if gpufe under-read as the two lines say
cost = {r['design']: r for r in jl('fit_cost.json')['rows']}


def count(model):
    S = []
    for p in sp['groups']['test']:
        d = D[p]; e, f = d['windows']['extension'], d['windows']['flexion']
        if d['verdict'] not in ('pass', 'grey', 'fail') or not e or not f or e['eval_point'] != 'ROM' or f['eval_point'] != '1.5Nm': continue
        sh = (lambda v, w: v - (B[w]['intercept'] + B[w]['slope'] * v)) if model else (lambda v, w: v)
        if max(sh(e['post_mm'], 'extension'), f['post_mm']) < LIM['extension'] - G_POST and max(sh(e['u_h_mm'], 'extension'), sh(f['u_h_mm'], 'flexion')) < LIM['flexion'] - G_U: S.append(p)
    return dict(settled=len(S), febio_wall_s=float(sum(cost[p]['febio_design_wall_s'] or 0 for p in S)), designs=S, not_pass_settled=[p for p in S if D[p]['verdict'] != 'pass'])


T = sp['groups']['test']; ref = {w: [p for p in T if D[p]['windows'][w] and D[p]['windows'][w]['eval_point'] == KIND[w]] for w in ('extension', 'flexion')}
rep = dict(rule=f'one-sided upper tolerance bound of the regression line at the limit, content {CONTENT}, confidence {CONFIDENCE}, rounded up to 0.01 mm',
           G_U=G_U, G_POST=G_POST, bounds=B, windows=W, deck_sets=dict(flexion=fam(W['flexion']), extension=fam(W['extension'])),
           flexion_resumed=sum(1 for r in W['flexion'] if r['resumed']), flexion_whole_deck=sum(1 for r in W['flexion'] if not r['resumed']),
           same_design_pair_p051_u_h=dict(pair, difference=abs(pair['dev_fit3_p051_fle'] - pair['dev_fit3_p051_fle_full'])),
           test_group_from_febio_values=dict(note='FEBio values of the test designs were seen before the registration; no gpufe run of a test design exists',
                                             counted=sum(1 for p in T if D[p]['verdict'] in ('pass', 'grey', 'fail')), windows_with_reference={w: len(ref[w]) for w in ref},
                                             deck_sets={w: {k: sum(1 for p in ref[w] if D[p]['windows'][w]['set'].startswith(k)) for k in sorted({D[p]['windows'][w]['set'][:10] for p in ref[w]})} for w in ref},
                                             if_gpufe_equalled_febio=count(False), if_gpufe_under_read_as_fitted=count(True),
                                             febio_wall_all_counted_s=float(sum(cost[p]['febio_design_wall_s'] or 0 for p in T if D[p]['verdict'] in ('pass', 'grey', 'fail')))))
for w in ('flexion', 'extension'):
    b = B[w]; print(f"{w}: n {b['n']} under-read = {b['slope']:.4f} * FEBio {b['intercept']:+.4f}, residual sd {b['residual_sd']:.4f}; at {b['at']}: fitted {b['fitted_at_limit']:.4f}, k {b['factor_k']:.3f}, "
                    f"bound {b['bound']:.4f} -> guard {b['guard']:.2f} mm (largest under-read seen {b['largest_under_read']:.4f}; Shapiro p {b['shapiro_p_of_residuals']:.2f}; limit inside the x range: {b['limit_inside_x_range']})")
t = rep['test_group_from_febio_values']; print('test group from FEBio values:', {k: (v if not isinstance(v, dict) else {a: c for a, c in v.items() if a != 'designs'}) for k, v in t.items() if k != 'note'})
print(save('fit_screen2_guard', rep))
