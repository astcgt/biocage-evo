"""Read-out of the FEBio test of the C3 release step (pre-registration results/method/fric/REL49_PREREGISTRATION.md).
Arms of design p014 (platform sets human_study/al_v2/pilot_rel49<arm>, windows pilot_rel49<arm>r) and the stored
production parent pilot_mu03/p014_gpu1 with its windows pilot_mu03rN/p014.
Per arm: slip vector at t 3.5 (mean displacement of the cage nodes minus mean displacement of the C4 endplate nodes, node
logs of the insertion run), C3 pose at t 3.5 and the largest change of C3 x and z after t 3.0, the number of converged
increments in (3.0, 3.5]; per window the cage translation at the evaluation state of the production read-out program
(methods/e04_dislocation.py, key cage_translation_tied_mm).
usage: python ops/rel49_read.py      -> results/method/fric/rel49_readout.json"""
import os, sys, re, json, glob, subprocess, numpy as np
EV = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); PL = os.path.join(os.path.dirname(EV), 'biocage_simulation_test_oct2026'); A = os.path.join(PL, 'human_study/al_v2')
OUT = os.path.join(EV, 'results/method/fric'); ARMS = ('b', 'd', 'e', 's', 'G', 'Gd', 'k0', 'k1'); T_REP, T_MIN, U_WIN = 0.005, 0.010, 0.031


def node_log(p):
    """FEBio node log -> {time: mean displacement (3,)}"""
    out, t, acc = {}, None, []
    for line in open(p):
        if line.startswith('*Time'):
            if t is not None and acc: out[t] = np.mean(acc, 0)
            t = float(line.split('=')[1]); acc = []
        elif line[:1].isdigit(): acc.append([float(v) for v in line.split(',')[1:4]])
    if t is not None and acc: out[t] = np.mean(acc, 0)
    return out


def rigid_log(p):
    out, t = {}, None
    for line in open(p):
        if line.startswith('*Time'): t = float(line.split('=')[1])
        elif line[:1].isdigit() and t is not None: out[t] = [float(v) for v in line.split(',')[1:]]
    return out


def parent(d):
    cg, c4, rb = node_log(os.path.join(d, 'cage_nodes.txt')), node_log(os.path.join(d, 'C4_endplate_nodes.txt')), rigid_log(os.path.join(d, 'C3pot.txt'))
    ts = sorted(t for t in cg if t <= 3.5 + 1e-6); t = ts[-1]; lg = open(os.path.join(d, 'case.log'), errors='ignore').read()
    conv = [float(v) for v in re.findall(r'converged at time : ([0-9.eE+-]+)', lg)]; t3 = max(q for q in rb if q <= 3.0 + 1e-6)
    late = [q for q in sorted(rb) if 3.0 + 1e-6 < q <= 3.5 + 1e-6]
    return dict(run_dir=os.path.relpath(d, os.path.dirname(PL)), t_last=t, reached=bool(abs(t - 3.5) < 1e-6), slip=[float(v) for v in cg[t] - c4[t]],
                c3_x_z_thy=[rb[t][0], rb[t][2], rb[t][4]], c3_x_change_max=float(max(abs(rb[q][0] - rb[t3][0]) for q in late)) if late else None,
                c3_z_change_max=float(max(abs(rb[q][2] - rb[t3][2]) for q in late)) if late else None,
                increments_3_to_3p5=sum(3.0 + 1e-6 < q <= 3.5 + 1e-6 for q in conv), dt_min=float(np.diff([3.0] + [q for q in conv if 3.0 < q <= 3.5 + 1e-6]).min()) if late else None,
                evidence=[l.strip() for l in (lg + open(os.path.join(d, 'stderr.log'), errors='ignore').read()).splitlines() if 'BIOCAGE patch' in l][:4])


def window(wd):
    if not os.path.exists(os.path.join(wd, 'case.log')): return dict(missing=True)
    o = os.path.join(OUT, 'rel49_e04', os.path.relpath(wd, A).replace('/', '__') + '.json'); os.makedirs(os.path.dirname(o), exist_ok=True)
    r = subprocess.run([sys.executable, os.path.join(EV, 'methods/e04_dislocation.py'), wd, o], capture_output=True, text=True)
    if r.returncode or not os.path.exists(o): return dict(error=(r.stderr or r.stdout)[-300:])
    w = json.load(open(o))['windows']; w = w[0] if isinstance(w, list) else list(w.values())[0]
    return dict(t=w['t'], target_reached=w['target_reached'], M=w['M_at_target'], translation=w['cage_translation_tied_mm'], rb_fres_max=w['window_check']['rb_fres_max'],
                n_invalid=w['window_check']['n_invalid'], complete=w['window_check']['complete'])


rep = dict(thresholds=dict(T_rep_mm=T_REP, T_min_mm=T_MIN, U_window_mm=U_WIN), arms={})
runs = {'stored': (os.path.join(A, 'pilot_mu03/p014_gpu1'), os.path.join(A, 'pilot_mu03rN/p014'))}
for k in ARMS:
    g = sorted(glob.glob(os.path.join(A, f'pilot_rel49{k}/p014_gpu*'))); runs[k] = (g[0] if g else None, os.path.join(A, f'pilot_rel49{k}r/p014'))
for k, (pd, wd) in runs.items():
    a = dict(parent=parent(pd) if pd and os.path.exists(os.path.join(pd, 'cage_nodes.txt')) else dict(missing=True))
    a['windows'] = {w: window(os.path.join(wd, 'w_' + w)) for w in ('extension', 'flexion')}; rep['arms'][k] = a
S = lambda k: np.array(rep['arms'][k]['parent']['slip']) if rep['arms'][k]['parent'].get('reached') else None
D = lambda a, b: None if S(a) is None or S(b) is None else float(np.linalg.norm(S(a) - S(b)))
N = D('b', 'stored'); T = None if N is None else max(T_MIN, 3 * N); rep['noise_N_mm'] = N; rep['T_mm'] = T
rep['slip_differences_mm'] = {f'{a}-{b}': D(a, b) for a, b in (('b', 'stored'), ('d', 'b'), ('e', 'b'), ('e', 'd'), ('s', 'b'), ('Gd', 'G'), ('G', 'b'), ('k0', 'b'), ('k1', 'k0'))}
def wdiff(a, b, w):
    x, y = rep['arms'][a]['windows'][w], rep['arms'][b]['windows'][w]
    return None if 'translation' not in x or 'translation' not in y else float(np.linalg.norm(np.array(x['translation']) - np.array(y['translation'])))
rep['window_differences_mm'] = {f'{a}-{b}': {w: wdiff(a, b, w) for w in ('extension', 'flexion')} for a, b in (('b', 'stored'), ('d', 'b'), ('e', 'b'), ('s', 'b'), ('Gd', 'G'), ('G', 'b'), ('k0', 'b'), ('k1', 'k0'))}
sd = rep['slip_differences_mm']; v = {}
if N is None or N > T_REP: v['gate'] = 'baseline does not repeat the stored parent within %.3f mm (N = %s): thresholds use 3 N' % (T_REP, N)
if T is not None:
    if sd['d-b'] is None or sd['e-b'] is None: v['production_increment'] = 'cannot be computed'
    elif max(sd['d-b'], sd['e-b']) <= T: v['production_increment'] = 'stable'
    else: v['production_increment'] = 'converging' if sd['e-d'] < 0.5 * sd['d-b'] else 'not converged'
    v['process_G_increment'] = 'cannot be computed' if sd['Gd-G'] is None else ('stable' if sd['Gd-G'] <= T else 'increment dependent')
    v['stick_memory_in_parent'] = 'cannot be computed' if sd['s-b'] is None else ('no effect above T' if sd['s-b'] <= T else 'effect above T')
    v['rigid_rest_patch'] = 'cannot be computed' if sd['k1-k0'] is None else ('no effect above T' if sd['k1-k0'] <= T else 'effect above T')
rep['verdicts'] = v
json.dump(rep, open(os.path.join(OUT, 'rel49_readout.json'), 'w'), indent=1)
for k, a in rep['arms'].items(): print(k, json.dumps(a['parent'])[:260], '|', {w: (x.get('translation'), x.get('target_reached')) for w, x in a['windows'].items()})
print('N', N, 'T', T); print(sd); print(rep['window_differences_mm']); print(v)
