"""Read-out of the friction ramp test MURAMP (pre-registration results/method/fric/MURAMP_PREREGISTRATION.md, 2026-12-13).

Test: a friction window restarted from the mu 0.3 insertion checkpoint ramps the C3 rotation to the intact range of motion (t 3.5 -> 3.9),
holds that posture, and lowers the friction coefficient linearly (deck key mu_tail, e.g. 0.3 at t 3.9 -> 0.03 at t 4.9). The read-out is the
cage translation against the friction coefficient.

Quantities (same definition as ops/fric_compare.py / ops/pilot_window_read.py): u(t) = mean displacement of the cage nodes - mean displacement
of the C4 endplate nodes (model frame: x anterior +, so posterior = -u_x); in-plane = hypot(u_x, u_y).
  d(t)        = |u_xy(t) - u_xy(t_hold)|, the in-plane change since the start of the hold (mu still 0.3)
  mu_onset    = friction coefficient at which d first reaches ONSET_MM (0.10 mm), linear interpolation between the two logged states
  mu_limit    = friction coefficient at which the total posterior translation first exceeds 0.55 mm or the total in-plane translation first
                exceeds 1.0 mm (PI limits); 'above 0.3' when a limit is already exceeded at the start of the hold
  direction   = unit vector of u_xy(onset) - u_xy(t_hold), and its dominant axis
A window is 'resolved' when it has an onset, or when it ended NORMAL without one (onset below the last coefficient). A window that stopped
before an onset is 'stopped_unresolved' (the coefficient at the stop is reported; it is not an onset).

usage: python ops/muramp_read.py <window dir> [out.json]
       python ops/muramp_read.py --set <set> [<set> ...]     every w_* of the sets -> results/method/muramp/<set>__<design>__<window>.json + summary.json
       python ops/muramp_read.py --test
"""
import os, sys, json, glob, re, numpy as np
E = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); R = os.path.join(os.path.dirname(E), 'biocage_simulation_test_oct2026', 'human_study', 'al_v2') + '/'
sys.path[:0] = [os.path.join(E, 'methods'), os.path.join(E, 'common')]
OUT = os.path.join(E, 'results/method/muramp')
ONSET_MM, POST_LIM, ANY_LIM, U_READ = 0.10, 0.55, 1.0, 0.031
DOF = dict(Rx=3, Ry=4, Rz=5)


def read_log(path):
    out, t = {}, None
    for line in open(path):
        if line.startswith('*Time'): t = float(line.split('=')[1]); out[t] = {}
        elif line[:1].isdigit() and t is not None:
            v = line.split(','); out[t][int(v[0])] = np.array([float(a) for a in v[1:]])
    return out


def mu_at(t, mu0, tail):
    """Friction coefficient at time t: mu0 x the piecewise-linear factor of mu_tail (factor 1 before its first point, constant after its last)."""
    if not tail or t <= tail[0][0]: return mu0 * (tail[0][1] if tail and t >= tail[0][0] else 1.0)
    for (ta, fa), (tb, fb) in zip(tail, tail[1:]):
        if t <= tb: return mu0 * (fa + (fb - fa) * (t - ta) / (tb - ta))
    return mu0 * tail[-1][1]


def crossing(xs, ys, level):
    """First index where ys reaches level, and the interpolated x there (xs = friction coefficient along the run). None when never reached."""
    for i, y in enumerate(ys):
        if y >= level:
            if i == 0: return 0, xs[0]
            y0 = ys[i - 1]; f = (level - y0) / (y - y0) if y != y0 else 1.0
            return i, xs[i - 1] + f * (xs[i] - xs[i - 1])
    return None, None


def series(times, U, th, mu0, tail, t_hold):
    """Pure read-out from logged states. times: list; U: (n, 3) cage-minus-C4 displacement; th: (n,) drive rotation (rad)."""
    times = np.asarray(times, float); U = np.asarray(U, float); k = [i for i, t in enumerate(times) if t >= t_hold - 1e-6]
    out = dict(n_states=int(len(times)), t_end=float(times[-1]) if len(times) else None, hold_reached=bool(k))
    if not k: return out
    i0 = k[0]; u0 = U[i0]; mus = [mu_at(t, mu0, tail) for t in times[i0:]]; d = [float(np.hypot(*(u[:2] - u0[:2]))) for u in U[i0:]]
    post = [-float(u[0]) for u in U[i0:]]; inpl = [float(np.hypot(u[0], u[1])) for u in U[i0:]]
    out.update(t_hold_state=float(times[i0]), theta_hold_rad=float(th[i0]), theta_drift_rad=float(np.max(np.abs(np.asarray(th[i0:]) - th[i0]))),
               posterior_mm_at_hold=post[0], inplane_mm_at_hold=inpl[0], mu_end=mus[-1], d_end_mm=d[-1], posterior_mm_end=post[-1], inplane_mm_end=inpl[-1],
               d_max_mm=max(d))
    io, mo = crossing(mus, d, ONSET_MM)
    if io is not None:
        v = U[i0 + io][:2] - u0[:2]; n = v / (np.linalg.norm(v) or 1.0); ax = ('anterior' if n[0] > 0 else 'posterior') if abs(n[0]) >= abs(n[1]) else ('+y' if n[1] > 0 else '-y')
        out.update(mu_onset=float(mo), t_onset_state=float(times[i0 + io]), onset_direction_xy=[float(n[0]), float(n[1])], onset_axis=ax)
    else: out.update(mu_onset=None)
    lim = [max(p / POST_LIM, q / ANY_LIM) for p, q in zip(post, inpl)]
    if lim[0] >= 1.0: out.update(mu_limit='above ' + repr(mu0), limit_kind='posterior' if post[0] > POST_LIM else 'any-direction')
    else:
        il, ml = crossing(mus, lim, 1.0)
        out.update(mu_limit=(float(ml) if il is not None else None), limit_kind=(('posterior' if post[il] > POST_LIM else 'any-direction') if il is not None else None))
    out['curve'] = [dict(t=float(t), mu=float(m), d_mm=float(a), posterior_mm=float(p), inplane_mm=float(q)) for t, m, a, p, q in zip(times[i0:], mus, d, post, inpl)]
    return out


def read(wd):
    wd = os.path.normpath(wd); wn = os.path.basename(wd)[2:]; cd = os.path.dirname(wd)
    sch = json.load(open(os.path.join(wd, 'physio_schedule.json'))); prm = json.load(open(cd + '_params.json'))
    hold = sch['physio_hold']; tail = [(float(t), float(f)) for t, f in prm['mu_tail']]; mu0 = float(prm['mu']); t_hold = 3.5 + float(hold['ramp'])
    w = next(x for x in sch['windows'] if x['name'] == wn)
    cn = read_log(os.path.join(wd, 'cage_nodes.txt')); c4 = read_log(os.path.join(wd, 'C4_endplate_nodes.txt')); c3 = read_log(os.path.join(wd, 'C3pot.txt'))
    times = sorted(t for t in cn if t in c4 and t in c3 and t > 3.5 + 1e-9)
    U = [np.array(list(cn[t].values())).mean(0) - np.array(list(c4[t].values())).mean(0) for t in times]
    th3 = {t: c3[t][2][DOF[w['dof']]] for t in times}; th_start = min(c3, key=lambda a: abs(a - 3.5)); th0 = c3[th_start][2][DOF[w['dof']]] if abs(th_start - 3.5) < 0.03 else None
    log = open(os.path.join(wd, 'case.log'), errors='ignore').read()[-6000:] if os.path.exists(os.path.join(wd, 'case.log')) else ''
    ended = 'NORMAL' if 'N O R M A L' in log else ('ERROR' if 'E R R O R' in log else 'running or not started')
    # 2026-12-13 06:11 (file time; committed only 2026-12-14 in 98b5c57), after the pre-registration commit and before any window ended (first end 07:19): a window with the lane's end record and no end line in its log was
    # stopped from outside (watchdog, time cap); a window without an end record is 'running' whatever its states show (before: 'not_computable_ramp').
    if ended == 'running or not started' and os.path.exists(os.path.join(os.path.dirname(wd), 'resources' + ('' if wn == 'extension' else '_' + wn) + '.json')): ended = 'STOPPED'
    # 2026-12-14 19:24-19:29, after the final read: the lane's 6-hour cap kills the launcher before it writes the end record, but leaves TIME_CAP_<window>;
    # such a window is stopped, not running (it moves between two unresolved states; no count of the rule changes).
    if ended == 'running or not started' and os.path.exists(os.path.join(os.path.dirname(wd), 'TIME_CAP_' + wn)): ended = 'STOPPED'
    out = dict(window_dir=os.path.relpath(wd, R), window=wn, ended=ended, watchdog='watchdog' in log, mu0=mu0, mu_tail=tail, hold=hold,
               theta_target_rad=float(hold['frac']) * float(sch['rot_rad'][wn]) * w['sign'], onset_mm=ONSET_MM)
    if not times: out.update(hold_reached=False, n_states=0, status='running' if ended == 'running or not started' else 'not_computable_ramp'); return out
    out.update(series(times, U, [th3[t] for t in times], mu0, tail, t_hold))
    if out.get('hold_reached') and th0 is not None: out['theta_rel_hold_rad'] = float(out['theta_hold_rad'] - th0)   # rotation since the window start (the drive is relative)
    t_last = tail[-1][0]
    if ended == 'running or not started': out['status'] = 'running'
    elif not out['hold_reached']: out['status'] = 'not_computable_ramp'
    elif out.get('mu_onset') is not None: out['status'] = 'onset'
    elif ended == 'NORMAL' and out['t_end'] >= t_last - 1e-6: out['status'] = 'no_onset_to_end'
    else: out['status'] = 'stopped_unresolved'
    out['resolved'] = out['status'] in ('onset', 'no_onset_to_end')
    return out


def selftest():
    tail = [(3.9, 1.0), (4.9, 0.1)]; ok = abs(mu_at(3.6, 0.3, tail) - 0.3) < 1e-12 and abs(mu_at(4.4, 0.3, tail) - 0.165) < 1e-12 and abs(mu_at(5.5, 0.3, tail) - 0.03) < 1e-12
    t = [3.6, 3.9, 4.1, 4.3, 4.5]; U = [[0.0, 0, 0], [-0.2, 0, 0], [-0.2, 0, 0], [-0.25, 0, 0], [-0.45, 0, 0]]   # hold at 3.9; 0.05 mm at t 4.3 (mu 0.192), 0.25 mm at t 4.5 (mu 0.138)
    r = series(t, U, [0.1] * 5, 0.3, tail, 3.9)
    ok &= r['hold_reached'] and abs(r['mu_onset'] - (0.192 + (0.10 - 0.05) / 0.20 * (0.138 - 0.192))) < 1e-9 and r['onset_axis'] == 'posterior' and r['mu_limit'] is None
    r2 = series(t, [[0.0, 0, 0], [-0.6, 0, 0], [-0.6, 0, 0], [-0.6, 0, 0], [-0.6, 0, 0]], [0.1] * 5, 0.3, tail, 3.9)
    ok &= r2['mu_limit'] == 'above 0.3' and r2['mu_onset'] is None
    r3 = series([3.6, 3.7], U[:2], [0.1] * 2, 0.3, tail, 3.9); ok &= r3['hold_reached'] is False
    r4 = series(t, [[0, 0, 0], [0, 0.2, 0], [0, 0.2, 0], [0, 0.5, 0], [0, 1.3, 0]], [0.1] * 5, 0.3, tail, 3.9)   # lateral slip: any-direction limit between the last two states
    ok &= r4['onset_axis'] == '+y' and r4['limit_kind'] == 'any-direction' and 0.138 < r4['mu_limit'] < 0.192
    print('muramp_read selftest', 'OK' if ok else 'FAIL'); return bool(ok)


if __name__ == '__main__':
    a = sys.argv[1:]
    if not a: sys.exit(__doc__)
    if a[0] == '--test': sys.exit(0 if selftest() else 1)
    if a[0] == '--set':
        os.makedirs(OUT, exist_ok=True); rows = []
        for s in a[1:]:
            for wd in sorted(glob.glob(R + s + '/p*/w_*')):
                if not os.path.exists(os.path.join(wd, 'cage_nodes.txt')): continue
                r = read(wd); d = re.search(r'(p\d{3})', os.path.relpath(wd, R)).group(1)
                json.dump(r, open(os.path.join(OUT, f'{s}__{d}__{r["window"]}.json'), 'w'), indent=1)
                rows.append(dict(set=s, design=d, **{k: v for k, v in r.items() if k != 'curve'}))
        json.dump(dict(rows=rows), open(os.path.join(OUT, 'summary.json'), 'w'), indent=1)
        for r in rows: print(r['set'], r['design'], r['window'], r['status'], r.get('mu_onset'), r.get('onset_axis'), r.get('mu_limit'), r.get('mu_end'), r.get('t_end'))
    else:
        r = read(a[0])
        if len(a) > 1: json.dump(r, open(a[1], 'w'), indent=1)
        print(json.dumps({k: v for k, v in r.items() if k != 'curve'}, indent=1))
