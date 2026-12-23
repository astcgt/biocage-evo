"""Development read-out (no verdict) for platform pending item 92: why does the slip of the release step change with the
size of its first increment (registration GPUFE_V6R: 22 to 58 times the V6 bound, made at t 2.01)?

What: per design, five runs from the same stored state at t 2 with stop rule E and the deterministic option:
        c1   = registered run v6r_reg_<design>_c1    (increments 0.01, deck tolerances)
        fine = registered run v6r_reg_<design>_fine  (increments 0.005)
        q, e = development runs dev_v6f_<design>_q / _e (increments 0.0025 / 0.00125, to t 2.02)
        t    = development run dev_v6f_<design>_t    (increments 0.01, tolerances / 10, to t 2.02)
      slip = mean cage node displacement - mean C4 endplate node displacement (vector, mm), read at T_READ = 2.01, where
      the registered difference is already complete, and at 2.02 as a check that it stays.
        d0 = |c1 - fine|, d1 = |fine - q|, d2 = |q - e|;  r1 = d1 / d0, r2 = d2 / d1;
        tol = |t - c1| / d0;  toward = |t - e| / |c1 - e|.
Why:  two causes were not separated by the registration: (a) the increment size itself, (b) a first deck increment that
      the stop rule accepts too early.
How:  class of a design, bands fixed before the first run:
        'increment'  = tol < TOL_SMALL and r1 <= R_MAX and r2 <= R_MAX   (the differences fall with the increment)
        'tolerance'  = tol >= TOL_LARGE and toward <= TOWARD            (tighter tolerances at the deck increment
                                                                          take the answer most of the way to the finest)
        'neither'    = everything else
        'not counted' = a run is missing, did not reach T_CHECK, or was cut before T_READ
      overall = the common class when all designs agree, else 'mixed'. Development only: no verdict, no status change.
usage: python3 v06j_first_increment_read.py <output tag> <design> [...]      [out=<dir of the reports>, for tests]
"""
# preflight-env: /opt/tljh/user/bin/python3
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, '..', '..', 'results', 'gpufe_verify', 'v2')
T_READ = 2.01; T_CHECK = 2.02; BOUND_FLOOR_MM = 0.031; BOUND_REL = 1e-3
TOL_SMALL = 0.2; TOL_LARGE = 0.5; TOWARD = 0.5; R_MAX = 0.70; R_FIRST = (0.35, 0.70)
LEGS = dict(c1='v6r_reg_%s_c1', fine='v6r_reg_%s_fine', q='dev_v6f_%s_q', e='dev_v6f_%s_e', t='dev_v6f_%s_t')


def leg(out, name):
    p = os.path.join(out, 'v20_window_%s.json' % name)
    if not os.path.exists(p): return None
    r = json.load(open(p)); rows = [x for x in r.get('rows', []) if x['t'] > 2 + 1e-9]
    at = lambda t: next((x for x in rows if abs(x['t'] - t) < 1e-7), None)
    slip = lambda x: [a - b for a, b in zip(x['cage_mean'], x['c4_mean'])] if x else None
    upto = [x for x in rows if x['t'] <= T_READ + 1e-7]
    return dict(name=name, stop=str(r.get('stop')), slip_read=slip(at(T_READ)), slip_check=slip(at(T_CHECK)),
                increments_to_read=len(upto), iterations_to_read=sum(x['iters'] for x in upto), cuts_to_read=sum(x.get('cuts') or 0 for x in upto),
                first_dt=float('%.6g' % (rows[0]['t'] - 2)) if rows else None, first_res_N=rows[0]['res'] if rows else None, first_iters=rows[0]['iters'] if rows else None,
                max_res_to_read_N=max((x['res'] for x in upto), default=None))


def dist(a, b): return sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5


def design(out, d):
    L = {k: leg(out, v % d) for k, v in LEGS.items()}; o = dict(legs=L, why=[])
    for k, v in L.items():
        if v is None: o['why'].append(k + ': no report')
        elif v['slip_read'] is None or v['slip_check'] is None: o['why'].append('%s: did not reach t %g (%s)' % (k, T_CHECK, v['stop']))
        elif v['cuts_to_read']: o['why'].append('%s: cut before t %g' % (k, T_READ))
    if o['why']: o['class'] = 'not counted'; return o
    for key, tag in (('read', 'slip_read'), ('check', 'slip_check')):
        s = {k: v[tag] for k, v in L.items()}
        d0, d1, d2 = dist(s['c1'], s['fine']), dist(s['fine'], s['q']), dist(s['q'], s['e'])
        bound = BOUND_REL * max(sum(x * x for x in s['c1']) ** 0.5, BOUND_FLOOR_MM)
        o[key] = dict(slip_mm={k: float('%.6g' % (sum(x * x for x in v) ** 0.5)) for k, v in s.items()}, bound_mm=float('%.4g' % bound),
                      d0_mm=d0, d1_mm=d1, d2_mm=d2, d0_over_bound=float('%.4g' % (d0 / bound)), d2_over_bound=float('%.4g' % (d2 / bound)),
                      r1=float('%.4g' % (d1 / d0)) if d0 else None, r2=float('%.4g' % (d2 / d1)) if d1 else None,
                      tol=float('%.4g' % (dist(s['t'], s['c1']) / d0)) if d0 else None,
                      toward=float('%.4g' % (dist(s['t'], s['e']) / dist(s['c1'], s['e']))) if dist(s['c1'], s['e']) else None,
                      t_vs_e_over_bound=float('%.4g' % (dist(s['t'], s['e']) / bound)))
    m = o['read']
    if None in (m['r1'], m['r2'], m['tol'], m['toward']): o['class'] = 'neither'; o['why'].append('a difference is zero')
    elif m['tol'] < TOL_SMALL and m['r1'] <= R_MAX and m['r2'] <= R_MAX:
        o['class'] = 'increment'; o['first_order'] = bool(R_FIRST[0] <= m['r1'] <= R_FIRST[1] and R_FIRST[0] <= m['r2'] <= R_FIRST[1])
    elif m['tol'] >= TOL_LARGE and m['toward'] <= TOWARD: o['class'] = 'tolerance'
    else: o['class'] = 'neither'
    return o


def main(designs, out=None):
    out = out or OUT
    rep = dict(t_read=T_READ, t_check=T_CHECK, bands=dict(tol_small=TOL_SMALL, tol_large=TOL_LARGE, toward=TOWARD, r_max=R_MAX, r_first_order=R_FIRST),
               note='development read-out, no verdict', designs={d: design(out, d) for d in designs})
    cl = [v['class'] for v in rep['designs'].values()]
    rep['overall'] = cl[0] if len(set(cl)) == 1 else 'mixed'
    return rep


if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if not x.startswith('out=')]; o = next((x[4:] for x in sys.argv[1:] if x.startswith('out=')), None)
    rep = main(a[1:], o); path = os.path.join(o or OUT, 'v06j_first_increment_%s.json' % a[0])
    json.dump(rep, open(path, 'w'), indent=1)
    for d, v in rep['designs'].items(): print(d, v['class'], v.get('first_order'), {k: v['read'][k] for k in ('d0_over_bound', 'd2_over_bound', 'r1', 'r2', 'tol', 'toward', 't_vs_e_over_bound')} if 'read' in v else v['why'])
    print('saved', os.path.basename(path), 'OVERALL', rep['overall'])
