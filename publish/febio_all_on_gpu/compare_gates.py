"""Compare the gate reports written by a run in a fresh clone of the public repository with the reports shipped in it.
usage: python compare_gates.py <clone> <output.json>
For each gate: pass flag shipped / rerun, number of numeric values, largest absolute and relative difference of any
numeric value, the largest difference divided by the largest value of the same name (a
sum of near-zero forces differs in its last digits between GPU runs), and the values that differ by more than 1e-9 relative (path-like strings and times are ignored).
"""
import os, sys, json, subprocess
CL, OUT = os.path.abspath(sys.argv[1]), sys.argv[2]
GATES = ['gate1/gate1_report.json', 'gate1b/gate1b_report.json', 'gate1c/gate1c_report.json', 'gate1d/gate1d_report.json',
         'gate1e/gate1e_report.json']
SKIP = ('time', 'seconds', 'wall', 'elapsed', 'prov', 'git', 'host', 'date')


def leaves(o, pre=''):
    if isinstance(o, dict):
        for k, v in o.items():
            if not any(s in k.lower() for s in SKIP): yield from leaves(v, f'{pre}.{k}')
    elif isinstance(o, list):
        for i, v in enumerate(o): yield from leaves(v, f'{pre}[{i}]')
    elif isinstance(o, bool) or o is None or isinstance(o, str): yield pre, o
    elif isinstance(o, (int, float)): yield pre, float(o)


rep = dict(note='gate checks rerun from a fresh clone of this repository (config.json pointing at a FEBio 4 binary); '
                'shipped = the report committed in the repository, rerun = the new report', gates={})
for g in GATES:
    p = 'results/gpufe_verify/' + g
    old = json.loads(subprocess.run(['git', '-C', CL, 'show', 'HEAD:' + p], capture_output=True, check=True).stdout)
    new = json.load(open(os.path.join(CL, p)))
    a, b = dict(leaves(old)), dict(leaves(new)); mx_abs = mx_rel = mx_sc = 0.0; diff = []
    name = lambda k: __import__('re').sub(r'\[\d+\]', '', k).split('.')[-1]          # value name without list indices
    scale = {}
    for k, v in a.items():
        if isinstance(v, float): scale[name(k)] = max(scale.get(name(k), 0.0), abs(v))
    for k in sorted(set(a) | set(b)):
        x, y = a.get(k), b.get(k)
        if isinstance(x, float) and isinstance(y, float):
            d = abs(x - y); r = d / max(abs(x), abs(y), 1e-300) if d else 0.0
            mx_abs, mx_rel = max(mx_abs, d), max(mx_rel, r); mx_sc = max(mx_sc, d / max(scale.get(name(k), 0.0), 1e-300) if d else 0.0)
            if r > 1e-9: diff.append(dict(key=k, shipped=x, rerun=y))
        elif x != y and not (isinstance(x, str) and isinstance(y, str) and ('/' in x or '/' in y)):
            diff.append(dict(key=k, shipped=x, rerun=y))
    rep['gates'][g.split('/')[0]] = dict(passed_shipped=old.get('all_passed'), passed_rerun=new.get('all_passed'),
                                        numeric_values=sum(isinstance(v, float) for v in b.values()),
                                        max_abs_diff=mx_abs, max_rel_diff=mx_rel, max_diff_over_largest_value_of_same_name=mx_sc, n_diff_over_1e9_rel=len(diff), diffs=diff[:20])
json.dump(rep, open(OUT, 'w'), indent=1)
for g, r in rep['gates'].items():
    print(f"{g:7s} passed shipped {r['passed_shipped']} rerun {r['passed_rerun']}  values {r['numeric_values']}  "
          f"max rel diff {r['max_rel_diff']:.2e}  max diff / largest value of that name {r['max_diff_over_largest_value_of_same_name']:.2e}  over 1e-9: {r['n_diff_over_1e9_rel']}")
