"""Capability check PHY-05 TIED: does the tied compression read-out hold under real friction?

The compression rule (e05: sustained <= 15 %, peak <= 25 %) is read on the TIED runs only. It removes 72 designs and admits the pass
list. This script reads the same quantity on the friction runs that are verdict sources today and compares.

Rule fixed BEFORE the read (platform human_study/DECISIONS.md 2026-12-08 09:59, heading "gap rows: first results"), with ONE part added
AFTER numbers were seen: the one-window rule of item 2 (2026-12-23, results/method/fric/CUFONE_PREREGISTRATION.md, pending item 90):
  1. quantity: e05 unchanged (99th percentile of 1 - minimum principal stretch over the cage elements that contain soft phase).
     sustained = the state at t 3.5 of the friction run; peak = maximum over the valid states of the window up to the FRICTION
     evaluation point (the 1.5 N m state if reached, else the intact-ROM state), with the value interpolated to that point.
  2. pass-list check: a pass-list design holds if sustained <= 15 % and both peaks <= 25 %; otherwise it is flagged (no class change).
     One value over its limit is enough for 'not holding', also when the other window has no read-out (holds_of, 2026-12-23).
  3. bias of TIED: friction minus tied (results/method/split/comp_by_design_merged.json): median, 5th-95th percentile, min, max.
  4. false-fail side: tied-fail designs (compression classes) whose tied value lies within the most negative measured difference
     of its limit are candidates for a pre-registered friction run.
usage: python fric_compression.py [workers=2]  -> results/method/fric/compression_under_friction.json
"""
import os, sys, json, time
from concurrent.futures import ProcessPoolExecutor
for k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ.setdefault(k, '1')
import numpy as np, xml.etree.ElementTree as ET
E = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); P = os.path.join(os.path.dirname(E), 'biocage_simulation_test_oct2026')
R = os.path.join(P, 'human_study/al_v2'); sys.path[:0] = [os.path.join(E, 'methods'), os.path.join(E, 'common')]
import e03_mu_req as e3, e05_compression as e5
SUS, PEAK, T_SUS = e5.SUSTAINED, e5.PEAK, 3.5
READ_PROGRAMS = ('methods/e05_compression.py', 'methods/e03_mu_req.py', 'common/xplt.py')
OUT = os.path.join(E, 'results/method/fric/compression_under_friction.json'); CACHE = os.path.join(E, 'results/method/fric/compression_under_friction_cache')


def holds_of(sustained, peaks):
    """The compression gate under real friction (limits: platform DECISIONS 2026-12-08 09:59). -> False / None / True.
    False (not holding): the sustained value is over its limit, or ONE available peak is over its limit. A limit that is passed cannot be
      un-passed by a window that has no read-out (rule of 2026-12-23, results/method/fric/CUFONE_PREREGISTRATION.md, pending item 90).
    None (no answer): nothing is over a limit and the sustained value or one of the two window peaks is missing (no pass by absence).
    True (holds): the sustained value and both window peaks are there and none is over its limit."""
    pk = [x for x in peaks if x is not None]
    if (sustained is not None and sustained > SUS) or any(x > PEAK for x in pk): return False
    if sustained is None or len(pk) < 2: return None
    return True


def one(job):
    p, wn, x, t_rom = job; cd = os.path.join(R, x['set'], x['case_dir'], 'w_' + wn); r = dict(design=p, window=wn, set=x['set'], case_dir=x['case_dir'], eval_point=x.get('eval_point'), mu=x.get('mu'))
    cf = os.path.join(CACHE, f"{x['set']}__{x['case_dir']}__{wn}.json")
    if os.path.exists(cf) and os.path.getmtime(cf) > max(os.path.getmtime(os.path.join(cd, 'case.xplt')), *(os.path.getmtime(os.path.join(E, q)) for q in READ_PROGRAMS)):
        c = json.load(open(cf))                            # 2026-12-13 (item 34 (c)): also not older than the read programs, and read at the SAME evaluation point
        if c.get('eval_point') == x.get('eval_point') and (x.get('eval_point') != 'ROM' or c.get('t_eval') == t_rom): return c
    try:
        import xplt
        root = ET.parse(os.path.join(cd, 'case.feb')).getroot(); names = [eb.get('name') for eb in root.find('Geometry').findall('Elements')]
        soft = [i + 1 for i, n in enumerate(names) if n.startswith('cage') and not n.endswith('_1.0')]      # as e05.main
        states = xplt.read(os.path.join(cd, 'case.xplt'))['states']; sch = json.load(open(os.path.join(cd, 'physio_schedule.json')))
        w = next(a for a in sch['windows'] if a['name'] == wn); br = e3.target_bracket(cd, sch)[wn]
        meas = lambda st: float(np.percentile(np.concatenate([e5.comp(st['elem']['Lagrange strain'][b]) for b in soft if b in st['elem']['Lagrange strain']]), e5.Q))
        sus = [s for s in states if abs(s['time'] - T_SUS) < 1e-3]; r['sustained'] = meas(sus[0]) if sus else None
        ev = x.get('eval_point'); t_ev = br['t'] if ev == '1.5Nm' and br['reached'] else (t_rom if ev == 'ROM' else None); r['t_eval'] = t_ev
        vt = [t for t in br['valid_times'] if t > w['t0'] + 1e-6]; by_t = {round(s['time'], 6): s for s in states}
        st = lambda t: by_t.get(round(t, 6)) or min(states, key=lambda s: abs(s['time'] - t))
        if t_ev is None or not vt: r['peak'] = None
        else:
            lo = [t for t in vt if t <= t_ev + 1e-9]; hi = [t for t in vt if t > t_ev + 1e-9]; vals = [meas(st(t)) for t in lo]
            if hi:                                         # value interpolated to the evaluation time between the two valid states around it
                ta = lo[-1] if lo else w['t0']; va = vals[-1] if lo else (r['sustained'] if r['sustained'] is not None else meas(st(hi[0]))); vb = meas(st(hi[0]))
                vals.append(va + (vb - va) * (t_ev - ta) / (hi[0] - ta) if hi[0] > ta else vb)
            r['peak'] = max(vals) if vals else None; r['n_states_peak'] = len(vals)
        r['window_check'] = br['check']
    except Exception as ex: r['error'] = repr(ex)[:200]
    os.makedirs(CACHE, exist_ok=True); json.dump(r, open(cf, 'w'))
    return r


if __name__ == '__main__':
    v = json.load(open(os.path.join(E, 'results/method/fric/verdicts.json'))); C = json.load(open(os.path.join(E, 'results/method/fric/compare.json')))
    trom = {(c['set'], c.get('case_dir'), c['window']): c.get('t_rom') for c in C}
    tied = json.load(open(os.path.join(E, 'results/method/split/comp_by_design_merged.json')))
    cls = json.load(open(os.path.join(E, 'results/method/split/verdict_classes_merged.json')))['classes']; passl = set(cls.get('PASS', []))
    jobs = [(p, wn, x, trom.get((x['set'], x['case_dir'], wn))) for p, d in sorted(v.items()) if not p.startswith('_') for wn, x in (d.get('windows') or {}).items()
            if wn in ('flexion', 'extension') and not x.get('placeholder') and x.get('set') and not x.get('inherited_from')]
    jobs.sort(key=lambda j: j[0] not in passl)             # pass-list designs first
    with ProcessPoolExecutor(int(sys.argv[1]) if len(sys.argv) > 1 else 2) as ex: rows = list(ex.map(one, jobs))
    D = {}
    for r in rows: D.setdefault(r['design'], {})[r['window']] = r
    designs = {}
    for p, ws in sorted(D.items()):
        t = tied.get(p, {}); sus = [w['sustained'] for w in ws.values() if w.get('sustained') is not None]
        d = dict(friction_verdict=v[p].get('verdict'), in_pass_list=p in passl, sustained_fric=max(sus) if sus else None, sustained_fric_by_window={k: w.get('sustained') for k, w in ws.items()},
                 sustained_tied=t.get('sustained'), peak_fric={k: w.get('peak') for k, w in ws.items()}, peak_tied={k: (t.get('windows', {}).get(k) or {}).get('peak') for k in ws},
                 mu={k: w.get('mu') for k, w in ws.items()}, eval_point={k: w.get('eval_point') for k, w in ws.items()}, errors={k: w['error'] for k, w in ws.items() if 'error' in w})
        d['holds'] = holds_of(d['sustained_fric'], d['peak_fric'].values())
        designs[p] = d
    q = lambda a: dict(n=len(a), median=float(np.median(a)), p5=float(np.percentile(a, 5)), p95=float(np.percentile(a, 95)), min=float(min(a)), max=float(max(a))) if a else dict(n=0)
    dsus = [d['sustained_fric'] - d['sustained_tied'] for d in designs.values() if d['sustained_fric'] is not None and d['sustained_tied'] is not None]
    dpk = {wn: [d['peak_fric'][wn] - d['peak_tied'][wn] for d in designs.values() if d['peak_fric'].get(wn) is not None and d['peak_tied'].get(wn) is not None] for wn in ('flexion', 'extension')}
    m_sus = min(dsus) if dsus else 0.0; m_pk = min((min(a) for a in dpk.values() if a), default=0.0)
    fail_cls = {p: k for k, ps in cls.items() if k.startswith('DESIGN/compression') and k != 'DESIGN/compression-under-friction' for p in ps}; cand = []   # the TIED compression classes
    for p, k in sorted(fail_cls.items()):
        t = tied.get(p, {}); s = t.get('sustained'); pk = max((w.get('peak') or 0 for w in (t.get('windows') or {}).values()), default=None)
        if 'sustained' in k and s is not None and s + min(m_sus, 0) <= SUS: cand.append(dict(design=p, cls=k, tied_sustained=s))
        if 'peak' in k and pk is not None and pk + min(m_pk, 0) <= PEAK: cand.append(dict(design=p, cls=k, tied_peak=pk))
    pl = {p: d for p, d in designs.items() if d['in_pass_list']}
    out = dict(time=time.strftime('%Y-%m-%dT%H:%M'), rule='platform DECISIONS 2026-12-08 09:59 (limits and quantity fixed before the read); one value over its limit decides also when the other window has no read-out: added 2026-12-23 after numbers were seen (CUFONE_PREREGISTRATION.md, pending item 90)', limits=dict(sustained=SUS, peak=PEAK),
               n_windows=len(rows), n_errors=sum(1 for r in rows if 'error' in r), n_designs=len(designs),
               pass_list=dict(n=len(pl), holds=sorted(p for p, d in pl.items() if d['holds'] is True), not_holding=sorted(p for p, d in pl.items() if d['holds'] is False),
                              incomplete=sorted(p for p, d in pl.items() if d['holds'] is None), missing=sorted(passl - set(pl))),
               friction_minus_tied=dict(sustained=q(dsus), peak_flexion=q(dpk['flexion']), peak_extension=q(dpk['extension'])),
               all_designs_not_holding=sorted(p for p, d in designs.items() if d['holds'] is False),
               false_fail_candidates=dict(margin_sustained=m_sus, margin_peak=m_pk, n_tied_compression_fail=len(fail_cls), candidates=cand), designs=designs, windows=rows)
    json.dump(out, open(OUT, 'w'), indent=1)
    print(json.dumps({k: out[k] for k in out if k not in ('designs', 'windows')}, indent=1))
