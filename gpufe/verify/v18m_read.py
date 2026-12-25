"""Reads the six reports of v18m_six.py for one tag and gives the registered verdict (no solve).
Rule (results/gpufe_verify/v2/GPUFE_V18M_PREREGISTRATION.md): per direction 'pass' when the run finished and both the end
rotation and the largest curve deviation are below 5 % of FEBio's end rotation, 'fail' when it finished and one is not,
'no answer' when it did not finish or has no report. Whole check: 通過 = six pass; 不通過 = at least one fail;
算不出 = no fail and at least one 'no answer'.
usage: python3 v18m_read.py <tag>     -> results/gpufe_verify/v2/v18m_read_<tag>.json"""
# preflight-env: /opt/tljh/user/bin/python3
import os, sys, json
from prov import OUT, save
if __name__ != '__main__': raise SystemExit(0)
tag = sys.argv[1]; DIRS = ['flex_pos_y', 'flex_neg_y', 'lb_pos_x', 'lb_neg_x', 'ar_pos_z', 'ar_neg_z']; rows = []
def verdict(rows):
    v = [r['verdict'] for r in rows]
    return '不通過' if 'fail' in v else ('算不出' if 'no answer' in v else '通過')
if tag == 'selftest':                                                  # the rule on made-up rows: every outcome can be reached
    mk = lambda *v: [dict(verdict=x) for x in v]
    assert verdict(mk(*['pass'] * 6)) == '通過' and verdict(mk(*['pass'] * 5, 'fail')) == '不通過' and verdict(mk(*['pass'] * 5, 'no answer')) == '算不出' and verdict(mk('fail', 'no answer', *['pass'] * 4)) == '不通過'
    print('selftest ok'); raise SystemExit(0)
for d in DIRS:
    f = os.path.join(OUT, f'v18m_{tag}_{d}.json')
    if not os.path.exists(f): rows.append(dict(direction=d, verdict='no answer', stop='no report')); continue
    r = json.load(open(f)); rows.append({k: r.get(k) for k in ('direction', 'verdict', 'stop', 't_end', 'febio_end_rot_deg', 'gpufe_end_rot_deg', 'end_rel_err', 'max_curve_dev_of_end', 'coupled_rot_deg', 'translation_mm', 'facet_force_N', 'seconds', 'cuts')})
for r in rows: print(r['direction'], r['verdict'], r.get('stop'), 'end', r.get('febio_end_rot_deg'), r.get('gpufe_end_rot_deg'), 'rel', r.get('end_rel_err'), 'curve', r.get('max_curve_dev_of_end'), 'facet', r.get('facet_force_N'))
v = verdict(rows); print('verdict', v); save(f'v18m_read_{tag}', dict(tag=tag, verdict=v, rows=rows))
