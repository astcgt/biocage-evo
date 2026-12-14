"""Detail of the small-step pilot windows of MU03_DT_EXT (and p104 of MU03_DT_PILOT2): where the invalid states and the moment drops are,
and the two valid states that bracket the intact range of motion. Added on 2026-12-09, AFTER the pre-registration (commit 4072912) and after
the runs: it is a validity check of the read-outs, it changes no class and no shift. Reads through ops/pilot_window_read.py (same rules).
usage: python ops/mu03_dt_ext_window_detail.py     ->  results/method/fric/mu03_dt_ext/window_detail.json"""
import os, sys, json
E = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(E, 'ops'))
import pilot_window_read as P
e3, e4 = P.e3, P.e4
out = {}
for p in 'p104 p064 p082 p121 p071 p095 p116 p127 p128'.split():
    cd = P.R + f'pilot_mu03Grdt/{p}/w_extension'; wn = 'extension'
    sch = json.load(open(cd + '/physio_schedule.json')); br = e3.target_bracket(cd, sch)[wn]
    i = [w['name'] for w in sch['windows']].index(wn); w = sch['windows'][i]
    vt = list(br['valid_times']); c3 = e4.read_log(cd + '/C3pot.txt')
    allt = sorted(t for t in (c3.keys() if isinstance(c3, dict) else [x[0] for x in c3]) if t >= w['t0'] - 1e-9)
    inv = [t for t in allt if min(abs(t - v) for v in vt) > 1e-9]
    rows = e3.rigid_drive_rows(cd, sch) if e3.drive_mode(cd) == 'rigid_relative' else e3.drive_rows(cd)
    M = {tt: d[i + 1][e3.COL[w['dof']]] for tt, d in rows if (i + 1) in d}
    v = [(t, abs(M[t])) for t in vt if t in M]
    drops = [(round(v[k][0], 5), round(v[k - 1][1], 1), round(v[k][1], 1)) for k in range(1, len(v)) if v[k][1] < 0.98 * v[k - 1][1]]
    rf = 'results/method/fric/mu03_dt_pilot2_p104_read.json' if p == 'p104' else f'results/method/fric/mu03_dt_ext/{p}_read.json'
    tr = json.load(open(os.path.join(E, rf)))['t_rom']; a = max(t for t in vt if t <= tr); b = min(t for t in vt if t >= tr)
    out[p] = dict(read_file=rf, t0=w['t0'], n_all=len(allt), n_valid=len(vt), n_invalid_listed=len(inv), invalid_t_min=min(inv) if inv else None,
                  invalid_t_max=max(inv) if inv else None, n_invalid_after_first_production_increment=sum(1 for t in inv if t >= w['t0'] + 0.05),
                  t_rom=tr, bracket=(a, b), bracket_gap=b - a, n_invalid_inside_bracket=sum(1 for t in inv if a < t < b),
                  n_moment_drops=len(drops), moment_drops_t_before_after=drops, drop_t_max=max(d[0] for d in drops) if drops else None,
                  n_drops_after_first_production_increment=sum(1 for d in drops if d[0] >= w['t0'] + 0.05 - 1e-9))
json.dump(out, open(os.path.join(E, 'results/method/fric/mu03_dt_ext/window_detail.json'), 'w'), indent=1)
for p, r in out.items(): print(p, r['n_all'], r['n_invalid_listed'], r['invalid_t_min'], r['invalid_t_max'], r['n_invalid_inside_bracket'], r['n_moment_drops'], r['drop_t_max'], r['n_drops_after_first_production_increment'], round(r['bracket_gap'], 5))
