"""Compiles every specification at both heights; prints refusals and contact area. usage: python check.py"""
import sys, json, os, glob
EVO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../../..')); sys.path.insert(0, EVO + '/ops'); import geom_compile as G
HERE = os.path.dirname(os.path.abspath(__file__)); os.makedirs(HERE + '/build', exist_ok=True)
for f in sorted(glob.glob(HERE + '/I-0*.spec.json')):
    for d in ('0.800', '0.500'):
        s = json.load(open(f)); s['base_mesh'] = s['base_mesh'].replace('0.800', d); o = f'{HERE}/build/{s["name"]}_d{d}'
        rep, a = G.compile_spec(s, o + '.npz'); json.dump(rep, open(o + '.report.json', 'w'), indent=1, ensure_ascii=False); c = rep['checks']
        print(s['name'], d, 'BUILT' if rep['built'] else 'REFUSED', [k for k, v in c.items() if not v['ok']], 'void', c['S4_void']['void_fraction_through_both_endplates'], 'facevoid', c['S4_void']['void_face_fraction_top'], c['S4_void']['void_face_fraction_bottom'],
              'area', round(c['C1_touches_both_endplates']['top_columns'] * .04, 2), round(c['C1_touches_both_endplates']['bottom_columns'] * .04, 2), 'thin', c['S5_min_feature']['fraction'], 'unsup', c['S5_overhang']['fraction'], 'C2', c['C2_no_contact_over_void']['quads'], 'hard', rep['hard_fraction'], rep['log'])
