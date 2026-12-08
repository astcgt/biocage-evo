"""Read-out of ONE friction window directory outside the verdict chain (pilots): the posterior cage translation at the intact range of motion,
by the same rule as ops/fric_compare.py at_intact_rom (cage node mean - C4 endplate mean, valid states of methods/e03 target_bracket,
interpolated to the intact rotation), plus the window check of e03. fric_compare.py runs at import, so its rule is repeated here and
checked against results/method/fric/compare.json with --baseline.
usage: python ops/pilot_window_read.py <window dir> <window name> [out.json]
       python ops/pilot_window_read.py --baseline <set> <case_dir> <window>     (must reproduce compare.json)"""
import os, sys, json, numpy as np
E = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); R = os.path.join(os.path.dirname(E), 'biocage_simulation_test_oct2026', 'human_study', 'al_v2') + '/'
sys.path[:0] = [os.path.join(E, 'methods'), os.path.join(E, 'common')]
import e03_mu_req as e3, e04_dislocation as e4
INTACT = dict(flexion=0.1009, extension=0.1286, LB_right=0.0713, LB_left=0.0717, AR_left=0.0905, AR_right=0.0907)   # as ops/fric_compare.py


def read(cd, wn):
    sch = json.load(open(os.path.join(cd, 'physio_schedule.json'))); br = e3.target_bracket(cd, sch)[wn]
    c3 = e4.read_log(os.path.join(cd, 'C3pot.txt')); cn = e4.read_log(os.path.join(cd, 'cage_nodes.txt')); c4 = e4.read_log(os.path.join(cd, 'C4_endplate_nodes.txt'))
    pts = []
    for t in br['valid_times']:
        th = float(np.linalg.norm(e4.nearest(c3, t)[0][2][3:6])); u = np.array(list(e4.nearest(cn, t)[0].values())).mean(0) - np.array(list(e4.nearest(c4, t)[0].values())).mean(0)
        pts.append((th, t, float(np.hypot(u[0], u[1])), float(-u[0])))
    out = dict(window_dir=os.path.relpath(cd, R), window=wn, target_reached=bool(br['reached']), t_target=br['t'], window_check=br['check'], n_valid=len(pts))
    i = [w['name'] for w in sch['windows']].index(wn); w = sch['windows'][i]   # 2026-12-08: the 2 % moment rule of e03 again, from the end of the first PRODUCTION increment (t0 + 0.05) on.
    rows = e3.rigid_drive_rows(cd, sch) if e3.drive_mode(cd) == 'rigid_relative' else e3.drive_rows(cd)   # A window step below 0.05 resolves the restart transient inside that increment (one drop of |M|), which the production step never sees.
    M = {tt: d[i + 1][e3.COL[w['dof']]] for tt, d in rows if (i + 1) in d}; v = [abs(M[t]) for t in br['valid_times'] if t >= w['t0'] + 0.05 - 1e-9 and t in M]
    out.update(monotonic_from_first_production_increment=all(v[k] >= 0.98 * v[k - 1] for k in range(1, len(v))), n_states_from_first_production_increment=len(v))
    R0 = INTACT[wn]; k = next((i for i, p in enumerate(pts) if p[0] >= R0), None)
    if k is None: out.update(rom_reached=False, rot_max_deg=float(np.degrees(pts[-1][0])) if pts else None, u_h_last=pts[-1][2] if pts else None, post_last=pts[-1][3] if pts else None, t_last=pts[-1][1] if pts else None); return out
    a, b = (pts[k - 1], pts[k]) if k > 0 else (pts[k], pts[k]); fr = (R0 - a[0]) / (b[0] - a[0]) if b[0] > a[0] else 0
    out.update(rom_reached=True, rot_max_deg=float(np.degrees(pts[-1][0])), t_rom=a[1] + fr * (b[1] - a[1]), u_h_at_rom=a[2] + fr * (b[2] - a[2]), post_at_rom=a[3] + fr * (b[3] - a[3]))
    return out


if __name__ == '__main__':
    if sys.argv[1] == '--baseline':
        s, d, wn = sys.argv[2:5]; r = read(R + f'{s}/{d}/w_{wn}', wn)
        c = next(x for x in json.load(open(os.path.join(E, 'results/method/fric/compare.json'))) if (x['set'], x.get('case_dir'), x['window']) == (s, d, wn))
        dif = {k: (c.get(k), r.get(k)) for k in ('rom_reached', 't_rom', 'u_h_at_rom', 'post_at_rom')}
        ok = c.get('rom_reached') == r.get('rom_reached') and all(c.get(k) is None or abs(c[k] - r[k]) < 1e-9 for k in ('t_rom', 'u_h_at_rom', 'post_at_rom') if r.get(k) is not None or c.get(k) is not None)
        print(json.dumps(dict(baseline_ok=bool(ok), stored_vs_read=dif))); sys.exit(0 if ok else 1)
    r = read(os.path.abspath(sys.argv[1]), sys.argv[2])
    if len(sys.argv) > 3: json.dump(r, open(sys.argv[3], 'w'), indent=1)
    print(json.dumps(r, indent=1))
