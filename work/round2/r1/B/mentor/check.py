"""Compiles every specification at both heights. usage: python check.py [IDs]"""
import sys, json, os, glob, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); EVO = os.path.abspath(HERE + '/../../../../..'); sys.path.insert(0, EVO + '/ops'); import geom_compile as G
os.makedirs(HERE + '/build', exist_ok=True)
for f in sorted(glob.glob(HERE + '/I-??*.spec.json')):
    if sys.argv[1:] and not any(a in f for a in sys.argv[1:]): continue
    for d in ('0.800', '0.500'):
        s = json.load(open(f)); s['base_mesh'] = s['base_mesh'].replace('0.800', d); o = f'{HERE}/build/{s["name"]}_d{d}'
        rep, a = G.compile_spec(s, o + '.npz'); json.dump(rep, open(o + '.report.json', 'w'), indent=1, ensure_ascii=False); c = rep['checks']
        F = G.fields(np.load(G.base_path(s), allow_pickle=True)); hs = a['solid'] & a['hard']; ar = lambda m, k: round(float((m & (F['layer'] == k)).sum()) * .04, 2)
        print(s['name'], d, 'BUILT' if rep['built'] else 'REFUSED', [k for k, v in c.items() if not v['ok']], 'void', c['S4_void']['void_fraction_through_both_endplates'], 'facevoid', c['S4_void']['void_face_fraction_top'], c['S4_void']['void_face_fraction_bottom'],
              'area top/bot', ar(a['solid'], F['K'] - 1), ar(a['solid'], 0), 'hard', ar(hs, F['K'] - 1), ar(hs, 0), 'thin', c['S5_min_feature']['fraction'], 'unsup', c['S5_overhang']['fraction'], 'C2', c['C2_no_contact_over_void']['quads'], 'C3', c['C3_recessed_columns']['columns'], 'hardfrac', rep['hard_fraction'], rep['log'])
