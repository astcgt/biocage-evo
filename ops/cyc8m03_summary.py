"""Read-out and summary of the 8-cycle runs at mu 0.3 (CYC8M03; pre-registration results/method/e10/CYC8M03_PREREGISTRATION.md, commit 5f0c025).
Written 2026-12-11, AFTER the pre-registration and after the runs ended (disclosed in the conclusion audit). It does not change the read-out:
it runs methods/e10_cycles.py (commit ef57121, unchanged) once per design as a separate process and applies the pre-registered rule to its output.
  complete   = the read-out program finds all 8 extension peaks and all 8 returns to neutral (NOT the 'normal' field of resources.json:
               for process-G runs that field is the insertion stage's and reads true on windows that stopped)
  state      = steady_state.at_extension_peak.state of the program (steady / settling / ratcheting)
  class      = complete + steady or settling -> meets the necessary condition; complete + ratcheting -> DESIGN/cyclic-ratcheting;
               not complete -> [NUM]/cycles-not-computable (cycles done and the state then are reference only)
usage: python ops/cyc8m03_summary.py [--read]     (--read: run e10_cycles.py for designs without an output file; without it only summarise)
"""
import sys, os, json, glob, re, subprocess, hashlib
from concurrent.futures import ThreadPoolExecutor
E = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); P = os.path.join(os.path.dirname(E), 'biocage_simulation_test_oct2026'); A = os.path.join(P, 'human_study/al_v2')
OUT = os.path.join(E, 'results/method/e10/cyc8m03'); os.makedirs(OUT, exist_ok=True)
PROD = 'p036 p063 p065 p066 p067 p077 p094 p105 p110 p111 p124 p131 p139 p146'.split()
PROG = 'p039 p052 p064 p082 p083 p088 p101 p120 p121 p129 p140'.split()
PAIRS = [('p077', 'p139'), ('p082', 'p088')]; N = 8; NOISE = 0.03


def peaks_inplane(d):
    """2026-12-14 (PI: a convergence problem of a design that fails anyway needs no fix): every computed cycle peak of the read-out, with the time
    of the converged state it was read at, so that a stopped series can still be judged by the peaks it did compute (ops/collect_split.py)."""
    return [dict(cycle=k + 1, window=w, t_nominal=(4.0 if w == 'flexion' else 5.0) + 2 * k, t_state=x['t'], inplane_mm=round(x['inplane_mm'], 4))
            for k, pk in enumerate(d.get('peaks', [])) for w, x in pk.items() if x]


def window(p):
    if p in PROD: return os.path.join(A, 'pilot_cyc8m03rN', p, 'w_flexion')
    d = [x for x in glob.glob(os.path.join(A, 'pilot_cyc8m03GN', p + '_gpu*')) if os.path.isfile(os.path.join(x, 'resources.json'))]
    assert len(d) == 1, (p, d)                       # one run directory per design (a second one would be an undeclared rerun)
    return os.path.join(d[0], 'w_flexion')


def log_end(wd):
    f = os.path.join(wd, 'case.log'); n = os.path.getsize(f)
    with open(f, 'rb') as h: h.seek(max(0, n - 3_000_000)); s = h.read().decode('utf8', 'ignore')
    term = 'NORMAL' if 'N O R M A L   T E R M I N A T I O N' in s else 'ERROR' if 'E R R O R   T E R M I N A T I O N' in s else 'none'
    conv = re.findall(r'converged at time : ([0-9.eE+-]+)', s)
    msgs = [m.strip() for m in re.findall(r'^.*(?:negative jacobian|Max\. nr of retries|dtmin|FATAL|Zero diagonal|diverg|NaN|nan detected).*$', s, re.M | re.I)]
    return dict(termination=term, last_converged_in_log_tail=float(conv[-1]) if conv else None, last_messages=msgs[-3:], log_bytes=n)


def read(p):
    wd = window(p); out = os.path.join(OUT, p + '.json')
    if os.path.isfile(out): return p, 0, ''
    r = subprocess.run([sys.executable, os.path.join(E, 'methods/e10_cycles.py'), wd, out], capture_output=True, text=True)
    return p, r.returncode, r.stderr[-600:]


def main():
    if '--read' in sys.argv:
        with ThreadPoolExecutor(6) as ex:
            for p, rc, err in ex.map(read, PROD + PROG): print(p, 'read-out exit', rc, err.replace('\n', ' | ')[-300:])
    rows = {}
    for p in PROD + PROG:
        wd = window(p); f = os.path.join(OUT, p + '.json'); row = dict(route='general insertion (rN)' if p in PROD else 'process G (GN)', window=os.path.relpath(wd, P), **log_end(wd))
        rd = os.path.dirname(wd); rf = [x for x in ('resources_flexion.json', 'resources.json') if os.path.isfile(os.path.join(rd, x))]
        res = json.load(open(os.path.join(rd, rf[0]))) if rf else {}
        row.update(resources_file=rf[0] if rf else None, resources_normal=res.get('normal'), wall_h=round(res.get('wall_s', 0) / 3600, 2), gpu=res.get('gpu'))
        if not os.path.isfile(f): row.update(read_out='no output', complete=False, cls='[NUM]/cycles-not-computable', peaks_done=0, neutral_done=0, t_end=None, state_reference=None)
        else:
            d = json.load(open(f)); s = d['steady_state']['at_extension_peak']; v = s.get('values', []); ch = s.get('changes', [])
            complete = d['completed_cycles'] == N and len(v) == N
            row.update(read_out='ok', t_end=d['t_end'], neutral_done=d['completed_cycles'], peaks_done=len(v), complete=complete, baseline=d['baseline'],
                       peak_posterior_mm=[round(x, 4) for x in v], changes_mm=[round(x, 4) for x in ch], state=s.get('state') if complete else None,
                       state_reference=None if complete else s.get('state'), last_ratio=s.get('last_ratio', s.get('shrink_ratio')), total_drift_mm=(v[-1] - v[0]) if len(v) > 1 else None,
                       neutral_state=d['steady_state']['at_neutral'].get('state'), max_inplane_mm=d['max_inplane_mm'], peaks_inplane=peaks_inplane(d))
            row['cls'] = ('meets the necessary condition (%s)' % s['state'] if s.get('state') in ('steady', 'settling') else 'DESIGN/cyclic-ratcheting') if complete else '[NUM]/cycles-not-computable'
        rows[p] = row
    # gate 3 (replicates): difference of the cycle-to-cycle changes at the extension peak over the cycles BOTH members computed
    g3 = []
    for a, b in PAIRS:
        ca, cb = rows[a].get('changes_mm', []), rows[b].get('changes_mm', []); k = min(len(ca), len(cb))
        dv = [round(abs(x - y), 4) for x, y in zip(ca[:k], cb[:k])]
        g3.append(dict(pair=[a, b], complete=[rows[a]['complete'], rows[b]['complete']], common_changes=k, abs_diff_mm=dv, max_abs_diff_mm=max(dv) if dv else None,
                       evaluable_as_registered=bool(rows[a]['complete'] and rows[b]['complete'])))
    done = [p for p in rows if rows[p]['complete']]
    cnt = lambda ps: dict(n=len(ps), complete=sum(rows[p]['complete'] for p in ps),
                          **{c: sum(rows[p]['cls'].startswith(c) for p in ps) for c in ('meets', 'DESIGN/cyclic-ratcheting', '[NUM]/cycles-not-computable')})
    # comparison with the mu 0.35 runs of 2026-11-22 (prediction: p036 and p124 keep accumulating, with larger changes per cycle)
    old = {}
    for p in ('p036', 'p124'):
        try: o = json.load(open(os.path.join(E, 'results/method/e10/pilot_cyc8vrN_%s.json' % p)))['steady_state']['at_extension_peak']; old[p] = dict(state=o.get('state'), changes_mm=[round(x, 4) for x in o.get('changes', [])])
        except OSError as ex: old[p] = dict(error=repr(ex))
    sha = hashlib.sha256(open(os.path.join(E, 'methods/e10_cycles.py'), 'rb').read()).hexdigest()
    S = dict(pre_registration='results/method/e10/CYC8M03_PREREGISTRATION.md (commit 5f0c025)', program='methods/e10_cycles.py', program_sha256=sha,
             rule='complete = 8 extension peaks and 8 returns to neutral read by the program; state = steady_state.at_extension_peak.state',
             counts=dict(all=cnt(PROD + PROG), general_insertion=cnt(PROD), process_G=cnt(PROG)), complete_designs=done, gate3_replicates=g3,
             gate3_evaluable=all(g['evaluable_as_registered'] for g in g3), mu035=old,
             resources_normal_but_window_stopped=[p for p in rows if rows[p]['resources_normal'] and not rows[p]['complete']], designs=rows)
    json.dump(S, open(os.path.join(E, 'results/method/e10/cyc8m03_summary.json'), 'w'), indent=1, ensure_ascii=False)
    print(json.dumps(S['counts'])); print('gate 3:', json.dumps(g3)); print('resources normal but window stopped:', S['resources_normal_but_window_stopped'])
    for p, r in rows.items():
        print(p, r['route'][:9], 'term', r['termination'], 't_end', r['t_end'], 'peaks', r['peaks_done'], 'state', r.get('state') or '(ref %s)' % r.get('state_reference'), '|', r['cls'], '|', r.get('changes_mm'), r['last_messages'][-1:] )


if __name__ == '__main__': main()
