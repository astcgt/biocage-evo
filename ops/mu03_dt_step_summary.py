"""MU03_DT_STEP summary (pre-registration results/method/fric/MU03_DT_STEP_PREREGISTRATION.md): platform pending item 39 (b)(c).
Reads results/method/fric/mu03_dt_step/<design>_<window>_read.json (window step 0.005) and <design>_<window>_base_read.json (the same window at the
production step, pilot_mu03Gr / pilot_mu03r), both written by ops/pilot_window_read.py, plus gate 1 (pilot_window_read.py --baseline on p061, p086).
Question 1 (step effect): 5 comparisons; all |d post| <= U and |d u_h| <= U -> 通過; any above -> 不通過; fewer than 4 computable -> 算不出; gate 1 fails -> 無法判定.
Question 2: class and read-out of p079 extension, p086 flexion, p146 flexion.
usage: python ops/mu03_dt_step_summary.py   -> results/method/fric/mu03_dt_step.json"""
import os, sys, json, subprocess
E = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = os.path.join(E, 'results/method/fric/mu03_dt_step'); A = '../biocage_simulation_test_oct2026/human_study/al_v2/'
U = 0.031
STEP = [('p061', 'extension', 'pilot_mu03Grdt', 'pilot_mu03Gr'), ('p129', 'extension', 'pilot_mu03Grdt', 'pilot_mu03Gr'), ('p079', 'flexion', 'pilot_mu03rdt5', 'pilot_mu03r'),
        ('p086', 'extension', 'pilot_mu03rdt5', 'pilot_mu03r'), ('p146', 'extension', 'pilot_mu03rdt5', 'pilot_mu03r')]
NEW = [('p079', 'extension'), ('p086', 'flexion'), ('p146', 'flexion')]
GATE = [('pilot_mu03Gr', 'p061', 'extension'), ('pilot_mu03r', 'p086', 'extension')]


def load(f):
    f = os.path.join(D, f); return json.load(open(f)) if os.path.exists(f) else None


def klass(r, cd, w):
    sfx = '' if w == 'extension' else '_' + w
    if r is None:
        if os.path.exists(os.path.join(E, A, cd, 'time_limit_hit_' + w)): return '時限內算不完'
        return '沒有運算' if not os.path.exists(os.path.join(E, A, cd, 'w_' + w, 'case.log')) else '算不出'
    if not r.get('rom_reached'):
        log = open(os.path.join(E, A, cd, 'w_' + w, 'case.log'), errors='ignore').read()[-4000:]
        return '算不出' if 'E R R O R' in log else ('時限內算不完' if os.path.exists(os.path.join(E, A, cd, 'time_limit_hit_' + w)) else '作廢（正常結束但沒到原始活動度）')
    return '算得出' if r.get('monotonic_from_first_production_increment') else '算得出但讀值不可用'


def main():
    g = []
    for s, p, w in GATE:
        r = subprocess.run([sys.executable, os.path.join(E, 'ops/pilot_window_read.py'), '--baseline', s, p, w], capture_output=True, text=True, cwd=E)
        g.append(dict(set=s, design=p, window=w, ok=r.returncode == 0, out=r.stdout.strip()[-400:]))
    ok1 = all(x['ok'] for x in g); rows = []
    for p, w, s_new, s_base in STEP:
        a, b = load(f'{p}_{w}_read.json'), load(f'{p}_{w}_base_read.json'); ka, kb = klass(a, f'{s_new}/{p}', w), ('算得出' if b and b.get('rom_reached') else '基準沒有讀值')
        row = dict(design=p, window=w, small_step=s_new, production_step=s_base, class_small=ka, class_base=kb)
        if ka == '算得出' and kb == '算得出':
            row.update(d_post=a['post_at_rom'] - b['post_at_rom'], d_uh=a['u_h_at_rom'] - b['u_h_at_rom'], post_small=a['post_at_rom'], post_base=b['post_at_rom'], t_rom_small=a['t_rom'], t_rom_base=b['t_rom'])
            row['within_U'] = abs(row['d_post']) <= U and abs(row['d_uh']) <= U
        rows.append(row)
    comp = [r for r in rows if 'within_U' in r]
    v = '無法判定' if not ok1 else ('算不出' if len(comp) < 4 else ('通過' if all(r['within_U'] for r in comp) else '不通過'))
    new = []
    for p, w in NEW:
        a = load(f'{p}_{w}_read.json'); k = klass(a, f'pilot_mu03rdt5/{p}', w)
        new.append(dict(design=p, window=w, class_small=k, post_at_rom=(a or {}).get('post_at_rom') if k == '算得出' else None, u_h_at_rom=(a or {}).get('u_h_at_rom') if k == '算得出' else None))
    out = dict(preregistration='results/method/fric/MU03_DT_STEP_PREREGISTRATION.md', U_mm=U, gate1=g, gate1_ok=ok1, step_effect=rows, n_computable=len(comp),
               max_abs_d_post=max((abs(r['d_post']) for r in comp), default=None), max_abs_d_uh=max((abs(r['d_uh']) for r in comp), default=None), verdict=v, new_windows=new)
    json.dump(out, open(os.path.join(E, 'results/method/fric/mu03_dt_step.json'), 'w'), indent=1, ensure_ascii=False)
    print(json.dumps(dict(verdict=v, n=len(comp), max_d_post=out['max_abs_d_post'], max_d_uh=out['max_abs_d_uh'], new=[(x['design'], x['class_small']) for x in new]), ensure_ascii=False))


if __name__ == '__main__':
    main()
