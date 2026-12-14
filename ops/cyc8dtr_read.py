"""CYC8DTR read-out (pre-registration results/method/e10/CYC8DTR_PREREGISTRATION.md): is the small-step 8-cycle series of p094 (CYC8DT) reproduced
by a same-input replicate with another thread count? Written 2026-12-14 BEFORE the run (same commit as the pre-registration).
  gate 2 (read-out): methods/e10_cycles.py (unchanged) on the original CYC8DT window must reproduce results/method/e10/cyc8dt/p094.json
                     (every extension-peak posterior and every peak any-direction value to 1e-6 mm); else 算不出.
  replicate stable = 8 extension peaks and 8 neutral read-outs (complete), same state as CYC8DT, every common extension-peak posterior and every
                     common flexion / extension peak any-direction translation within U = 0.031 mm of CYC8DT, max any-direction peak <= 1.0 mm.
  verdict: replicate ran and stable -> 通過; ran and not stable (stopped, time cap, disagreement, state change, peak > 1.0) -> 不通過;
           no run (no start record) -> 無法判定.
usage: python ops/cyc8dtr_read.py        output results/method/e10/cyc8dtr.json and results/method/e10/cyc8dtr/{gate_p094.json, p094r1.json}"""
import os, sys, json, subprocess
E = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); P = os.path.join(os.path.dirname(E), 'biocage_simulation_test_oct2026'); A = os.path.join(P, 'human_study/al_v2')
sys.path.insert(0, os.path.join(E, 'ops')); from cyc8m03_summary import peaks_inplane
U = 0.031; LIMIT = 1.0; N = 8; TOL = 0.05
ORIG = os.path.join(A, 'pilot_cyc8m03rNdt/p094'); REP = os.path.join(A, 'pilot_cyc8m03rNdt/p094r1'); OUT = os.path.join(E, 'results/method/e10/cyc8dtr'); os.makedirs(OUT, exist_ok=True)
REF = json.load(open(os.path.join(E, 'results/method/e10/cyc8dt/p094.json')))


def e10(wd, out):
    r = subprocess.run([sys.executable, os.path.join(E, 'methods/e10_cycles.py'), wd, out], capture_output=True, text=True)
    return json.load(open(out)) if r.returncode == 0 and os.path.isfile(out) else dict(error=r.stderr[-600:])


def series(d):
    x = (d.get('steady_state') or {}).get('at_extension_peak') or {}; nn = ((d.get('steady_state') or {}).get('at_neutral') or {}).get('values', [])
    pk = {(q['cycle'], q['window']): q['inplane_mm'] for q in peaks_inplane(d) if abs(q['t_state'] - q['t_nominal']) <= TOL}
    return dict(post=x.get('values', []), state=x.get('state'), complete=len(x.get('values', [])) == N and len(nn) == N, pk=pk, max_inplane=d.get('max_inplane_mm'), t_end=d.get('t_end'))


g = e10(os.path.join(ORIG, 'w_flexion'), os.path.join(OUT, 'gate_p094.json')); gs, rs = series(g), series(REF)
gate_dev = max([abs(a - b) for a, b in zip(gs['post'], rs['post'])] + [abs(gs['pk'][k] - rs['pk'][k]) for k in rs['pk'] if k in gs['pk']] + [0.0]) if 'error' not in g else None
gate2 = bool(gate_dev is not None and gate_dev <= 1e-6 and len(gs['post']) == len(rs['post']) and set(gs['pk']) == set(rs['pk']))
started = os.path.isfile(os.path.join(REP, 'started_at_flexion')); capped = os.path.isfile(os.path.join(REP, 'time_limit_hit_flexion'))
ended = os.path.isfile(os.path.join(REP, 'resources_flexion.json')) or capped
row = dict(started=started, ended=ended, time_cap_hit=capped)
if started and ended:
    d = e10(os.path.join(REP, 'w_flexion'), os.path.join(OUT, 'p094r1.json'))
    if 'error' in d: row.update(read_error=d['error'], stable=False, why=['read-out error'])
    else:
        s = series(d); dp = [abs(a - b) for a, b in zip(s['post'], rs['post'])]; ck = sorted(set(s['pk']) & set(rs['pk'])); di = [abs(s['pk'][k] - rs['pk'][k]) for k in ck]
        why = []
        if not s['complete']: why.append(f"not complete (t_end {s['t_end']}, {len(s['post'])} extension peaks)")
        if capped: why.append('72 h machine-time cap hit')
        if s['complete'] and s['state'] != rs['state']: why.append(f"state {s['state']} vs CYC8DT {rs['state']}")
        if dp and max(dp) > U: why.append(f'extension-peak posterior difference {max(dp):.4f} mm > U')
        if di and max(di) > U: why.append(f'peak any-direction difference {max(di):.4f} mm > U')
        # 2026-12-14 15:4x correction before any read (audit D-20261214-36): no pass by absence
        if s['complete'] and set(s['pk']) != set(rs['pk']): why.append(f"peak any-direction read-outs {len(s['pk'])} of the {len(rs['pk'])} of CYC8DT (missing or off-peak)")
        if s['max_inplane'] is None: why.append('max_inplane_mm missing')
        elif s['max_inplane'] > LIMIT: why.append(f"peak any-direction translation {s['max_inplane']:.3f} mm > 1.0")
        row.update(complete=s['complete'], state=s['state'], t_end=s['t_end'], peaks_done=len(s['post']), max_abs_diff_posterior_mm=round(max(dp), 4) if dp else None,
                   common_inplane_peaks=len(ck), max_abs_diff_inplane_mm=round(max(di), 4) if di else None, max_inplane_mm=s['max_inplane'], stable=not why, why=why,
                   peaks_inplane=peaks_inplane(d))   # read by ops/collect_split.py: a computed replicate peak > 1.0 mm fails the design (pre-registration, FE-802 rule)
verdict = '算不出' if not gate2 else ('無法判定' if not (started and ended) else ('通過' if row.get('stable') else '不通過'))
res = dict(pre_registration='results/method/e10/CYC8DTR_PREREGISTRATION.md', design='p094', gate2=dict(ok=gate2, max_abs_dev_mm=gate_dev, error=g.get('error')),
           reference=dict(source='results/method/e10/cyc8dt/p094.json', state=rs['state'], peaks=len(rs['post']), max_inplane_mm=rs['max_inplane']),
           replicate=row, verdict=verdict, designs={'p094': dict(confirmed=verdict == '通過', verdict=verdict, peaks_inplane=(row.get('peaks_inplane') or []) if gate2 else [])},   # audit 2026-12-14d: a void read (gate 2 failed) passes no peaks to the verdict chain
           rule='通過 -> ops/collect_split.py may pass p094 on its CYC8DT record; otherwise p094 stays [數值]/cycles-pass-not-confirmed (open)')
json.dump(res, open(os.path.join(E, 'results/method/e10/cyc8dtr.json'), 'w'), indent=1, ensure_ascii=False)
print(json.dumps(dict(gate2=res['gate2'], replicate=row, verdict=verdict), ensure_ascii=False))
