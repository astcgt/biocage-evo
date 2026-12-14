"""Development read-out for platform pending item 63: collects the runs made with return_map as the candidate default
(vrm_candidate.py; window runs with the option passed) into one file. No verdict; the shipped default is unchanged.
usage: python vrm_summary.py   -> results/gpufe_verify/v2/vrm_candidate_dev_summary.json"""
import os, json
from prov import provenance, OUT
if __name__ != '__main__': raise SystemExit(0)
L = lambda f: json.load(open(os.path.join(OUT, f)))
gates = {}
for g in ('gate1', 'gate1b', 'gate1c', 'gate1d', 'gate1e'):
    p = os.path.join(OUT, 'dev_rm_gates', g, f'{g}_report.json') if g == 'gate1' else os.path.join(OUT, 'dev_rm_gates', f'{g}_report.json')
    gates[g] = bool(json.load(open(p)).get('all_passed')) if os.path.exists(p) else None
v11 = {}
for t in 'abcdefgh':
    r = L(f'v11_dev_rm_{t}.json'); v11[t] = dict(params=r['params'], verdict={k: r['verdict'][k] for k in ('shipped', 'narrow')}, err={k: r['gpufe'][k]['err'] for k in ('shipped', 'narrow')},
                                               iterations={k: r['gpufe'][k]['iterations'] for k in ('shipped', 'narrow')})
rep = {}
for k in ('T', 'F'):
    a = L(f'v07_repeat_dev_rm_{k}.json'); p = list(a['pairs'].values())[0]; b = list(L(f'v07_repeat_dev_rm_{k}_vs_projection.json')['pairs'].values())[0]
    w0, w1 = L(f'v20_window_v07_{k}_a.json'), L(f'v20_window_dev_rm_{k}_det1.json'); c0, c1 = w0['compare'].get('cage_vs_c4_mm', {}), w1['compare'].get('cage_vs_c4_mm', {})
    c3 = lambda w, q: w['compare'].get('c3', {}).get(q, {}).get('max_diff'); cnt = lambda w: {q: w['counts'].get(q) for q in ('increments', 'iterations', 'cuts', 'rejected_steps')}
    rep[k] = dict(case=w1['case'], repeat_pass=a['pass'], counts=dict(projection=cnt(w0), return_map=cnt(w1)),
                  c3_max_diff_against_febio={q: dict(projection=c3(w0, q), return_map=c3(w1, q), febio_max_abs=w1['compare'].get('c3', {}).get(q, {}).get('febio_max_abs')) for q in ('x', 'z', 'thy', 'Fx', 'Fy', 'Fz', 'Mx', 'My', 'Mz')}, bit_identical=p['bit_identical'], against_projection=dict(bit_identical=b['bit_identical'], increments=b['increments'], iterations=b['iterations'], max_abs_diff=b.get('max_abs_diff')),
                  stop=[w0['stop'], w1['stop']], t_end=[w0['t_end'], w1['t_end']],
                  cage_vs_c4_against_febio=dict(febio_norm_last=c1.get('febio_norm_last'), projection_norm_last=c0.get('gpufe_norm_last'), return_map_norm_last=c1.get('gpufe_norm_last'),
                                                projection_diff_last_mm=c0.get('diff_last_mm'), return_map_diff_last_mm=c1.get('diff_last_mm'), projection_max_diff_mm=c0.get('max_diff_mm'), return_map_max_diff_mm=c1.get('max_diff_mm')))
out = dict(prov=provenance(), note='development, no verdict: passed items run again with friction_anchor=return_map as the candidate default; the legs named shipped / narrow of the v11 reports carry the candidate default here',
           gates_all_passed=gates, v11=v11, v11_worst_err=max(max(v['err'].values()) for v in v11.values()), v11_all_pass=all(x == 'pass' for v in v11.values() for x in v['verdict'].values()), v7=rep,
           v5b='not run: v05b_stick_slip_normal.py calls the point law directly and builds no solver; the option changes only where the stick point of a node that slipped is placed at the start of an increment')
json.dump(out, open(os.path.join(OUT, 'vrm_candidate_dev_summary.json'), 'w'), indent=1)
print(json.dumps({k: out[k] for k in ('gates_all_passed', 'v11_worst_err', 'v11_all_pass')})); print(json.dumps(out['v7'], indent=1))
