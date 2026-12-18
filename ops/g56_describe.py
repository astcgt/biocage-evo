"""G56 description (not a verdict; pre-registration results/method/fric/G56_PREREGISTRATION.md, 'describe' list): for every design whose
full-Newton G window was used although it ended with an error after its evaluation point, and that also has a small-step window
(pilot_g56Grdt), read the small-step window with the same program (ops/rel56_read.py window()) and report the difference.
Also: the moment monotonicity up to the evaluation state of those full-Newton windows (ops/pilot_window_read.py read()).
usage: python3 ops/g56_describe.py   -> results/method/fric/g56_describe.json"""
import os, sys, json
E = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); A = os.path.join(os.path.dirname(E), 'biocage_simulation_test_oct2026/human_study/al_v2')
sys.path.insert(0, os.path.join(E, 'ops')); import rel56_read as R, pilot_window_read as pw
e3 = pw.e3


def mono_to_eval(cd, wn):
    """pilot_window_read's 2 % moment rule, from the first production increment up to the 1.5 N m state only (the state the verdict reads)."""
    sch = json.load(open(os.path.join(cd, 'physio_schedule.json'))); br = e3.target_bracket(cd, sch)[wn]
    i = [w['name'] for w in sch['windows']].index(wn); w = sch['windows'][i]
    rows = e3.rigid_drive_rows(cd, sch) if e3.drive_mode(cd) == 'rigid_relative' else e3.drive_rows(cd)
    M = {tt: d[i + 1][e3.COL[w['dof']]] for tt, d in rows if (i + 1) in d}
    v = [abs(M[t]) for t in br['valid_times'] if t >= w['t0'] + 0.05 - 1e-9 and t in M and (br['t'] is None or t <= br['t'] + 1e-9)]
    return dict(monotonic_to_eval=all(v[k] >= 0.98 * v[k - 1] for k in range(1, len(v))), n_states_to_eval=len(v), t_eval=br['t'])
rows = json.load(open(os.path.join(E, 'results/method/fric/g56_readout.json')))['stage2']['rows']; out = {}
for p, x in sorted(rows.items()):
    for w, g in x['G_windows'].items():
        if g.get('end') == 'normal' or 'Grdt' in (g.get('source') or ''): continue
        o = dict(source=g['source'], end=g['end'], eval_point=g['eval_point'], posterior_mm=g['posterior_mm'], any_direction_mm=g['any_direction_mm'])
        try: m = pw.read(os.path.join(A, g['source'], 'w_' + w), w); o['monotonic_from_first_production_increment'] = m.get('monotonic_from_first_production_increment'); o.update(mono_to_eval(os.path.join(A, g['source'], 'w_' + w), w))
        except Exception as e: o['monotonic_error'] = str(e)[:200]
        sd = os.path.join(A, 'pilot_g56Grdt', p, 'w_' + w)
        if os.path.isdir(sd):
            s = R.window(sd, w); o['small_step'] = dict(end=s.get('end'), eval_point=s.get('eval_point'), posterior_mm=s.get('posterior_mm'), any_direction_mm=s.get('any_direction_mm'))
            if s.get('eval_point') == g['eval_point'] and s.get('posterior_mm') is not None:
                o['d_posterior_full_minus_small_mm'] = g['posterior_mm'] - s['posterior_mm']; o['d_any_full_minus_small_mm'] = g['any_direction_mm'] - s['any_direction_mm']
        out[f'{p} {w}'] = o
json.dump(dict(note='description, not a verdict', windows=out), open(os.path.join(E, 'results/method/fric/g56_describe.json'), 'w'), indent=1)
for k, o in out.items(): print(k, o.get('monotonic_from_first_production_increment'), o.get('monotonic_to_eval'), o.get('n_states_to_eval'), o.get('small_step', {}).get('end'), o.get('d_posterior_full_minus_small_mm'))
