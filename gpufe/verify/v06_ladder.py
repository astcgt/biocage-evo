"""V6, tolerance ladder: read-out over v20_window.py runs of ONE input that differ only in the absolute floor res_abs.
usage: python v06_ladder.py <tag> <floor>=<run tag> [<floor>=<run tag> ...] [repeat=<run tag>]      (needs the floors 0.0005 and 0)
Quantities, at the increments the two runs share (equal times) inside the load windows (t >= start of the first window in
physio_schedule.json of the case: the range the verdict programs read; the whole run is reported next to it, no verdict):
  slip  = mean displacement of the logged cage nodes minus that of the logged C4 endplate nodes (mm, vector);
          difference |slip_a - slip_b| against 0.1 % of max(|slip_b|, U), U = 0.031 mm (the platform uncertainty of the slip
          read-out: a slip below it needs no relative precision); the largest ratio over the increments is reported;
  C3    = displacement (mm, vector) and rotation vector (rad) of the driven rigid body; the largest vector difference against
          0.1 % of the largest displacement of run b (not below U) and against 0.1 % of its largest rotation.
A pair 'agrees' when both ratios are <= 1 (= within 0.1 %).
Read-outs:  converged  the two finest levels (0.0005 N and 0) agree                       (plan: last two levels within 0.1 %)
            rule       at floor 0 every increment was accepted by the ratios (conv_by 'rel' or 'tiny') and the run finished
            balance    floor 0, every increment: out-of-balance force sum of the free nodes <= 1e-3 of the largest rigid-body
                       reaction force, and the same for the moments about the origin (needs runs with balance=1)
            controls   a loose floor (the largest level given, >= 1 N) must NOT agree with floor 0; floor 0 against itself
                       with the slip and C3 scaled by 1 + 2 x 0.1 % must not agree, with 1 + 0.5 x 0.1 % must agree
            shipped    the shipped default 0.05 N against floor 0: 'shipped_floor_agrees' (own read-out, not part of PASS)
            repeat     a second run at floor 0 against the first: ratios reported (the noise of the read-out; 0 when both runs
                       are deterministic)
PASS: converged and rule and balance and the controls as expected."""
# preflight-env: /opt/tljh/user/bin/python3
import os, sys, json, collections, numpy as np
from prov import provenance, save, OUT
if __name__ != '__main__': raise SystemExit(0)                        # imported (load check): no run
tag = sys.argv[1]; U, REL = 0.031, 0.001
from prov import ROOT
REPEAT = next((a.split('=')[1] for a in sys.argv[2:] if a.startswith('repeat=')), None)                 # a second run at floor 0 (same options): the noise of the read-out
runs = {float(a.split('=')[0]): a.split('=')[1] for a in sys.argv[2:] if not a.startswith('repeat=')}
R = {f: json.load(open(os.path.join(OUT, 'v20_window_' + t + '.json'))) for f, t in runs.items()}


def series(r, scale=1.0):
    rows = [x for x in r['rows'] if 'cage_mean' in x and 'c3' in x]
    return (np.array([x['t'] for x in rows]), scale * (np.array([x['cage_mean'] for x in rows]) - np.array([x['c4_mean'] for x in rows])), scale * np.array([x['c3'][:6] for x in rows]))


def compare(a, b):
    """a, b = series(); differences at the shared increments. Criterion: the increments inside the load windows (t >= TW, the
    start of the first window of physio_schedule.json: the range the verdict programs read). The whole run (with the
    insertion, where the cage is not yet held) is reported next to it."""
    ta, sa, ca = a; tb, sb, cb = b
    ia = {round(float(t), 9): i for i, t in enumerate(ta)}; pairs = [(ia[round(float(t), 9)], j) for j, t in enumerate(tb) if round(float(t), 9) in ia]
    if len(pairs) < 0.9 * len(tb): return dict(shared=len(pairs), of=len(tb), agrees=False, why='fewer than 90 % shared increments')
    i, j = (np.array(v) for v in zip(*pairs)); out = dict(shared=len(pairs), of=len(tb))
    px = max(float(np.linalg.norm(cb[:, :3], axis=1).max()), U); pr = float(np.linalg.norm(cb[:, 3:], axis=1).max())      # largest C3 displacement (not below U) and rotation of run b
    for name, m in (('windows', tb[j] >= TW - 1e-9), ('whole_run', np.ones(len(j), bool))):
        if not m.any(): out[name] = None; continue
        ds = np.linalg.norm(sa[i[m]] - sb[j[m]], axis=1); den = REL * np.maximum(np.linalg.norm(sb[j[m]], axis=1), U); k = int((ds / den).argmax())
        dx = float(np.linalg.norm(ca[i[m], :3] - cb[j[m], :3], axis=1).max()); dr = float(np.linalg.norm(ca[i[m], 3:] - cb[j[m], 3:], axis=1).max())
        rc = max(dx / (REL * px), dr / (REL * pr) if pr > 0 else (np.inf if dr > 0 else 0.0))
        out[name] = dict(increments=int(m.sum()), ratio_slip=float((ds / den).max()), t_worst_slip=float(tb[j[m]][k]), slip_diff_mm=float(ds[k]), slip_mm=float(np.linalg.norm(sb[j[m]][k])),
                         slip_diff_end_mm=float(ds[-1]), slip_end_mm=float(np.linalg.norm(sb[j[m]][-1])), ratio_c3=float(rc), c3_diff_mm=dx, c3_diff_rad=dr)
    out['c3_largest_mm'] = px; out['c3_largest_rad'] = pr; w = out['windows']
    out['agrees'] = bool(w is not None and w['ratio_slip'] <= 1 and w['ratio_c3'] <= 1)
    return out


rep = dict(prov=provenance(), runs=runs, case=sorted({r['case'] for r in R.values()}), U_mm=U, rel=REL, levels={})
TW = min(w['t0'] for w in json.load(open(os.path.join(os.path.dirname(ROOT), os.path.dirname(rep['case'][0]), 'physio_schedule.json')))['windows']); rep['t_first_window'] = TW
same = lambda r: {k: v for k, v in r['prov']['opts'].items() if k not in ('res_abs', 'balance')}
rep['one_input'] = len(rep['case']) == 1 and len({json.dumps(same(r), sort_keys=True) for r in R.values()}) == 1
for f, r in sorted(R.items()):
    rep['levels'][str(f)] = dict(run=runs[f], floor_in_options=r['prov']['opts'].get('res_abs', 0.05), stop=r['stop'], increments=len(r['rows']), iterations=sum(x['iters'] for x in r['rows']),
                                 cuts=sum(x['cuts'] for x in r['rows']), wall_s=r.get('wall_s'), conv_by=dict(collections.Counter(str(x.get('conv_by')) for x in r['rows'])))
rep['floors_as_declared'] = all(abs(v['floor_in_options'] - float(f)) < 1e-12 for f, v in rep['levels'].items())
S = {f: series(r) for f, r in R.items()}; ref = S[0.0]
rep['pairs'] = {f'{f} vs 0': compare(S[f], ref) for f in sorted(S) if f != 0.0}
rep['converged'] = rep['pairs']['0.0005 vs 0']['agrees']
rep['shipped_floor_agrees'] = rep['pairs']['0.05 vs 0']['agrees'] if '0.05 vs 0' in rep['pairs'] else None
rep['repeat'] = compare(series(json.load(open(os.path.join(OUT, 'v20_window_' + REPEAT + '.json')))), ref) if REPEAT else None
z = rep['levels']['0.0']; rep['rule'] = bool(z['stop'] == 'finished' and set(z['conv_by']) <= {'rel', 'tiny'})
bal = [x['balance'] for x in R[0.0]['rows'] if 'balance' in x]
rep['balance'] = dict(increments=len(bal), force_ratio_max=max((b['F_free'] / b['F_scale'] for b in bal if b['F_scale'] > 0), default=None),
                      moment_ratio_max=max((b['M_free'] / b['M_scale'] for b in bal if b['M_scale'] > 0), default=None),
                      whole_force_ratio_max=max((b['F_all'] / b['F_scale'] for b in bal if b['F_scale'] > 0), default=None),
                      whole_moment_ratio_max=max((b['M_all'] / b['M_scale'] for b in bal if b['M_scale'] > 0), default=None))
rep['balance']['ok'] = bool(len(bal) == len(R[0.0]['rows']) and rep['balance']['force_ratio_max'] is not None and rep['balance']['force_ratio_max'] <= 1e-3 and rep['balance']['moment_ratio_max'] <= 1e-3)
loose = max(S); rep['controls'] = {}
rep['controls']['loose floor'] = dict(floor=loose, valid=loose >= 1.0, as_expected=bool(loose >= 1.0 and not rep['pairs'][f'{loose} vs 0']['agrees']))
for c in (2.0, 0.5):
    r = compare(series(R[0.0], 1 + c * REL), ref); rep['controls'][f'scaled x {c}'] = dict(ratio_slip=r['windows']['ratio_slip'], ratio_c3=r['windows']['ratio_c3'], agrees=r['agrees'], as_expected=r['agrees'] == (c < 1))
rep['controls_ok'] = all(c['as_expected'] for c in rep['controls'].values())
rep['pass'] = bool(rep['one_input'] and rep['floors_as_declared'] and rep['converged'] and rep['rule'] and rep['balance']['ok'] and rep['controls_ok'])
print(json.dumps({k: v for k, v in rep.items() if k != 'prov'}, indent=1)); print(save('v06_ladder_' + tag, rep))
