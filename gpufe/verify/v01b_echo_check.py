"""V1, echo check (plan: nodes, materials, curves against the FEBio echo). FEBio 4 writes the model it has built to the head
of its log file. This program compares every number of that echo with what gpufe holds after reading the same input:
  mesh       number of nodes, of solid elements, of materials
  materials  every parameter of every material (nested components included)
  contact    every parameter of every contact interface, in the order of the input
  steps      every control, time-stepper and solver parameter of every step
  curves     number of load controllers, interpolation and extension rule (FEBio does not echo the points)
  rigid      centre of mass of every rigid body
Classes of an echoed value:
  equal      gpufe holds the same value under the same name
  assumed    gpufe does not read it and works with a fixed value: the echoed value equals that value (table ASSUMED, with the
             place in the code)
  ignored    it does not enter the equations gpufe solves (table IGNORED, with the reason)
  DIFFERS    gpufe holds another value                                    -> defect
  UNKNOWN    not held, not in a table, or the echoed value is not the assumed one   -> defect
Not in the echo, so not in this check: node coordinates, element connectivity, the points of the load curves.
Controls on the first deck: a material value, the contact penalty and a step tolerance changed by 0.1 % in what the reader holds, and one
node dropped; each must give a defect.
The check passes with 0 DIFFERS and 0 UNKNOWN, all controls fired and the table self-check (entries that repeat a solver default equal the default in the source). The tables were written from gpufe/feb.py, newton.py, solver.py, contact.py,
model.py; they must be read again after any change there.
  overridden FEBio replaces the value of the input when it builds the model (table OVERRIDDEN, with what gpufe does); listed, not a defect
usage: v01b_echo_check.py <tag> <case.feb>=<case.log> [...] | @<file with one such pair per line>      -> v2/v01b_echo_<tag>.json
"""
# preflight-env: /opt/tljh/user/bin/python3
import os, sys, re, json, numpy as np
from prov import provenance, save, ROOT
REL = lambda p: os.path.relpath(os.path.abspath(p), os.path.dirname(ROOT))   # path from the folder that holds both repositories
import feb

SEC = ('FILES USED', 'MESH INFO', 'MODULE', 'STEP DATA', 'MATERIAL DATA', 'RIGID BODY DATA', 'BOUNDARY CONDITION DATA', 'MODEL LOAD DATA', 'CONTACT INTERFACE DATA',
       'NONLINEAR CONSTRAINT DATA', 'DISCRETE MATERIAL DATA', 'LOAD CONTROLLER DATA', 'OUTPUT DATA', 'LINEAR SOLVER DATA')
HEAD = {'STEP DATA': r'^step\s+(\d+) - (.*) \(type: (.*)\)', 'MATERIAL DATA': r'^\s+(\d+) - (.*) \(type: (.*)\)\s*$', 'CONTACT INTERFACE DATA': r'^contact interface (\d+) - Type: (.*)$',
        'LOAD CONTROLLER DATA': r'^load controller\s+(\d+) - (.*) \(type: (.*)\)', 'RIGID BODY DATA': r'^Rigid Body (\d+):'}

# value gpufe works with when it does not read the parameter: name -> (value, where)
ASSUMED = {
 'step': {'lsmin': (0.01, 'newton.py option ls_min 0.01'), 'lsiter': (5, 'newton.py option ls_iter 5'), 'alpha': (1, 'newton.py _dyn_params: only alpha_f = 1'),
          'beta': (0.25, 'newton.py _dyn_params: beta 0.25 with rhoi -2 / from rhoi'), 'gamma': (0.5, 'newton.py _dyn_params: gamma 0.5 with rhoi -2 / from rhoi'),
          'max_residual': (0, 'no upper residual limit in gpufe'), 'arc_length': (0, 'no arc-length method in gpufe'), 'arc_length_scale': (0, 'no arc-length method in gpufe'),
          'aggressiveness': (0, 'time stepper: FEBio default rule only'), 'dtforce': (0, 'time stepper: no forced step size'), 'logSolve': (0, 'no log-space solve')},
 'contact': {'update_penalty': (0, 'the penalty is computed once'), 'node_reloc': (0, 'no node relocation'), 'smooth_aug': (0, 'no smoothed augmentation'),
             'flip_primary': (0, 'surface normals as written'), 'flip_secondary': (0, 'surface normals as written'), 'shell_bottom_primary': (0, 'no shells'),
             'shell_bottom_secondary': (0, 'no shells'), 'offset': (0, 'no contact offset'), 'init_converged': (0, 'tied contact starts at init_time'), 'seg_up': (0, 'the projection is updated in every iteration')},
 'material': {'pressure_model': (0, 'default pressure model of the uncoupled materials'), 'mu': (0, 'fiber-exp-pow without the mu term'), 'lam0': (1, 'fiber-exp-pow with reference stretch 1'),
              'override_com': (1, 'rigid bodies: the centre of mass of the input is used')},
}
# echoed values that do not enter the equations gpufe solves: name -> reason
IGNORED = {
 'step': {k: 'output only' for k in ('plot_zero_state', 'plot_range', 'plot_level', 'output_level', 'plot_stride', 'output_stride')}
         | {'adaptor_re_solve': 'no mesh adaptor', 'equation_scheme': 'equation numbering of FEBio', 'equation_order': 'equation numbering of FEBio', 'optimize_bw': 'equation numbering of FEBio',
            'ls_check_jacobians': 'FEBio line-search safeguard (negative Jacobians end the increment in gpufe as a divergence)', 'check_zero_diagonal': 'FEBio diagnostic',
            'zero_diagonal_tol': 'FEBio diagnostic', 'force_partition': 'FEBio linear-solver setting', 'reform_augment': 'FEBio re-forming rule (cost, not the solution)',
            'reform_each_time_step': 'FEBio re-forming rule (cost, not the solution)', 'diverge_reform': 'FEBio re-forming rule (cost, not the solution)',
            'max_refs': 'FEBio re-forming limit (cost, not the solution): gpufe limits iterations by max_newton', 'max_retries': 'gpufe cuts an increment up to max_cuts times (its own rule)',
            'opt_iter': 'gpufe grows the increment by its own rule', 'dtmin': 'gpufe stops after max_cuts cuts (its own rule)', 'cutback': 'gpufe halves a failed increment (same value 0.5)',
            'symmetric_stiffness': 'form of the linear system (gpufe chooses by the terms that are active), not the equations'},
 'contact': {'symmetric_stiffness': 'form of the tangent, not the residual (plan item V5)', 'knmult': 'no friction: multiplier of higher-order terms of the FEBio tangent, not the residual', 'tolerance': 'augmentation tolerance: read where laugon = 1',
             'gaptol': 'augmentation gap tolerance', 'search_tol': 'projection tolerance of FEBio (gpufe projects on the closest triangle)'},
 'material': {'E': 'rigid body only: no elastic constants enter (the row is DIFFERS for any other material that holds E)',
              'v': 'rigid body only: no elastic constants enter'},
 'rigid': {'mass': 'reported only: compared in the run-time checks of the dynamic gates', 'Ixx Ixy Ixz': 'reported only', 'Ixy Iyy Iyz': 'reported only', 'Ixz Iyz Izz': 'reported only', 'name': 'label', 'material id': 'label'},
}
OVERRIDDEN = {'knmult': 'FEBio sets 1 where the friction coefficient is not zero (FESlidingElasticInterface::Init), whatever the input holds; with 1 its slip '
                        'increment carries the term c(-g) (change of the surface basis times the gap). gpufe has no such term: its friction law is another '
                        'formulation, and the difference is measured by the comparisons with FEBio on friction decks, not by this check'}
NAME = {'center_of_mass': 'com', 'center of mass': 'com', 'fric_coeff': 'fric_coeff'}


def table_check():
    """entries of ASSUMED that repeat an option default of the solver: read the default from the source, so that a changed default shows"""
    src = open(os.path.join(os.path.dirname(os.path.abspath(feb.__file__)), 'newton.py')).read(); out = {}
    for name, opt in (('lsmin', 'ls_min'), ('lsiter', 'ls_iter')):
        m = re.search(r"\b%s=([0-9.eE+-]+)" % opt, src); out[name] = dict(option=opt, default=float(m.group(1)) if m else None, table=ASSUMED['step'][name][0])
        out[name]['ok'] = m is not None and same(float(m.group(1)), ASSUMED['step'][name][0])
    return out


def val(s):
    s = s.strip(); m = re.match(r'^(.*)\((-?\d+)\)$', s)
    if m: return float(m.group(2))
    try: v = [float(p) for p in s.split(',')]; return v[0] if len(v) == 1 else v
    except ValueError: return s


def echo(path):
    S = {}; cur = None
    for ln in open(path, errors='replace'):
        t = ln.rstrip('\n')
        if t.strip() in SEC: cur = t.strip(); S[cur] = []; continue
        if cur is None: continue
        if 'N O N L I N E A R' in t or t.startswith('===== beginning') or t.startswith(' *****'): break
        S[cur].append(t)
    out = {}
    for sec, head in HEAD.items():
        objs = []; ob = None
        for t in S.get(sec, []):
            m = re.match(head, t)
            if m: ob = dict(head=list(m.groups()), items=[]); objs.append(ob); grp = ''; continue
            if ob is None or not t.strip() or set(t.strip()) <= set('-='): continue
            g = re.match(r'^\s*([\w ]+): \(type: (.*)\)\s*$', t)
            if g: grp = f'{g.group(1).strip()}[{g.group(2)}]'; ob['items'].append((grp, 'type', g.group(2))); continue
            k = re.match(r'^\s*(.*?)\s*\.{2,}\s*:\s*(.*)$', t) or re.match(r'^\s*([\w ]+?)\s*:\s*(.*)$', t)
            if k: ob['items'].append((grp, k.group(1).strip(), val(k.group(2))))
        out[sec] = objs
    out['MESH INFO'] = {m.group(1).strip(): float(m.group(2)) for t in S.get('MESH INFO', []) for m in [re.match(r'^\s*(.*?)\s*\.{2,}\s*:\s*(\S+)', t)] if m}
    return out


def leaves(o, key=None, out=None):
    """numeric leaves of what the reader holds: [(name, value)]"""
    out = [] if out is None else out
    if isinstance(o, dict):
        for k, v in o.items():
            if k == 'axis' and isinstance(v, (list, tuple)) and v and isinstance(v[0], str):
                if v[0] == 'local': out.append(('local', [float(a) for a in v[1]]))
                else: out.append(('a', [float(a) for a in v[1]])); out.append(('d', [float(a) for a in v[2]]))
            else: leaves(v, k, out)
    elif isinstance(o, np.ndarray): out.append((key, [float(a) for a in o.reshape(-1)]))
    elif isinstance(o, (list, tuple)):
        if o and all(isinstance(a, (int, float)) and not isinstance(a, bool) for a in o): out.append((key, [float(a) for a in o]))
        else:
            for v in o: leaves(v, key, out)
    elif isinstance(o, bool): out.append((key, float(o)))
    elif isinstance(o, (int, float)): out.append((key, float(o)))
    elif isinstance(o, str) and key == 'type': out.append(('type', o))
    return out


def same(a, b, rel=1e-5):
    if isinstance(a, str) or isinstance(b, str): return str(a).lower() == str(b).lower()
    a = np.atleast_1d(np.asarray(a, float)); b = np.atleast_1d(np.asarray(b, float))
    return a.shape == b.shape and bool(np.all(np.abs(a - b) <= rel * np.maximum(np.abs(b), 1e-12) + 1e-300))    # the echo prints 6 significant digits


CONTACT_SILENT = dict(penalty=1.0, fric_coeff=0.0, search_radius=1.0, two_pass=0.0, auto_penalty=0.0, laugon=0.0, tolerance=0.1, minaug=0.0, maxaug=10.0, init_time=0.0)   # solver.py _build_contacts


def compare(kind, items, held, rows, where, lc0=None, rigid=False, fric=False):
    """lc0: {name: value at time 0} for parameters that the input scales with a load curve (FEBio echoes the value at time 0)"""
    R = list(held); lc0 = lc0 or {}
    for grp, k, v in items:
        if k in lc0:
            rows.append(dict(where=where, name=k, group=grp, echo=v, held=lc0[k], cls='equal' if same(lc0[k], v) else 'DIFFERS', why='scaled by a load curve: value at time 0'))
            R = [(rk, rv) for rk, rv in R if rk != k]; continue
        if kind == 'material' and k in ('E', 'v') and not rigid and not any(rk == k for rk, _ in R):
            rows.append(dict(where=where, name=k, group=grp, echo=v, cls='UNKNOWN')); continue
        if kind == 'material' and grp.startswith('elastic[') and k == 'k':
            rows.append(dict(where=where, name=k, group=grp, echo=v, cls='assumed' if same(v, 0.0) else 'UNKNOWN', why='uncoupled material: the bulk modulus is the k of the parent (mech.py)')); continue
        if isinstance(v, str) and k != 'type':
            rows.append(dict(where=where, name=k, group=grp, echo=v, cls='ignored', why='FEBio does not echo the value')); continue
        kk = NAME.get(k, k); i = next((i for i, (rk, rv) in enumerate(R) if rk == kk and same(rv, v)), None)
        if i is not None: R.pop(i); rows.append(dict(where=where, name=k, group=grp, echo=v, cls='equal')); continue
        if k == 'type': rows.append(dict(where=where, name=k, group=grp, echo=v, cls='ignored', why='component label')); continue
        if kind == 'contact' and k == 'knmult' and fric and same(v, 1.0):
            rows.append(dict(where=where, name=k, group=grp, echo=v, held=[rv for rk, rv in R if rk == kk], cls='overridden', why=OVERRIDDEN['knmult'])); R = [(rk, rv) for rk, rv in R if rk != kk]; continue
        if kind == 'contact' and k == 'knmult' and not fric and any(rk == kk for rk, _ in R):
            rows.append(dict(where=where, name=k, group=grp, echo=v, held=[rv for rk, rv in R if rk == kk], cls='ignored', why=IGNORED['contact']['knmult'])); R = [(rk, rv) for rk, rv in R if rk != kk]; continue
        if any(rk == kk for rk, _ in R): rows.append(dict(where=where, name=k, group=grp, echo=v, held=[rv for rk, rv in R if rk == kk], cls='DIFFERS')); continue
        if k in IGNORED.get(kind, {}): rows.append(dict(where=where, name=k, group=grp, echo=v, cls='ignored', why=IGNORED[kind][k])); continue
        a = ASSUMED.get(kind, {}).get(k)
        if a is not None and same(a[0], v): rows.append(dict(where=where, name=k, group=grp, echo=v, cls='assumed', why=a[1])); continue
        rows.append(dict(where=where, name=k, group=grp, echo=v, cls='UNKNOWN', assumed=None if a is None else a[0]))
    return [(k, v) for k, v in R if k not in ('id', 'name', 'pair', 'type')]


def _first_number(d):
    return next(k for k, v in d.items() if isinstance(v, float) and v != 0 and k not in ('id',))


PLANTS = {                                                           # controls: one value of the reader changed by 0.1 %, a material dropped, a node dropped
    'material value': lambda m: (lambda mt: mt.__setitem__(_first_number(mt), mt[_first_number(mt)] * 1.001))(next(iter(m['mats'].values()))),
    'contact penalty': lambda m: m['contacts'][0].__setitem__('penalty', m['contacts'][0].get('penalty', 1.0) * 1.001),
    'step tolerance': lambda m: m['steps'][-1]['control'].__setitem__('dtol', m['steps'][-1]['control'].get('dtol', 0.001) * 1.001),
    'node count': lambda m: m.__setitem__('X', m['X'][:-1]),
}


def controls(fp, lp):
    """each planted change must give at least one DIFFERS / UNKNOWN row on a deck that has none without it"""
    out = {}
    for name, f in PLANTS.items():
        r = one(fp, lp, plant=f); out[name] = dict(defects=len(r['defects']), fired=len(r['defects']) > 0, first=({k: r['defects'][0].get(k) for k in ('cls', 'where', 'name')} if r['defects'] else None))
    return out


def one(fp, lp, plant=None):
    m = feb.read(fp); E = echo(lp); rows = []; left = {}
    if plant: plant(m)
    def put(where, name, e, h): rows.append(dict(where=where, name=name, echo=e, held=h, cls='equal' if same(e, h) else 'DIFFERS'))
    put('mesh', 'Number of nodes', E['MESH INFO'].get('Number of nodes'), float(len(m['X'])))
    put('mesh', 'Number of solid elements', E['MESH INFO'].get('Number of solid elements'), float(sum(len(b['conn']) for b in m['blocks'])))
    em = [o for o in E['MATERIAL DATA']]
    for o in em:
        mid = int(o['head'][0]); mt = m['mats'].get(mid)
        if mt is None:                                               # discrete (spring) materials follow the solid materials in the echo
            rows.append(dict(where=f'material {mid}', name='(material)', echo=o['head'][2], cls='ignored' if o['head'][2] == 'nonlinear spring' else 'UNKNOWN',
                             why='discrete material: the spring curve is checked by the gates, FEBio does not echo its points')); continue
        put(f'material {mid}', 'type', o['head'][2], mt['type'])
        lc0 = {}
        if isinstance(mt.get('ramp'), tuple): lc0['ramp'] = float(mt['ramp'][1]) * (float(m['lcs'][mt['ramp'][0]](0.0)) if mt['ramp'][0] else 1.0)
        left[f'material {mid}'] = compare('material', o['items'], leaves({k: v for k, v in mt.items() if k != 'ramp'}), rows, f'material {mid}', lc0, rigid=mt['type'] == 'rigid body')
    put('materials', 'number of solid materials', float(sum(1 for o in em if int(o['head'][0]) in m['mats'])), float(len(m['mats'])))
    ec = E['CONTACT INTERFACE DATA']; put('contact', 'number of interfaces', float(len(ec)), float(len(m['contacts'])))
    for o, c in zip(ec, m['contacts']):
        w = f"contact {o['head'][0]} {c['name']}"; put(w, 'type', o['head'][1].strip(), c['type'])
        lc0 = {}; cc = dict(CONTACT_SILENT); cc.update({k: v for k, v in c.items() if k not in ('type', 'penalty_lc', 'fric_lc') and v is not None})
        if c.get('penalty_lc'): lc0['penalty'] = float(c.get('penalty', 1.0)) * float(m['lcs'][c['penalty_lc']](0.0))
        if c.get('fric_lc'): lc0['fric_coeff'] = float(c.get('fric_coeff', 0.0)) * float(m['lcs'][c['fric_lc']](0.0))
        if c['type'] != 'tied-elastic': cc.pop('init_time', None)
        left[w] = [x for x in compare('contact', o['items'], leaves(cc), rows, w, lc0, fric=bool(c.get('fric_coeff'))) if x[0] not in CONTACT_SILENT or x[0] in c]
    es = E['STEP DATA']; put('steps', 'number of steps', float(len(es)), float(len(m['steps'])))
    for o, st in zip(es, m['steps']):
        w = f"step {o['head'][0]} {st['name']}"; ctl = dict(st['control']); an = ctl.pop('analysis', 'static')
        held = leaves(ctl) + [('analysis', 1.0 if an == 'dynamic' else 0.0)]
        for k, d in (('dtol', 0.001), ('etol', 0.01), ('rtol', 0.0), ('lstol', 0.9), ('rhoi', -2.0), ('min_residual', 1e-20)):      # defaults gpufe applies when the deck is silent
            if k not in ctl: held.append((k, d))                                                                               # (newton.py _tols, _dyn_params, res_abs='deck')
        left[w] = compare('step', o['items'], held, rows, w)
    el = E['LOAD CONTROLLER DATA']; put('curves', 'number of load controllers', float(len(el)), float(len(m['lcs'])))
    for o, (i, lc) in zip(el, sorted(m['lcs'].items())):
        d = dict(o['items'] and [(k, v) for _, k, v in o['items']] or [])
        put(f'curve {i}', 'interpolate', d.get('interpolate'), {'linear': 0.0, 'step': 1.0, 'smooth': 2.0}.get(getattr(lc, 'type', None), -1.0))
        put(f'curve {i}', 'extend', d.get('extend'), {'constant': 0.0, 'extrapolate': 1.0, 'repeat': 2.0, 'repeat offset': 3.0}.get(getattr(lc, 'extend', None), -1.0))
    for o in E['RIGID BODY DATA']:
        d = {k: v for _, k, v in o['items']}; mid = int(d['material id']); mt = m['mats'].get(mid, {})
        put(f'rigid body {mid}', 'center of mass', d.get('center of mass'), [float(a) for a in np.asarray(mt.get('com', [np.nan] * 3)).reshape(-1)])
        for k in ('mass', 'Ixx Ixy Ixz', 'Ixy Iyy Iyz', 'Ixz Iyz Izz'): rows.append(dict(where=f'rigid body {mid}', name=k, echo=d.get(k), cls='ignored', why=IGNORED['rigid'][k]))
    cnt = {}
    for r in rows: cnt[r['cls']] = cnt.get(r['cls'], 0) + 1
    names = {}                                                         # class -> 'kind name' -> count (the full rows are not kept: about 1000 per deck)
    for r in rows: d = names.setdefault(r['cls'], {}); k = r['where'].split()[0] + ' ' + r['name']; d[k] = d.get(k, 0) + 1
    return dict(case=REL(fp), log=REL(lp), counts=cnt, defects=[r for r in rows if r['cls'] in ('DIFFERS', 'UNKNOWN')], reader_only={k: v for k, v in left.items() if v},
                names=names, overridden=[r for r in rows if r['cls'] == 'overridden'])


if __name__ == '__main__':
    tag = sys.argv[1]; args = []
    for a in sys.argv[2:]: args += [l.strip() for l in open(a[1:]) if l.strip()] if a.startswith('@') else [a]      # @file: one <case.feb>=<case.log> per line
    pairs = [a.split('=', 1) for a in args]
    rep = dict(prov=provenance([p[0] for p in pairs] + [p[1] for p in pairs]), tables=dict(assumed=ASSUMED, ignored=IGNORED), cases=[one(*p) for p in pairs])
    rep['table_check'] = table_check(); rep['defects'] = sum(len(c['defects']) for c in rep['cases'])
    rep['controls'] = dict(case=REL(pairs[0][0]), rows=controls(*pairs[0])); rep['controls_ok'] = all(c['fired'] for c in rep['controls']['rows'].values())
    rep['counts'] = {}
    for c in rep['cases']:
        for k, n in c['counts'].items(): rep['counts'][k] = rep['counts'].get(k, 0) + n
    rep['overridden'] = sorted({(r['where'].split()[0], r['name'], str(r['echo']), str(r.get('held'))) for c in rep['cases'] for r in c['overridden']})
    rep['pass'] = rep['defects'] == 0 and all(t['ok'] for t in rep['table_check'].values()) and len(rep['cases']) > 0 and rep['controls_ok']
    for c in rep['cases']:
        print(os.path.basename(os.path.dirname(c['case'])), c['counts'])
        for r in c['defects']: print('   ', r['cls'], r['where'], r.get('group', ''), r['name'], 'echo', r['echo'], 'held', r.get('held'), 'assumed', r.get('assumed'))
    print('cases', len(rep['cases']), 'counts', rep['counts'], 'table check', rep['table_check']); print('controls', rep['controls']); print('defects', rep['defects'], 'PASS' if rep['pass'] else 'FAILED'); print(save('v01b_echo_' + tag, rep))
