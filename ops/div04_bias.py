"""Label check DIV-04 (bias of the designs without a rule verdict): share of open designs per family (A / B), gradient, fabrication and
E_soft tercile, against 2 x the overall share. Written 2026-12-11; the 2026-11-18 result (results/method/split/div04_noncomputable_bias.json)
was computed without a recorded program, so this program first reproduces it from that file's open list (--check) and then counts the
open designs of the current merged lists.
Features: design list = results/method/mu_req_field.csv (149 designs with a case); family A / B, gradient, fabrication, E_soft from the
platform's human_study/al_v2/points.json; tercile cuts = 'nearest' 1/3 and 2/3 percentiles, each cut in the upper class (2.818 / 7.438 MPa).
Population (2026-12-26, pending item 102, the implementer's choice until the PI answers): the designs of mu_req_field.csv that have a point in
points.json. A design without a point (a round-2 free-form design: no family / gradient / E_soft in that parameter space, some of one material)
is not put into a class; the output names them (left_out) and those of them without a verdict (left_out_open).
usage: python ops/div04_bias.py [--check]      writes results/method/split/div04_noncomputable_bias_<YYYYMMDD>.json (not with --check)
"""
import os, sys, csv, json, time
import numpy as np
E = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rows = [r['design'] for r in csv.DictReader(open(os.path.join(E, 'results/method/mu_req_field.csv')))]         # every design with a case
PTS = os.path.join(os.path.dirname(E), 'biocage_simulation_test_oct2026', 'human_study/al_v2/points.json')
x_of = {'p%03d' % q['id']: q['x'] for q in json.load(open(PTS))['points']}
ids = [p for p in rows if p in x_of]; LEFT_OUT = sorted(p for p in rows if p not in x_of)                       # the 149 designs with a point; the others are named, not classed
feat = {p: dict(family=x_of[p]['design'], gradient=x_of[p]['grad'], fabrication=x_of[p]['fab'], E_soft=float(x_of[p]['E_soft'])) for p in ids}
OLD = json.load(open(os.path.join(E, 'results/method/split/div04_noncomputable_bias.json')))
# tercile cuts: the 1/3 and 2/3 percentiles of the 149 E_soft values, 'nearest' rule (2.818 / 7.438 MPa; the 2026-11-18 file shows them
# rounded, 2.82 / 7.44), each cut belongs to the upper class; this rule reproduces the 2026-11-18 class sizes 49 / 50 / 50
cuts = [float(c) for c in np.percentile([f['E_soft'] for f in feat.values()], [100 / 3, 200 / 3], method='nearest')]
for f in feat.values(): f['E_soft_tercile'] = 'low' if f['E_soft'] < cuts[0] else ('mid' if f['E_soft'] < cuts[1] else 'high')


def count(open_ids):
    open_ids = set(open_ids) & set(feat)
    n = len(feat); ov = len(open_ids) / n; out = dict(n=n, open=sorted(open_ids), overall=ov, limit=2 * ov, E_soft_cuts=[round(c, 2) for c in cuts])
    for key in ('family', 'gradient', 'fabrication', 'E_soft_tercile'):
        g = {}
        for p, f in feat.items():
            x = g.setdefault(f[key], dict(open=0, n=0)); x['n'] += 1; x['open'] += p in open_ids
        for x in g.values(): x['rate'] = round(x['open'] / x['n'], 3); x['over'] = x['open'] / x['n'] > 2 * ov
        out[key] = g
    out['any_over'] = sorted(f'{k}={v}' for k in ('family', 'gradient', 'fabrication', 'E_soft_tercile') for v, x in out[k].items() if x['over'])
    return out


old = OLD
rep = count(set(old['open'])); same = all(rep[k][v]['open'] == old[k][v]['open'] and rep[k][v]['n'] == old[k][v]['n'] for k in ('family', 'gradient', 'fabrication', 'E_soft_tercile') for v in old[k])
print('reproduction of 2026-11-18:', 'identical counts' if same else 'DIFFERENT counts', '| cuts', rep['E_soft_cuts'], 'vs', old.get('E_soft_cuts'))
if '--check' in sys.argv: sys.exit(0 if same else 1)
lists = json.load(open(os.path.join(E, 'results/method/split/verdict_lists_merged.json')))
cur = count(set(lists['open'])); cur.update(population='designs with a point in human_study/al_v2/points.json', left_out=LEFT_OUT, left_out_open=sorted(set(lists['open']) & set(LEFT_OUT)))
cur.update(generated=time.strftime('%Y-%m-%dT%H:%M'), source='verdict_lists_merged.json open list + mu_req_field.csv features (ops/div04_bias.py)', reproduction_of_20261118=same)
out = os.path.join(E, 'results/method/split', 'div04_noncomputable_bias_' + time.strftime('%Y%m%d') + '.json'); json.dump(cur, open(out, 'w'), indent=1)
print(f"open {len(cur['open'])}/{cur['n']} overall {cur['overall']:.3f} limit {cur['limit']:.3f}; over: {cur['any_over']}; left out {len(LEFT_OUT)} designs without a point ({len(cur['left_out_open'])} of them open)")
for k in ('family', 'gradient', 'fabrication', 'E_soft_tercile'): print(' ', k, {v: f"{x['open']}/{x['n']} {x['rate']}" for v, x in cur[k].items()})
print('->', os.path.relpath(out, E))
