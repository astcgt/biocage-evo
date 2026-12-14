"""V19: gpufe results in the FEBio plot-file format, read by the same verdict programs (methods/e03, e04, e05, e07).
roundtrip <case dir> <tag>    FEBio plot file -> gpufe/xplt_write.py -> file; the verdict programs must give the same
                              output for the two files (compared as JSON text; 'provenance' and the directory name 'case'
                              left out). Controls: every stress value, every Lagrange strain value, every displacement
                              value moved by one float32 step (one variable at a time): the comparison must see it.
                              PASS: file data identical, every program output identical, every program gives numbers,
                              every control caught, every program reacts to at least one control.
recompute <case dir> <tag>    the nodal displacements of every FEBio state are put into the gpufe model of the same deck,
                              xplt_write.fields() computes stress and Lagrange strain, the result is written as a plot
                              file, read back and goes through the verdict programs.
                              Noise: the plot file stores the displacements in float32. The same computation is repeated
                              with a second rounding error of the same size (uniform within half a float32 step, fixed
                              seed); N(key) = the largest change of the numbers with that key name in a program output.
                              A number is flagged when |gpufe - FEBio| > max(REL x |FEBio|, 3 N(key)), REL = 1 %; a
                              difference of structure (text, true / false, missing) is always flagged.
                              Controls: gpufe stress x (1 + c REL), gpufe Lagrange strain x (1 + c REL), c = 2 must be
                              flagged in a program that reads the variable, c = 0.5 must add no flag.
                              PASS: 0 flagged numbers, every program gives numbers, the four controls as expected.
gpufe <run dir> <case dir> <tag>   a gpufe run (v20_window.py with plot=1) as a case directory: plot file and logs of
                              the run, deck / schedule / cage layout of the FEBio case; the verdict programs must run
                              and give numbers; the cage translation of e04 is compared with the slip in the run report.
onoff <tag with plot> <tag without plot> <tag>   two v20_window.py runs of the same input, with and without plot=1: the plot
                              output must not change the run. PASS: both finished, the same increments (times), the same
                              number of iterations in every increment, C3 position / rotation vector and the cage / C4
                              mean displacements equal within 1e-9 (mm, rad). (Registered 2026-12-14: not passed; two
                              runs of the same input differ by more than this without any plot output, so this mode
                              cannot separate the plot output from the scatter of the solver. Use 'state'.)
state <tag of a plot=2 run> <tag>   the plot call leaves the solver unchanged: v20_window.py with plot=2 takes a fingerprint
                              of the whole solver state before and after every plot call. PASS: run finished, a check at
                              every increment, every pair the same, the fingerprint covers every array of the saved
                              state and of the element groups, only the allowed object types are not walked, the first
                              plot call of the process changes only the kernel table, and both control sets (first
                              increment, final state) are caught and undone.
e03 runs only for a tied case (it refuses other cases). Plot copies go to <OUT>/runs/v19_<tag>/ and are removed at the end.
usage: CUDA_VISIBLE_DEVICES=n python v19_plot.py roundtrip|recompute|gpufe|onoff|state ..."""
# preflight-env: /opt/tljh/user/bin/python3
import os, sys, json, time, shutil, numpy as np
from prov import provenance, save, OUT, ROOT
if __name__ != '__main__': raise SystemExit(0)                        # imported (load check): no run
sys.path[:0] = [os.path.join(ROOT, 'methods'), os.path.join(ROOT, 'common')]
import xplt, xplt_write as W
import e03_mu_req as e3, e04_dislocation as e4, e05_compression as e5, e07_interface_shear as e7
mode = sys.argv[1]; REL = 0.01
if mode == 'onoff':
    ra, rb = (json.load(open(os.path.join(OUT, 'v20_window_' + t + '.json'))) for t in sys.argv[2:4]); A, B = ra['rows'], rb['rows']
    rep = dict(prov=provenance(), mode=mode, runs=sys.argv[2:4], plot=[ra.get('plot'), rb.get('plot')], stop=[ra['stop'], rb['stop']], same_case=ra['case'] == rb['case'],
               same_options=ra['prov']['opts'] == rb['prov']['opts'], increments=[len(A), len(B)], iterations=[sum(r['iters'] for r in A), sum(r['iters'] for r in B)])
    rep['same_times'] = len(A) == len(B) and all(abs(x['t'] - y['t']) <= 1e-12 for x, y in zip(A, B))
    rep['same_iterations'] = [x['iters'] for x in A] == [y['iters'] for y in B]
    rep['max_abs_diff'] = max([float(np.abs(np.array(x[k][:n]) - np.array(y[k][:n])).max()) for x, y in zip(A, B) for k, n in (('c3', 6), ('cage_mean', 3), ('c4_mean', 3)) if k in x and k in y], default=None) if rep['same_times'] else None
    rep['pass'] = bool(rep['plot'] == [True, False] and rep['stop'] == ['finished', 'finished'] and rep['same_case'] and rep['same_options'] and rep['same_times'] and rep['same_iterations']
                       and rep['max_abs_diff'] is not None and rep['max_abs_diff'] <= 1e-9)
    print(json.dumps({k: v for k, v in rep.items() if k != 'prov'}, indent=1)); print(save('v19_onoff_' + sys.argv[4], rep)); raise SystemExit(0)
if mode == 'state':
    # the plot call leaves the solver unchanged: read-out of a run of v20_window.py with plot=2 (fingerprint of the whole solver
    # state before and after every plot call, verify/statefp.py). usage: v19_plot.py state <tag of the window run> <tag>
    r = json.load(open(os.path.join(OUT, 'v20_window_' + sys.argv[2] + '.json'))); ps = r.get('plot_state') or {}; n = len(r['rows'])
    ALLOWED = ['builtins.function', 'nvmath.sparse.advanced.direct_solver.DirectSolver']            # not walked: no arrays of the model state
    NEED = ['bit_positions', 'bit_group_G', 'bit_rigid_body', 'random_number']
    cs = ps.get('controls', [])
    def ctl_ok(c):
        k = c['checks']; return (all(v['caught'] and v['restored'] for v in k.values()) and all(x in k for x in NEED)
                                 and any(x.startswith('no_restore_') for x in k) and any(x.startswith('bit_pass_') for x in k))
    rep = dict(prov=provenance(), mode=mode, run=sys.argv[2], case=r['case'], stop=r['stop'], increments=n, iterations=sum(x['iters'] for x in r['rows']),
               calls=ps.get('calls'), same=ps.get('same'), first_diff=ps.get('first_diff'), leaves=ps.get('leaves'), required=ps.get('required'), missing=ps.get('missing'),
               skipped=ps.get('skipped'), first_call_diff=ps.get('first_call_diff'), kernel_table=ps.get('kernel_table'), seconds=ps.get('seconds'),
               controls=[dict(t=c['t'], ok=ctl_ok(c), checks={k: [v['caught'], v['restored']] for k, v in c['checks'].items()}) for c in cs])
    rep['checks'] = dict(finished=r['stop'] == 'finished', every_increment=bool(n) and ps.get('calls') == n, all_same=ps.get('same') == ps.get('calls') and ps.get('first_diff') is None,
                         covers_state=ps.get('missing') == [] and (ps.get('required') or 0) > 0, skipped_allowed=set(ps.get('skipped') or ['?']) <= set(ALLOWED),
                         first_call_only_kernel_table=set(ps.get('first_call_diff') if ps.get('first_call_diff') is not None else ['?']) <= {'s._cfun.keys'},
                         controls_first_and_final=len(cs) == 2 and all(ctl_ok(c) for c in cs))
    rep['pass'] = all(rep['checks'].values())
    print(json.dumps({k: v for k, v in rep.items() if k != 'prov'}, indent=1)); print(save('v19_state_' + sys.argv[3], rep)); raise SystemExit(0)
rund = os.path.abspath(sys.argv[2]) if mode == 'gpufe' else None
cd, tag = (os.path.abspath(sys.argv[3]), sys.argv[4]) if mode == 'gpufe' else (os.path.abspath(sys.argv[2]), sys.argv[3])
RUN = os.path.join(OUT, 'runs', 'v19_' + tag); os.makedirs(RUN, exist_ok=True)
tied = json.load(open(os.path.join(cd, 'case.json')))['params'].get('contact_type') == 'tied'
PROGS = ([('e03', e3.main)] if tied else []) + [('e04', e4.main), ('e05', e5.main), ('e07', e7.main)]
_read = xplt.read; isnum = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)


def clean(o):
    if isinstance(o, dict): return {str(k): clean(v) for k, v in o.items() if k != 'provenance'}
    if isinstance(o, (list, tuple)): return [clean(v) for v in o]
    if isinstance(o, np.generic): return o.item()
    if isinstance(o, np.ndarray): return o.tolist()
    return o


def verdicts(d, pf):
    """output of every verdict program for the case directory d, with pf as the content of its plot file"""
    xplt.read = lambda p: pf
    try: return {n: {k: v for k, v in clean(f(d)).items() if k != 'case'} for n, f in PROGS}      # 'case' = the directory name
    finally: xplt.read = _read


def copy_dir(name, src=None, skip=('case.xplt',)):
    d = os.path.join(RUN, name); shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    for f in os.listdir(src or cd):
        if f not in skip and not os.path.isdir(os.path.join(src or cd, f)): os.symlink(os.path.join(src or cd, f), os.path.join(d, f))
    return d


def leaves(a, b, path=''):
    """(path, a, b) for every number of two output trees; a difference of structure gives (path, None, None)"""
    if isinstance(a, dict) and isinstance(b, dict) and a.keys() == b.keys():
        for k in a: yield from leaves(a[k], b[k], path + '/' + k)
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)): yield from leaves(x, y, f'{path}[{i}]')
    elif isnum(a) and isnum(b): yield path, a, b
    elif a != b: yield path, None, None


key = lambda path: path.rsplit('/', 1)[-1].split('[')[0]
count = lambda out: {n: sum(1 for _, a, _ in leaves(out[n], out[n]) if a != 0) for n in out}      # numbers that are not zero
txt = lambda o: json.dumps(o, sort_keys=True)
rep = dict(prov=provenance([os.path.join(cd, 'case.xplt'), os.path.join(cd, 'case.feb')]), mode=mode, case=os.path.relpath(cd, os.path.dirname(ROOT)), programs=[n for n, _ in PROGS])
t0 = time.time()
if mode in ('roundtrip', 'recompute'):
    src = os.path.join(cd, 'case.xplt'); pf = _read(src); rep['states'] = len(pf['states']); ref = verdicts(cd, pf); rep['n_numbers'] = count(ref)
if mode == 'roundtrip':
    d = copy_dir('rt'); out = os.path.join(d, 'case.xplt'); W.write(out, pf); back = _read(out)
    rep['file_same'] = W.same(pf, back); got = verdicts(d, back); del back
    rep['same'] = {n: txt(ref[n]) == txt(got[n]) for n in ref}; rep['bytes'] = [os.path.getsize(src), os.path.getsize(out)]
    rep['controls'] = {}
    for kk, var in (('elem', 'stress'), ('elem', 'Lagrange strain'), ('node', 'displacement')):
        keep = [s[kk][var] for s in pf['states']]
        for s in pf['states']: s[kk][var] = {r: np.nextafter(a, np.float32(np.inf)) for r, a in s[kk][var].items()}
        W.write(out, pf); got = verdicts(d, _read(out))
        for s, k in zip(pf['states'], keep): s[kk][var] = k
        rep['controls'][var] = dict(differs={n: txt(ref[n]) != txt(got[n]) for n in ref})
        rep['controls'][var]['caught'] = any(rep['controls'][var]['differs'].values())
    rep['every_program_reacts'] = all(any(c['differs'][n] for c in rep['controls'].values()) for n in ref)
    rep['controls_caught'] = all(c['caught'] for c in rep['controls'].values())
    rep['pass'] = bool(rep['file_same'] and all(rep['same'].values()) and all(v > 0 for v in rep['n_numbers'].values())
                       and rep['controls_caught'] and rep['every_program_reacts'])
elif mode == 'recompute':
    import torch, feb, model as mdl, newton
    m = feb.read(os.path.join(cd, 'case.feb')); s = newton.NewtonSolver(mdl.build(m), {})
    d = copy_dir('rc'); out = os.path.join(d, 'case.xplt'); P = W.Plot(out, s); dom = {}; rng = np.random.default_rng(19); noisy = []
    for st in pf['states']:
        u32 = st['node']['displacement'][0]; s.t = float(st['time'])
        f = W.fields(s, s.X0 + torch.tensor(u32.astype(np.float64), device=s.dev), st['time'])
        with open(out, 'ab') as fo: fo.write(W.state(P.pf, f))
        step = np.spacing(np.abs(u32)).astype(np.float64)              # second rounding error: uniform within half a float32 step
        g = W.fields(s, s.X0 + torch.tensor(u32.astype(np.float64) + step * rng.uniform(-0.5, 0.5, u32.shape), device=s.dev), st['time'])
        g['node'] = f['node']; noisy.append(g)
        for var in ('stress', 'Lagrange strain'):
            for r, a in st['elem'][var].items():
                b = f['elem'][var].get(r)
                if b is None: dom.setdefault(f'{var}/{r}', dict(missing=True)); continue
                q = dom.setdefault(f'{var}/{r}', dict(name=pf['domains'][r - 1]['name'], max_abs_diff=0.0, max_abs=0.0, max_noise=0.0))
                q['max_abs_diff'] = max(q['max_abs_diff'], float(np.abs(a.astype(np.float64) - b).max())); q['max_abs'] = max(q['max_abs'], float(np.abs(a).max()))
                q['max_noise'] = max(q['max_noise'], float(np.abs(g['elem'][var][r].astype(np.float64) - b).max()))
    for q in dom.values():
        if not q.get('missing'): q['diff_over_noise'] = q['max_abs_diff'] / q['max_noise'] if q['max_noise'] > 0 else None
    rep['only_gpufe'] = sorted(set(f['elem']['stress']) - set(pf['states'][-1]['elem']['stress'])); rep['domains'] = dom
    back = _read(out); got = verdicts(d, back); gn = verdicts(d, dict(back, states=noisy)); del noisy
    N = {}                                                             # noise per (program, key name)
    for n in got:
        for path, a, b in leaves(got[n], gn[n]):
            if a is not None: N[(n, key(path))] = max(N.get((n, key(path)), 0.0), abs(a - b))

    def flags(out):
        rows = []
        for n in ref:
            for path, a, b in leaves(ref[n], out[n]):
                if a is None: rows.append(dict(prog=n, path=path, structure=True)); continue
                bound = max(REL * abs(a), 3 * N.get((n, key(path)), 0.0))
                if abs(a - b) > bound: rows.append(dict(prog=n, path=path, febio=a, gpufe=b, abs=abs(a - b), bound=bound, noise=N.get((n, key(path)), 0.0)))
        return rows

    rows = flags(got); rep['flagged'] = len(rows); rep['flagged_rows'] = rows[:60]; rep['structure_diff'] = sum(1 for r in rows if r.get('structure'))
    rep['noise'] = {f'{n}/{k}': v for (n, k), v in sorted(N.items())}
    worst = {}                                                         # per program: largest |difference| / bound
    for n in ref:
        for path, a, b in leaves(ref[n], got[n]):
            if a is None: continue
            bound = max(REL * abs(a), 3 * N.get((n, key(path)), 0.0)); r = abs(a - b) / bound if bound > 0 else (0.0 if a == b else float('inf'))
            if r >= worst.get(n, dict(ratio=-1))['ratio']: worst[n] = dict(ratio=r, path=path, febio=a, gpufe=b, bound=bound, by='noise' if bound > REL * abs(a) else 'relative')
    rep['worst_ratio_to_bound'] = worst; rep['controls'] = {}
    for var, readers in (('stress', ('e03', 'e04', 'e07')), ('Lagrange strain', ('e05',))):
        for c in (2.0, 0.5):
            keep = [st['elem'][var] for st in back['states']]
            for st in back['states']: st['elem'][var] = {r: a * np.float32(1 + c * REL) for r, a in st['elem'][var].items()}
            fl = flags(verdicts(d, back))
            for st, k in zip(back['states'], keep): st['elem'][var] = k
            new = [r for r in fl if (r['prog'], r['path']) not in {(x['prog'], x['path']) for x in rows}]
            hit = sorted({r['prog'] for r in new if r['prog'] in readers})
            rep['controls'][f'{var} x {c}'] = dict(injected=c * REL, new_flags=len(new), programs=hit, as_expected=bool(hit) if c > 1 else len(new) == 0)
    rep['controls_ok'] = all(c['as_expected'] for c in rep['controls'].values())
    rep['pass'] = bool(rep['flagged'] == 0 and all(v > 0 for v in rep['n_numbers'].values()) and rep['controls_ok'])
elif mode == 'gpufe':
    d = copy_dir('gp', skip=('case.xplt', 'C3pot.txt', 'cage_nodes.txt', 'C4_endplate_nodes.txt', 'drive.txt', 'push_reaction.txt', 'case.log'))
    for f in ('case.xplt', 'C3pot.txt', 'cage_nodes.txt', 'C4_endplate_nodes.txt'): os.symlink(os.path.join(rund, f), os.path.join(d, f))
    fe = verdicts(cd, _read(os.path.join(cd, 'case.xplt')))
    # same-time rule (argument 'sametime', off by default): a FEBio window that does not reach the target is read at its last valid
    # logged state; when that state is earlier than the window end (the later FEBio rows are dropped by e03.target_bracket), the gpufe
    # moment log is cut at the same time, so that both codes are read at one time. 'sametime=<t>' forces the cut (development test).
    ST = next((a for a in sys.argv[5:] if a.startswith('sametime')), None); cut = None
    if ST and '=' in ST: cut = float(ST.split('=')[1])
    elif ST:
        for w in json.load(open(os.path.join(cd, 'physio_schedule.json')))['windows']:
            f = fe['e04'].get('windows', {}).get(w['name'])
            if isinstance(f, dict) and not f['target_reached'] and f['t'] < w['t_peak'] - 1e-6: cut = f['t'] if cut is None else min(cut, f['t'])
    rep['same_time'] = dict(asked=bool(ST), cut=cut)
    if os.path.exists(os.path.join(rund, 'drive.txt')):                # joint-driven window: the joint moment of the gpufe run
        if cut is None: os.symlink(os.path.join(rund, 'drive.txt'), os.path.join(d, 'drive.txt'))
        else:
            blocks = open(os.path.join(rund, 'drive.txt')).read().split('*Step')[1:]
            keep = [b for b in blocks if float(b.split('*Time')[1].split('=')[1].split()[0]) <= cut + 1e-9]
            rep['same_time'].update(blocks=len(blocks), kept=len(keep))
            with open(os.path.join(d, 'drive.txt'), 'w') as fo: fo.write(''.join('*Step' + b for b in keep))
    pf = _read(os.path.join(d, 'case.xplt')); rep['states'] = len(pf['states']); rep['run_dir'] = os.path.relpath(rund, OUT)
    got = verdicts(d, pf); rep['n_numbers'] = count(got)
    short = lambda o: {n: ({k: v for k, v in r.items() if k != 'states'} if n == 'e07' else r) for n, r in o.items()}   # e07: without the per-state list
    rep['gpufe'] = short(got); rep['febio'] = short(fe)
    run = json.load(open(os.path.join(OUT, 'v20_window_' + os.path.basename(rund) + '.json'))); chk = {}
    for w, r in got['e04'].get('windows', {}).items():
        if not isinstance(r, dict) or 'cage_translation_tied_mm' not in r: chk[w] = 'missing'; continue
        ta, tb, fr = r['eval']['t_a'], r['eval']['t_b'], r['eval']['frac']
        sl = lambda t: np.array(min(run['rows'], key=lambda q: abs(q['t'] - t))['cage_mean']) - np.array(min(run['rows'], key=lambda q: abs(q['t'] - t))['c4_mean'])
        direct = sl(ta) + fr * (sl(tb) - sl(ta)); e = np.array(r['cage_translation_tied_mm'])
        chk[w] = dict(e04=e.tolist(), run_report=direct.tolist(), max_abs_diff=float(np.abs(e - direct).max()))
    rep['e04_translation_check'] = chk
    rep['pass'] = bool(all(v > 0 for v in rep['n_numbers'].values()) and chk and all(isinstance(c, dict) and c['max_abs_diff'] <= 1e-6 for c in chk.values()))
shutil.rmtree(RUN, ignore_errors=True); rep['wall_s'] = time.time() - t0
p = save('v19_' + mode + '_' + tag, rep); print(json.dumps({k: v for k, v in rep.items() if k not in ('prov', 'flagged_rows', 'gpufe', 'febio', 'noise')}, indent=1)[:7000]); print(p)
