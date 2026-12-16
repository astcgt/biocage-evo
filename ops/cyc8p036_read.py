"""CYC8P036 read-out (pre-registration results/method/e10/CYC8P036_PREREGISTRATION.md, written BEFORE the runs, same commit): fix step for p036
after NUMSTAB (不通過: the same-input 8-cycle replicate differed by 0.0320 mm > U at the production window step). Two small-step 8-cycle runs
(window step 0.005, the CYC8DT method) from the same checkpoint, run A 6 threads (pilot_cyc8m03rNdt/p036), run B 4 threads (pilot_cyc8m03rNdt/p036r1).
  gate 2 (read-out): methods/e10_cycles.py (unchanged) on the production window pilot_cyc8m03rN/p036/w_flexion must reproduce the p036 record of
                     results/method/e10/cyc8m03_summary.json (8 extension-peak posteriors to 5e-5 mm, the summary keeps 4 decimals; max_inplane_mm to
                     1e-6 mm; state); else 算不出.
  stable = both runs complete (8 extension peaks and 8 neutral read-outs), same state, every common extension-peak posterior and every common
           flexion / extension peak any-direction translation (converged state within 0.05 s of the peak) within U = 0.031 mm between A and B,
           the same 16 peak read-outs in both, max any-direction peak <= 1.0 mm in both.
  verdict: both ran and stable -> 通過; a run not complete (error end, 72 h cap) or not stable -> 不通過; a run never started -> 無法判定.
usage: python3 ops/cyc8p036_read.py      -> results/method/e10/cyc8p036.json and results/method/e10/cyc8p036/{gate_p036.json, p036A.json, p036B.json}"""
import os, sys, json, subprocess
E = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); P = os.path.join(os.path.dirname(E), 'biocage_simulation_test_oct2026'); A = os.path.join(P, 'human_study/al_v2')
sys.path.insert(0, os.path.join(E, 'ops')); from cyc8m03_summary import peaks_inplane
U = 0.031; LIMIT = 1.0; N = 8; TOL = 0.05
PROD = os.path.join(A, 'pilot_cyc8m03rN/p036/w_flexion'); RUNS = {'A': os.path.join(A, 'pilot_cyc8m03rNdt/p036'), 'B': os.path.join(A, 'pilot_cyc8m03rNdt/p036r1')}
OUT = os.path.join(E, 'results/method/e10/cyc8p036'); os.makedirs(OUT, exist_ok=True)
REF = json.load(open(os.path.join(E, 'results/method/e10/cyc8m03_summary.json')))['designs']['p036']


def e10(wd, out):
    r = subprocess.run([sys.executable, os.path.join(E, 'methods/e10_cycles.py'), wd, out], capture_output=True, text=True)
    return json.load(open(out)) if r.returncode == 0 and os.path.isfile(out) else dict(error=r.stderr[-600:])


def series(d):
    ss = d.get('steady_state') or {}; x = ss.get('at_extension_peak') or {}; nn = (ss.get('at_neutral') or {}).get('values', [])
    pk = {(q['cycle'], q['window']): q['inplane_mm'] for q in peaks_inplane(d) if abs(q['t_state'] - q['t_nominal']) <= TOL}
    return dict(post=x.get('values', []), state=x.get('state'), complete=len(x.get('values', [])) == N and len(nn) == N, pk=pk, max_inplane=d.get('max_inplane_mm'), t_end=d.get('t_end'))


g = e10(PROD, os.path.join(OUT, 'gate_p036.json')); gate_dev = None; gate2 = False
if 'error' not in g:
    gs = series(g); dv = [abs(a - b) for a, b in zip(gs['post'], REF['peak_posterior_mm'])]
    gate_dev = dict(posterior=max(dv) if dv else None, max_inplane=abs((gs['max_inplane'] or 0) - REF['max_inplane_mm']))
    gate2 = bool(len(gs['post']) == len(REF['peak_posterior_mm']) == N and gate_dev['posterior'] <= 5e-5 and gate_dev['max_inplane'] <= 1e-6 and gs['state'] == REF['state'])
rows, S = {}, {}
for k, wd in RUNS.items():
    started = os.path.isfile(os.path.join(wd, 'started_at_flexion')); capped = os.path.isfile(os.path.join(wd, 'time_limit_hit_flexion'))
    ended = os.path.isfile(os.path.join(wd, 'resources_flexion.json')) or capped; rows[k] = dict(started=started, ended=ended, time_cap_hit=capped)
    if started and ended:
        d = e10(os.path.join(wd, 'w_flexion'), os.path.join(OUT, f'p036{k}.json'))
        if 'error' in d: rows[k].update(read_error=d['error'])
        else:
            S[k] = series(d); s = S[k]
            rows[k].update(complete=s['complete'], state=s['state'], t_end=s['t_end'], peaks_done=len(s['post']), peak_posterior_mm=s['post'], max_inplane_mm=s['max_inplane'], peaks_inplane=peaks_inplane(d))
why = []
for k in RUNS:
    r = rows[k]
    if r['started'] and r['ended'] and k not in S: why.append(f'run {k}: read-out error')
    if k in S and not S[k]['complete']: why.append(f"run {k} not complete (t_end {S[k]['t_end']}, {len(S[k]['post'])} extension peaks)")
    if r['time_cap_hit']: why.append(f'run {k}: 72 h machine-time cap hit')
    if k in S and S[k]['max_inplane'] is None: why.append(f'run {k}: max_inplane_mm missing')
    elif k in S and S[k]['max_inplane'] > LIMIT: why.append(f"run {k}: peak any-direction translation {S[k]['max_inplane']:.3f} mm > 1.0")
cmp = {}
if 'A' in S and 'B' in S:
    a, b = S['A'], S['B']; dp = [abs(x - y) for x, y in zip(a['post'], b['post'])]; ck = sorted(set(a['pk']) & set(b['pk'])); di = [abs(a['pk'][q] - b['pk'][q]) for q in ck]
    cmp = dict(common_posterior_peaks=len(dp), max_abs_diff_posterior_mm=round(max(dp), 4) if dp else None, common_inplane_peaks=len(ck), max_abs_diff_inplane_mm=round(max(di), 4) if di else None)
    if a['complete'] and b['complete'] and a['state'] != b['state']: why.append(f"state A {a['state']} vs B {b['state']}")
    if dp and max(dp) > U: why.append(f'extension-peak posterior difference {max(dp):.4f} mm > U')
    if di and max(di) > U: why.append(f'peak any-direction difference {max(di):.4f} mm > U')
    if a['complete'] and b['complete'] and (set(a['pk']) != set(b['pk']) or len(ck) != 2 * N): why.append(f'peak any-direction read-outs A {len(a["pk"])}, B {len(b["pk"])}, common {len(ck)} of {2 * N}')
ran = all(rows[k]['started'] and rows[k]['ended'] for k in RUNS)
verdict = '算不出' if not gate2 else ('無法判定' if not ran else ('通過' if not why and len(S) == 2 else '不通過'))
res = dict(pre_registration='results/method/e10/CYC8P036_PREREGISTRATION.md', design='p036', U_mm=U, gate2=dict(ok=gate2, dev=gate_dev, error=g.get('error')), runs=rows, comparison=cmp,
           stable=verdict == '通過', why=why, verdict=verdict,
           designs={'p036': dict(confirmed=verdict == '通過', verdict=verdict, record=('pilot_cyc8m03rNdt/p036 (run A, window step 0.005, 6 threads)' if verdict == '通過' else None),
                                 peaks_inplane=[pk for k in RUNS for pk in (rows[k].get('peaks_inplane') or [])] if gate2 else [])},
           rule='通過 -> p036 leaves [數值]/pass-not-reproduced; its 8-cycle record becomes run A, which must meet the 8-cycle gate itself. 不通過 -> p036 stays open; pending item 68.')
json.dump(res, open(os.path.join(E, 'results/method/e10/cyc8p036.json'), 'w'), indent=1, ensure_ascii=False)
print(json.dumps(dict(gate2=res['gate2'], comparison=cmp, why=why, verdict=verdict), ensure_ascii=False))
