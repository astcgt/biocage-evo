"""CYC8G read-out (pre-registration results/method/e10/CYC8G_PREREGISTRATION.md, PI pending item 68 b; committed before any read): 8 cycles from the
process-G parent recipe (class pilot_cyc8g56GNdt, window step 0.005) for p094, p110, p036, p086. Run A = pilot_cyc8g56GNdt/<p>_gpu* (6 threads),
run B = pilot_cyc8g56GNdt/<p>r1_gpu* (4 threads; only for designs whose run A meets the 8-cycle gate).
  gate 2 (read-out): methods/e10_cycles.py (unchanged) must reproduce the cyc8m03_summary.json records of pilot_cyc8m03GN/p052 (process G) and
                     pilot_cyc8m03rN/p110 (extension-peak posteriors to 5e-5 mm, max_inplane_mm to 1e-6 mm, state); else every design 作廢 (void: no class change;
                     pre-read correction 2026-12-18, QA D-20261218-16).
  pre-read correction 2026-12-18 (QA D-20261218-19): a computed peak (within 0.05 s of the peak time) over 1.0 mm fails as in FE-802 (complete -> 超過位移限值,
                     incomplete -> 超過位移限值（下界）); a complete steady / settling run A without max_inplane_mm -> 位移未讀 (open).
  8-cycle gate (run A) = complete (8 extension peaks, 8 neutral read-outs), steady or settling, every peak any-direction translation <= 1.0 mm.
  reproduced (run B)   = complete, same state as A, every common extension-peak posterior and flexion / extension peak any-direction difference
                         <= U = 0.031 mm, the same 16 peak read-outs, every B peak <= 1.0 mm.
  per design: A not complete -> 算不出; A ratcheting -> 持續累積; A peak > 1.0 mm -> 超過位移限值; A meets the gate and B reproduced -> 通過;
              A meets the gate and B not complete / not reproduced -> 不重現 (B peak > 1.0 mm -> 超過位移限值 (lower bound));
              a run not started / not ended -> 無法判定 (pending).
usage: python3 ops/cyc8g_read.py      -> results/method/e10/cyc8g.json and results/method/e10/cyc8g/<p><A|B>.json
       python3 ops/cyc8g_read.py --study cyc8g2      -> CYC8G2 (p066, p146; results/method/e10/CYC8G2_PREREGISTRATION.md) -> results/method/e10/cyc8g2.json
       python3 ops/cyc8g_read.py --study cyc8g3      -> CYC8G3 (p131; results/method/e10/CYC8G3_PREREGISTRATION.md) -> results/method/e10/cyc8g3.json"""
import os, sys, json, glob, subprocess
E = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); P = os.path.join(os.path.dirname(E), 'biocage_simulation_test_oct2026'); A = os.path.join(P, 'human_study/al_v2')
sys.path.insert(0, os.path.join(E, 'ops')); from cyc8m03_summary import peaks_inplane
U = 0.031; LIMIT = 1.0; N = 8; TOL = 0.05; CLS = 'pilot_cyc8g56GNdt'; DESIGNS = ['p094', 'p110', 'p036', 'p086']
STUDIES = {'cyc8g': (['p094', 'p110', 'p036', 'p086'], 'results/method/e10/CYC8G_PREREGISTRATION.md'),
           'cyc8g2': (['p066', 'p146'], 'results/method/e10/CYC8G2_PREREGISTRATION.md'),   # CYC8G2: PI pending item 69 甲, same method
           'cyc8g3': (['p131'], 'results/method/e10/CYC8G3_PREREGISTRATION.md')}           # CYC8G3: PI pending item 72 甲, same method
_A = sys.argv[1:]   # 2026-12-24: a mistyped argument must not fall through to the read of the default study
if _A and not (len(_A) == 2 and _A[0] == '--study' and _A[1] in STUDIES): sys.exit('cyc8g_read.py: unknown argument(s) %s; allowed: no argument (study cyc8g) or --study <%s>' % (_A, ' | '.join(STUDIES)))
STUDY = sys.argv[sys.argv.index('--study') + 1] if '--study' in sys.argv else 'cyc8g'; DESIGNS, PREREG = STUDIES[STUDY]
OUT = os.path.join(E, 'results/method/e10/cyc8g'); os.makedirs(OUT, exist_ok=True)
REF = json.load(open(os.path.join(E, 'results/method/e10/cyc8m03_summary.json')))['designs']
GATE = {'p052': glob.glob(os.path.join(A, 'pilot_cyc8m03GN/p052_gpu*/w_flexion')), 'p110': [os.path.join(A, 'pilot_cyc8m03rN/p110/w_flexion')]}


def e10(wd, out):
    r = subprocess.run([sys.executable, os.path.join(E, 'methods/e10_cycles.py'), wd, out], capture_output=True, text=True)
    return json.load(open(out)) if r.returncode == 0 and os.path.isfile(out) else dict(error=r.stderr[-600:])


def series(d):
    ss = d.get('steady_state') or {}; x = ss.get('at_extension_peak') or {}; nn = (ss.get('at_neutral') or {}).get('values', [])
    pk = {(q['cycle'], q['window']): q['inplane_mm'] for q in peaks_inplane(d) if abs(q['t_state'] - q['t_nominal']) <= TOL}
    return dict(post=x.get('values', []), state=x.get('state'), complete=len(x.get('values', [])) == N and len(nn) == N, pk=pk, max_inplane=d.get('max_inplane_mm'), t_end=d.get('t_end'))


gate = {}
for q, ws in GATE.items():
    ok = False; dev = None; err = None
    if len(ws) == 1:
        g = e10(ws[0], os.path.join(OUT, f'gate_{q}.json'))
        if 'error' in g: err = g['error']
        else:
            s = series(g); ref = REF[q]; dv = [abs(a - b) for a, b in zip(s['post'], ref['peak_posterior_mm'])]
            dev = dict(posterior=max(dv) if dv else None, max_inplane=abs((s['max_inplane'] or 0) - (ref['max_inplane_mm'] or 0)))
            ok = bool(len(s['post']) == len(ref['peak_posterior_mm']) and dv and dev['posterior'] <= 5e-5 and dev['max_inplane'] <= 1e-6 and s['state'] == ref['state'])
    else: err = f'{len(ws)} window directories found'
    gate[q] = dict(ok=ok, dev=dev, error=err)
gate2 = all(x['ok'] for x in gate.values())


def run(tag):
    cd = os.path.join(A, CLS, tag); wds = [w for w in glob.glob(cd + '_gpu*') if os.path.isfile(os.path.join(w, 'started_at'))]
    r = dict(started=bool(wds), time_cap_hit=os.path.isfile(os.path.join(cd, 'time_limit_hit')))
    r['ended'] = bool(wds and os.path.isfile(os.path.join(wds[0], 'resources.json'))) or r['time_cap_hit']
    if len(wds) > 1: r['error'] = f'{len(wds)} run directories'; return r, None
    if not (r['started'] and r['ended']) or not gate2: return r, None
    w = os.path.join(wds[0], 'w_flexion'); r['window'] = os.path.relpath(w, P)
    if not os.path.isfile(os.path.join(w, 'case.log')): r.update(complete=False, note='window never started (insertion stopped)'); return r, None
    d = e10(w, os.path.join(OUT, f'{tag}.json'))
    if 'error' in d: r['read_error'] = d['error']; return r, None
    s = series(d); r.update(complete=s['complete'], state=s['state'], t_end=s['t_end'], peaks_done=len(s['post']), peak_posterior_mm=s['post'], max_inplane_mm=s['max_inplane'], peaks_inplane=peaks_inplane(d))
    return r, s


designs = {}
for p in DESIGNS:
    ra, sa = run(p); rb, sb = run(p + 'r1'); why = []; cmp = {}
    if not gate2: v = '作廢'
    elif not (ra['started'] and ra['ended']): v = '無法判定'
    elif sa is not None and any(q_ > LIMIT for q_ in sa['pk'].values()): v = '超過位移限值' if sa['complete'] and not ra['time_cap_hit'] else '超過位移限值（下界）'   # FE-802: a computed peak over 1.0 mm fails (pre-read correction 2026-12-18)
    elif sa is None or not sa['complete'] or ra['time_cap_hit']: v = '算不出'
    elif sa['state'] == 'ratcheting': v = '持續累積'
    elif sa['max_inplane'] is None: v = '位移未讀'
    elif sa['max_inplane'] > LIMIT: v = '超過位移限值'
    elif not (rb['started'] and rb['ended']): v = '無法判定'; why.append('run A meets the 8-cycle gate; run B not run / not ended')
    else:
        if sb is None or not sb['complete'] or rb['time_cap_hit']: why.append('run B not complete')
        else:
            dp = [abs(x - y) for x, y in zip(sa['post'], sb['post'])]; ck = sorted(set(sa['pk']) & set(sb['pk'])); di = [abs(sa['pk'][q] - sb['pk'][q]) for q in ck]
            cmp = dict(common_posterior_peaks=len(dp), max_abs_diff_posterior_mm=round(max(dp), 4) if dp else None, common_inplane_peaks=len(ck), max_abs_diff_inplane_mm=round(max(di), 4) if di else None)
            if sa['state'] != sb['state']: why.append(f"state A {sa['state']} vs B {sb['state']}")
            if dp and max(dp) > U: why.append(f'extension-peak posterior difference {max(dp):.4f} mm > U')
            if di and max(di) > U: why.append(f'peak any-direction difference {max(di):.4f} mm > U')
            if set(sa['pk']) != set(sb['pk']) or len(ck) != 2 * N: why.append(f'peak read-outs A {len(sa["pk"])}, B {len(sb["pk"])}, common {len(ck)} of {2 * N}')
        big_b = sb is not None and (sb['max_inplane'] or 0) > LIMIT
        v = '超過位移限值（下界）' if big_b else ('通過' if not why else '不重現')
    designs[p] = dict(verdict=v, confirmed=v == '通過', why=why, comparison=cmp, runs=dict(A=ra, B=rb),
                      record=(f'{CLS}/{p} (run A, process-G parent, window step 0.005, 6 threads)' if sa is not None else None))
res = dict(pre_registration=PREREG, study=STUDY, U_mm=U, gate2=dict(ok=gate2, designs=gate), designs=designs,
           study_complete=all(d['verdict'] not in ('無法判定', '作廢') for d in designs.values()), n_pass=sum(d['verdict'] == '通過' for d in designs.values()),
           rule='collect_split.py: for G56-switched designs with a record here (or an identical design with one) the 8-cycle record is run A; 通過 keeps PASS, '
                '算不出 -> [數值]/cycles-not-computable, 持續累積 -> DESIGN/cyclic-ratcheting, 超過位移限值 -> DESIGN/cyclic-displacement-limit(-lowerbound), '
                '不重現 -> [數值]/pass-not-reproduced, 位移未讀 -> [觀測]/cycles-displacement-not-read, 無法判定 -> no change yet, 作廢 (gate 2 failed) -> no change')
json.dump(res, open(os.path.join(E, f'results/method/e10/{STUDY}.json'), 'w'), indent=1, ensure_ascii=False)
print(json.dumps(dict(gate2=res['gate2'], verdicts={p: d['verdict'] for p, d in designs.items()}), ensure_ascii=False))
