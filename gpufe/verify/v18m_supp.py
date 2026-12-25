"""V18M, supplementary read-out (report only, NOT a verdict): amendment 1 of
results/gpufe_verify/v2/GPUFE_V18M_PREREGISTRATION.md.
What: for each of the six directions, beside the two registered numbers (end difference, largest curve deviation):
      (1) floor_upper = upper bound of what the registered curve read-out gives for a code EQUAL to FEBio. The rotation
                    rises steeply at first and then flattens (the curve bends downward), FEBio stored no state between
                    t 0.970 (moment still zero) and 1.066, and gpufe's first increment of the moment phase ends at 1.1.
                    The registered rule puts a chord through gpufe's values at 1.0 and 1.1 and reads it at 1.066. For a
                    code equal to FEBio the value at 1.1 is not known; it is at least the chord through FEBio's points at
                    1.066 and 1.163 (a curve that bends downward lies above its chords). With that lowest value the
                    read-out error is largest: this is floor_upper. The true floor lies between 0 and floor_upper;
                    a registered deviation inside that range cannot be told from no difference.
                    (Amendment 1 gave other numbers, 0.037 to 0.046: that computation held FEBio's curve flat left of
                    1.066, which is wrong; corrected in the registration file on 2026-12-25.)
      (2) signed  = the registered deviation with its sign (gpufe minus FEBio, divided by FEBio's end value: negative
                    = gpufe's rotation is the smaller one), at
                    FEBio's output times; the registered read-out puts a chord through gpufe's 0.1 increments, so on a
                    curve that bends downward gpufe is read low;
      (3) other   = the same comparison made the other way round: gpufe's own values at its increment ends 1.1 ... 2.0
                    (recovered exactly from the stored interpolated values, see below) against a chord through FEBio's
                    output points; here FEBio is read low, so gpufe is read high. A solver equal to FEBio lies between
                    (2) and (3); both carry an interpolation error of the same size.
How:  the registered report stores gpufe's main rotation interpolated at FEBio's 11 output times of the moment phase.
      Every one of these times lies in its own 0.1 increment of gpufe and the last is the end (2.0), so gpufe's values at
      1.9, 1.8, ..., 1.0 follow one after the other: g[k] = (v - w g[k+1]) / (1 - w), w = place of the time in the increment.
usage: python3 v18m_supp.py [tag=reg]      -> results/gpufe_verify/v2/v18m_supp_<tag>.json
"""
import os, sys, json, numpy as np
from prov import ROOT, save
if __name__ != '__main__': raise SystemExit(0)
tag = sys.argv[1] if len(sys.argv) > 1 else 'reg'; V2 = os.path.join(ROOT, 'results/gpufe_verify/v2'); LIM = 0.05; out = dict(tag=tag, limit=LIM, note='report only, not a verdict', directions={})
for d in ('flex_pos_y', 'flex_neg_y', 'lb_pos_x', 'lb_neg_x', 'ar_pos_z', 'ar_neg_z'):
    ref = []; t = None; AX = dict(x=0, y=1, z=2)[d[-1]]
    for line in open(os.path.join(ROOT, 'snapshot/reference/fsu_intact', d, 'C3pot_rigid.txt')):
        if line.startswith('*Time'): t = float(line.split('=')[1])
        elif line[:1].isdigit() and t is not None: ref.append([t] + [float(v) for v in line.split(',')[1:]])
    ref = np.array(ref); m = ref[:, 0] >= 1.0; rt = ref[m, 0]; fb = ref[m, 4 + AX]; end = fb[-1]
    tg = np.round(np.arange(1.0, 2.0 + 1e-9, 0.1), 10)
    kt = np.concatenate([ref[~m, 0][-1:], [1.0], rt]); ky = np.concatenate([ref[~m, 4 + AX][-1:], ref[~m, 4 + AX][-1:], fb])   # knot at 1.0: the last state before the moment (moment zero up to t 1)
    fl = np.abs(np.interp(rt, tg, np.interp(tg, kt, ky)) - fb) / abs(end); row = dict(floor_upper=float(fl.max()), floor_upper_at_t=float(rt[int(fl.argmax())]))
    p = os.path.join(V2, f'v18m_{tag}_{d}.json')
    if not os.path.exists(p): row['state'] = 'no report'; out['directions'][d] = row; continue
    r = json.load(open(p)); row.update(state=r.get('stop'), verdict_registered=r.get('verdict'), end_rel_err=r.get('end_rel_err'), max_curve_dev_of_end=r.get('max_curve_dev_of_end'))
    c = r.get('curve') or {}
    if r.get('end_rel_err') is not None and len(c.get('t', [])) == len(rt) and np.allclose(c['t'], rt):
        gi = np.array(c['gpufe_main']); sg = (gi - fb) / end; j = int(np.abs(sg).argmax())                 # sign: negative = gpufe's rotation is the smaller one
        row.update(signed_at_febio_times=dict(largest=float(sg[j]), at_t=float(rt[j])), end_signed=float((gi[-1] - end) / end), inside_floor=bool(r['max_curve_dev_of_end'] <= row['floor_upper']))
        g = {round(2.0, 10): gi[-1]}; ok = abs(rt[-1] - 2.0) < 1e-9
        for i in range(len(rt) - 2, -1, -1):                                            # backward: one FEBio time per gpufe increment
            k = int(np.floor(round((rt[i] - 1.0) / 0.1, 9))); lo, hi = round(1.0 + 0.1 * k, 10), round(1.0 + 0.1 * (k + 1), 10); w = (rt[i] - lo) / 0.1
            if hi not in g or lo in g or w >= 1 - 1e-6: ok = False; break
            g[lo] = (gi[i] - w * g[hi]) / (1 - w)
        if ok and all(round(x, 10) in g for x in tg):
            gg = np.array([g[round(x, 10)] for x in tg]); ff = np.interp(tg, ref[:, 0], ref[:, 4 + AX]); so = (gg[1:] - ff[1:]) / end; j = int(np.abs(so).argmax())
            row['other_way_at_gpufe_times'] = dict(largest=float(so[j]), at_t=float(tg[1:][j]), check_reinterpolation=float(np.abs(np.interp(rt, tg, gg) - gi).max()))
            row['gpufe_at_increment_ends'] = dict(t=tg.tolist(), main=gg.tolist())
        else: row['other_way_at_gpufe_times'] = 'not recoverable (output times do not fall one per increment)'
        e_ok = r['end_rel_err'] < LIM; c_ok = r['max_curve_dev_of_end'] < LIM
        row['reading_by_amendment_1'] = 'pass' if (e_ok and c_ok) else ('fail (end criterion)' if not e_ok else 'cannot be judged (curve criterion only; a code equal to FEBio reads between 0 and %.3f, limit %.2f)' % (row['floor_upper'], LIM))
    else: row['reading_by_amendment_1'] = 'no answer'
    out['directions'][d] = row
    print(d, {k: (round(v, 5) if isinstance(v, float) else v) for k, v in row.items() if k != 'gpufe_at_increment_ends'}, flush=True)
R = [v.get('reading_by_amendment_1', 'no answer') for v in out['directions'].values()]
out['whole_by_amendment_1'] = ('不通過' if any(x.startswith('fail') for x in R) else ('無法判定' if any(x != 'pass' for x in R) else '通過'))
print('whole check by the reading rule of amendment 1:', out['whole_by_amendment_1']); print('saved', save(f'v18m_supp_{tag}', out))
