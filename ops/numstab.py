"""NUMSTAB read-out and verdict (pre-registration results/method/fric/NUMSTAB_PREREGISTRATION.md).
Same-input replicates of the verdict runs of the pass designs (PI 2026-12-14). Reads, with the programs the verdict uses:
  window  ops/pilot_window_read.py read() at the intact range of motion (ROM) + methods/e04_dislocation.py at 1.5 N m (fields of ops/fric_compare.py)
  cycles  methods/e10_cycles.py (extension-peak posterior series, state, largest in-plane peak)
usage: python ops/numstab.py gate     (gate 2: the read of the PRODUCTION windows reproduces results/method/fric/verdicts.json to 1e-6 mm)
       python ops/numstab.py read     (gate 2, then the replicates, then the verdict -> results/method/fric/numstab.json)"""
import os, sys, json, subprocess
E = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); A = os.path.join(os.path.dirname(E), 'biocage_simulation_test_oct2026', 'human_study', 'al_v2')
sys.path.insert(0, os.path.join(E, 'ops')); import pilot_window_read as pw
D = os.path.join(E, 'results/method/fric/numstab'); os.makedirs(D, exist_ok=True)
U = 0.031; LIM_ANY = 1.0
WIN = [(p, w) for p in ('p036', 'p110', 'p094') for w in ('flexion', 'extension')]; CYC = ['p036', 'p110']
verd = json.load(open(os.path.join(E, 'results/method/fric/verdicts.json')))


def e04(wd, tag):
    o = os.path.join(D, tag + '.e04.json')
    r = subprocess.run(['timeout', '1500', sys.executable, os.path.join(E, 'methods/e04_dislocation.py'), wd, o], capture_output=True, text=True)
    if r.returncode or not os.path.exists(o): return dict(error=r.stderr[-400:])
    x = json.load(open(o))['windows']; x = next(iter(x.values())) if len(x) == 1 else {}
    if not isinstance(x, dict) or 'cage_translation_tied_mm' not in x: return dict(error='no window record: %r' % (x if not isinstance(x, dict) else list(x))[:300])
    u = x['cage_translation_tied_mm']   # as ops/fric_compare.py: fric_translation_mm = hypot(u0, u1), fric_posterior_mm = -u0, fric_reached = target_reached
    return dict(fric_reached=x['target_reached'], fric_translation_mm=float((u[0] ** 2 + u[1] ** 2) ** 0.5), fric_posterior_mm=-u[0])


def read_window(wd, w, tag):
    r = pw.read(wd, w); x = e04(wd, tag)
    r.update(fric_reached=x.get('fric_reached'), u_h_at_1p5Nm=x.get('fric_translation_mm'), post_at_1p5Nm=x.get('fric_posterior_mm'), e04_error=x.get('error'))
    json.dump(r, open(os.path.join(D, tag + '_read.json'), 'w'), indent=1); return r


def gate():
    rows = []
    for p, w in WIN:
        v = verd[p]['windows'][w]; r = read_window(os.path.join(A, v['set'], v['case_dir'], 'w_' + w), w, f'{p}_{w}_base')
        dif = {k: (None if v.get(k) is None or r.get(k) is None else abs(v[k] - r[k])) for k in ('post_at_rom', 'u_h_at_rom', 'post_at_1p5Nm', 'u_h_at_1p5Nm')}
        key = ('post_at_1p5Nm', 'u_h_at_1p5Nm') if v['eval_point'] == '1.5Nm' else ('post_at_rom', 'u_h_at_rom')
        rows.append(dict(design=p, window=w, eval_point=v['eval_point'], diff=dif, ok=all(dif[k] is not None and dif[k] <= 1e-6 for k in key)))
    return rows


def window_row(p, w, base):
    v = verd[p]['windows'][w]; wd = os.path.join(A, 'pilot_numstab_r', p, 'w_' + w); sfx = '' if w == 'extension' else '_' + w
    row = dict(design=p, window=w, eval_point=v['eval_point'])
    if not os.path.exists(os.path.join(wd, 'case.log')): row['class'] = '沒有運算'; return row
    if os.path.exists(os.path.join(A, 'pilot_numstab_r', p, 'time_limit_hit_' + w)): row['class'] = '時限內算不完'
    r = read_window(wd, w, f'{p}_{w}_rep'); k = ('post_at_1p5Nm', 'u_h_at_1p5Nm') if v['eval_point'] == '1.5Nm' else ('post_at_rom', 'u_h_at_rom')
    reached = (r.get('fric_reached') if v['eval_point'] == '1.5Nm' else r.get('rom_reached')) and r.get(k[0]) is not None
    log = open(os.path.join(wd, 'case.log'), errors='ignore').read()[-4000:]
    row.update(termination='NORMAL' if 'N O R M A L' in log else ('ERROR' if 'E R R O R' in log else 'none'), reached=bool(reached),
               monotonic=r.get('monotonic_from_first_production_increment'), rep={x: r.get(x) for x in k}, prod={x: v.get(x) for x in k})
    if not reached: row.setdefault('class', '算不出'); return row
    row.update(d_post=r[k[0]] - v[k[0]], d_uh=r[k[1]] - v[k[1]], other_point=dict(rep_post_rom=r.get('post_at_rom'), prod_post_rom=v.get('post_at_rom'), rep_post_1p5=r.get('post_at_1p5Nm'), prod_post_1p5=v.get('post_at_1p5Nm')))
    row['ok'] = bool(row['monotonic'] and abs(row['d_post']) <= U and abs(row['d_uh']) <= U); row['class'] = '算得出'
    return row


def cycle_row(p):
    wd = os.path.join(A, 'pilot_numstab_c', p, 'w_flexion'); row = dict(design=p)
    if not os.path.exists(os.path.join(wd, 'case.log')): row['class'] = '沒有運算'; return row
    o = os.path.join(D, p + '_cyc_rep.json'); r = subprocess.run([sys.executable, os.path.join(E, 'methods/e10_cycles.py'), wd, o], capture_output=True, text=True)
    if r.returncode or not os.path.exists(o): row.update(**{'class': '算不出'}, error=r.stderr[-400:]); return row
    a = json.load(open(o)); b = json.load(open(os.path.join(E, 'results/method/e10/cyc8m03', p + '.json')))
    sa, sb = a['steady_state']['at_extension_peak'], b['steady_state']['at_extension_peak']; va, vb = sa.get('values', []), sb.get('values', [])
    complete = a['completed_cycles'] == 8 and len(va) == 8
    row.update(t_end=a['t_end'], complete=complete, state_rep=sa.get('state') if complete else None, state_prod=sb.get('state'), max_inplane_rep=a.get('max_inplane_mm'),
               max_inplane_prod=b.get('max_inplane_mm'), peaks_rep=[round(x, 4) for x in va], peaks_prod=[round(x, 4) for x in vb],
               time_limit_hit=os.path.exists(os.path.join(A, 'pilot_numstab_c', p, 'time_limit_hit_flexion')))
    if not complete: row['class'] = '時限內算不完' if row['time_limit_hit'] else '算不出'; return row
    row['max_abs_d_peak'] = max(abs(x - y) for x, y in zip(va, vb)); row['class'] = '算得出'
    row['ok'] = bool(row['state_rep'] == row['state_prod'] and row['max_abs_d_peak'] <= U and (row['max_inplane_rep'] or 9) <= LIM_ANY)
    return row


def main():
    g = gate(); gok = all(x['ok'] for x in g)
    if sys.argv[1:2] == ['gate']: print(json.dumps(g, ensure_ascii=False, indent=1)); print('GATE2', 'OK' if gok else 'FAILED'); return
    win = [window_row(p, w, None) for p, w in WIN]; cyc = [cycle_row(p) for p in CYC]; rows = win + cyc
    if not gok: v = '算不出'
    elif any(r['class'] == '沒有運算' for r in rows): v = '無法判定'
    else: v = '通過' if all(r.get('ok') for r in rows) else '不通過'
    per = {p: all(r.get('ok') for r in rows if r['design'] == p) for p in ('p036', 'p110', 'p094')}
    out = dict(preregistration='results/method/fric/NUMSTAB_PREREGISTRATION.md', U_mm=U, gate2=g, gate2_ok=gok, windows=win, cycles=cyc, verdict=v, design_stable=per)
    json.dump(out, open(os.path.join(E, 'results/method/fric/numstab.json'), 'w'), indent=1, ensure_ascii=False)
    print(json.dumps(dict(verdict=v, design_stable=per, windows=[(r['design'], r['window'], r['class'], r.get('d_post'), r.get('d_uh')) for r in win],
                          cycles=[(r['design'], r['class'], r.get('state_rep'), r.get('max_abs_d_peak')) for r in cyc]), ensure_ascii=False))


if __name__ == '__main__':
    main()
