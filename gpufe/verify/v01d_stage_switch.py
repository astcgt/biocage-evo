"""V1, part 'stage switch': at every increment of a deck, is the state that gpufe has switched on the state the deck asks for?
Picture: a stage play with a cue sheet (the deck). This program does not judge the acting (no equation is solved); it
stands in the wings and checks at every cue that the right actors are on stage: which supports hold, which contact is
on and how strong, which friction value, which force on the rigid body, which prestrain.

How: the real driver NewtonSolver.run walks through all steps and increments. The first residual evaluation of every
increment is intercepted (after the solver's own step set-up, boundary values, friction update, rigid prescription and
contact search), the state is recorded, and the increment is ended there as 'converged'. Nothing is solved, so every
free degree of freedom stays where it is.
The expectation is built here from the XML with ElementTree and numpy only (not with gpufe/feb.py): step times, the
boundary block of each step (FEBio: the conditions of a step hold in that step only, the global ones always), linear
load curves with constant extension.

Compared at every increment (class name in the report):
  time         the increment times against time_steps x step_size of each step
  analysis     dynamic / static of the step
  tols         dtol, etol, rtol, lstol of the step
  rigid_mode   free / fixed / prescribed / force of each of the six degrees of freedom of each rigid body
  node_fix     the mask of held node degrees of freedom (e.g. the node set cage_hold only in its step)
  node_presc   prescribed node displacements
  rigid_presc  position (and orientation when all three rotations are held or driven) of prescribed rigid bodies;
               a degree of freedom that is 'fixed' is expected to keep the value it had (FEBio removes the equation).
               Nothing is solved, so a body would never leave its prescribed path; to see the reference of a 'relative'
               prescription and the value a newly fixed degree of freedom keeps, the test plants a known motion at the
               last increment of every step: the translations that the step does not hold are set to (0.11, -0.07,
               0.05) mm, and the orientation to the rotation vector (0.02, -0.03, 0.04) rad when the step holds no
               rotation (not for a body with a joint)
  rigid_force  the force / moment target of force-driven rigid degrees of freedom. A force of type 'ramp' starts from
               the reaction stored at activation: the test plants a known value (3, 5, 7 N; 11, 13, 17 N mm) at the last
               increment of every step, so the ramp is expected to run from the planted value to the deck value
  joint        the rigid joint of the step (name, load curve, scale)
  contact_scale the penalty factor that each contact pass really receives in the force routine (penalty load curve);
               a tied pass must not be called before its init_time
  friction     the friction coefficient of each sliding pass (fric_coeff x its load curve)
  tie          a tied pass holds its tie from init_time on, not before
  prestrain    the prestrain gradient I + r (F0 - I) with r = ramp x its load curve
  pressure     the surface loads that are on (global ones and those of the current step)
Controls (the same recorded state against a deliberately wrong expectation; each must report differences, and only
in its own class): penalty factor x 1.001; friction curve read one increment late; node fixes of a step expected one
step late; ramp expected to start from 0; tie expected one increment late; first force-driven rigid degree of freedom
expected 'prescribed'; a 'relative' prescription expected as an absolute one.
Not covered: whether the stored reaction that a ramp starts from is the converged reaction (a matter of the solve);
the prestrain class takes F0, the ramp scale and the curve number of each element from the solver side (only the curve
value in time and the set of curve numbers come from the deck);
smooth load curves (ligament springs: not switched by steps); contact blocks inside a step (the reader takes the global
block only); the tangent routine (it has the same on / off condition by reading, not tested here).
PASS: 0 differences in every deck; every control that applies to a deck reports differences only in its own class;
at least one deck has increments with a tied pass and a sliding pass of the same pair both on.
usage: CUDA_VISIBLE_DEVICES=n python v01d_stage_switch.py <tag> <case.feb | @list> [...]"""
# preflight-env: /opt/tljh/user/bin/python3
import os, sys, copy, time, collections, numpy as np, xml.etree.ElementTree as ET
from prov import provenance, save, ROOT
if __name__ != '__main__': raise SystemExit(0)                        # imported (load check): no run
import torch, feb, model as mdl, newton
REL = lambda p: os.path.relpath(os.path.abspath(p), os.path.dirname(ROOT))
DOF6 = ('x', 'y', 'z', 'Rx', 'Ry', 'Rz'); TRA = dict(x=0, y=1, z=2); ROT = dict(Rx=0, Ry=1, Rz=2)
PLANT_F = np.array([3.0, 5.0, 7.0]); PLANT_M = np.array([11.0, 13.0, 17.0]); PLANT_C = np.array([0.11, -0.07, 0.05]); PLANT_W = np.array([0.02, -0.03, 0.04])
CONTROLS = dict(penalty='contact_scale', friction_late='friction', hold_late='node_fix', ramp_zero='rigid_force', tie_late='tie', mode='rigid_mode', rel_abs='rigid_presc')


def rodrigues(w):
    th = float(np.linalg.norm(w))
    if th < 1e-300: return np.eye(3)
    k = np.asarray(w) / th; K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + np.sin(th) * K + (1 - np.cos(th)) * K @ K


class Deck:
    """the cue sheet, read from the XML only."""
    def __init__(self, path):
        r = ET.parse(path).getroot(); g = r.find('Geometry'); self.r = r
        self.N = sum(len(ns) for ns in g.findall('Nodes'))
        self.sets = {e.get('name'): np.array([int(n.get('id')) for n in e]) - 1 for e in g if e.tag == 'NodeSet'}
        self.curves = {}
        for lc in (r.find('LoadData') if r.find('LoadData') is not None else []):
            P = np.array([[float(v) for v in p.text.split(',')] for p in lc.findall('point')])
            self.curves[int(lc.get('id'))] = (lc.get('type', 'linear'), lc.get('extend', 'constant'), P)
        self.rigid = [int(m.get('id')) for m in r.find('Material') if m.get('type') == 'rigid body']
        self.steps = []; t = 0.0
        for s in r.findall('Step') or [r]:
            c = s.find('Control'); n = int(c.find('time_steps').text); h = float(c.find('step_size').text); an = c.find('analysis')
            tol = dict(dtol=0.001, etol=0.01, rtol=0.0, lstol=0.9)
            for k in tol:
                if c.find(k) is not None: tol[k] = float(c.find(k).text)
            self.steps.append(dict(name=s.get('name') or 'step', t0=t, t1=t + n * h, n=n, tol=tol, el=s,
                                   dynamic=an is not None and (an.get('type') or (an.text or '').strip()) == 'dynamic',
                                   boundary=s.find('Boundary') if s is not r else None))
            t += n * h
        self.gb = r.find('Boundary'); self.joint_bodies = {int(c.find('body_b').text) for s in r.findall('Step') for c in (s.find('Constraints') if s.find('Constraints') is not None else [])}
        self.contacts = list(r.find('Contact')) if r.find('Contact') is not None else []

    def lc(self, i, t):
        typ, ext, P = self.curves[i]
        if typ != 'linear' or ext != 'constant': raise NotImplementedError(f'curve {i}: {typ} / {ext}')
        return float(np.interp(t, P[:, 0], P[:, 1]))

    def blocks(self, si, late=False):
        """boundary entries that hold in step si: global + the step's own (late: node fixes from the step before)."""
        out = []
        for src, own in ((self.gb, False), (self.steps[si]['boundary'], True)):
            for b in (src if src is not None else []): out.append((b, own))
        if late:
            out = [(b, own) for b, own in out if not (own and b.tag == 'fix')]
            if si > 0: out += [(b, True) for b in (self.steps[si - 1]['boundary'] if self.steps[si - 1]['boundary'] is not None else []) if b.tag == 'fix']
        return out


def expect(D, times, plant=None):
    """expected state at each recorded increment (list of dicts, same keys as the record)."""
    out = []; pos = {k: np.zeros(3) for k in D.rigid}; R = {k: np.eye(3) for k in D.rigid}; act = {}; cur = None; rel = lambda c: c.get('type') == 'relative' and plant != 'rel_abs'
    for (si, t, dt) in times:
        st = D.steps[si]; e = dict(analysis=st['dynamic'], tols=st['tol'])
        if si != cur:                                                   # activation of the step: references are taken here
            cur = si; act = dict(pos={k: v.copy() for k, v in pos.items()}, R={k: v.copy() for k, v in R.items()})
        mode = {k: {d: 'free' for d in DOF6} for k in D.rigid}; val = {k: {} for k in D.rigid}
        mask = np.zeros((D.N, 3), bool); presc = []
        for b, own in D.blocks(si, late=plant == 'hold_late'):
            if b.tag == 'fix':
                for d in b.get('bc').split(','): mask[D.sets[b.get('node_set')], TRA[d]] = True
            elif b.tag == 'prescribe':
                sc = b.find('scale'); ids = D.sets[b.get('node_set')]; mask[ids, TRA[b.get('bc')]] = True
                presc.append((b.get('node_set'), b.get('bc'), float(sc.text) * D.lc(int(sc.get('lc')), t)))
            elif b.tag == 'rigid_body':
                k = int(b.get('mat'))
                for c in b:
                    d = c.get('bc'); mode[k][d] = dict(fixed='fixed', prescribed='presc', force='force')[c.tag]; val[k][d] = c
        e['rigid_mode'] = copy.deepcopy(mode); e['node_fix'] = mask; e['node_presc'] = presc
        if plant == 'mode':
            for k in D.rigid:
                f = [d for d in DOF6 if mode[k][d] == 'force']
                if f: e['rigid_mode'][k][f[0]] = 'presc'; break
        e['rigid_presc'] = {}; e['rigid_force'] = {}
        for k in D.rigid:
            F = np.zeros(3); M = np.zeros(3); m = {d: (mode[k][d] if d in val[k] else 'free') for d in DOF6}
            for d in DOF6:
                if m[d] == 'force':
                    c = val[k][d]; sc = float(c.text)
                    if c.get('type') == 'ramp':
                        f0 = 0.0 if plant == 'ramp_zero' else float((PLANT_F if d in TRA else PLANT_M)[TRA.get(d, ROT.get(d))])
                        v = f0 + (sc - f0) * (t - st['t0']) / (st['t1'] - st['t0'])
                    else: v = sc * (D.lc(int(c.get('lc')), t) if c.get('lc') else 1.0)
                    (F if d in TRA else M)[TRA.get(d, ROT.get(d))] += v
            e['rigid_force'][k] = np.concatenate([F, M])
            for d, i in TRA.items():
                if m[d] == 'presc':
                    c = val[k][d]; pos[k][i] = (act['pos'][k][i] if rel(c) else 0.0) + float(c.text) * D.lc(int(c.get('lc')), t)
                elif m[d] == 'fixed': pos[k][i] = act['pos'][k][i]
            held = [m[d] in ('fixed', 'presc') for d in ROT]; Rk = None
            if all(held):
                pr = [val[k][d] for d in ROT if m[d] == 'presc']
                if not pr: Rk = act['R'][k]
                else:
                    w = np.array([float(val[k][d].text) * D.lc(int(val[k][d].get('lc')), t) if m[d] == 'presc' else 0.0 for d in ROT])
                    Rk = rodrigues(w) @ (act['R'][k] if any(rel(c) for c in pr) else np.eye(3))
                R[k] = Rk
            e['rigid_presc'][k] = dict(tra={d: float(pos[k][i]) for d, i in TRA.items() if m[d] in ('fixed', 'presc')}, R=Rk)
            if abs(t - st['t1']) < 1e-9:                                # the planted motion of the degrees of freedom that this step does not hold
                for d, i in TRA.items():
                    if m[d] not in ('fixed', 'presc'): pos[k][i] = PLANT_C[i]
                if not any(held) and k not in D.joint_bodies: R[k] = rodrigues(PLANT_W)
        j = st['el'].find('Constraints') if st['el'] is not D.r else None; e['joint'] = {}
        for c in (j if j is not None else []):
            p = [q for q in c if q.tag.startswith('prescribe_')][0]
            e['joint'][int(c.find('body_b').text)] = (c.get('name'), int(p.get('lc')), float(p.text))
        e['contact_scale'] = []; e['friction'] = []; e['tie'] = []
        for c in D.contacts:
            tied = c.get('type') == 'tied-elastic'; g = lambda n, dflt: (c.find(n).text if c.find(n) is not None else dflt)
            pen = c.find('penalty'); psf = D.lc(int(pen.get('lc')), t) if pen is not None and pen.get('lc') else 1.0
            if plant == 'penalty' and not tied: psf *= 1.001
            init = float(g('init_time', 0.0)) + (dt if plant == 'tie_late' else 0.0); on = (not tied) or t >= init - 1e-12
            fc = c.find('fric_coeff'); tq = t - dt if plant == 'friction_late' else t
            mu = (float(fc.text) * (D.lc(int(fc.get('lc')), tq) if fc.get('lc') else 1.0)) if fc is not None else 0.0
            for _ in range(1 + int(float(g('two_pass', 0)))):
                e['contact_scale'].append((c.get('name'), psf if on else None))
                if tied: e['tie'].append((c.get('name'), on))
                else: e['friction'].append((c.get('name'), mu))
        e['pressure'] = sorted((int(s.find('pressure').get('lc')), float(s.find('pressure').text)) for src in (D.r.find('Loads'), st['el'].find('Loads') if st['el'] is not D.r else None)
                               for s in (src if src is not None else []))
        e['time'] = t; out.append(e)
    return out


def record_run(path):
    """the real driver; every increment stops at its first residual evaluation."""
    class Probe(Exception): pass
    F = feb.read(path); sl = newton.NewtonSolver(mdl.build(F), dict(verbose=False)); rec = []; seen = {}
    for p in sl.passes:
        def wrap(x, f, psf=1.0, _p=p, _f=p.forces): seen[id(_p)] = float(psf); return _f(x, f, psf)
        p.forces = wrap
    ends = []; t = 0.0
    for st in F['steps']: t += st['control']['time_steps'] * st['control']['step_size']; ends.append(t)
    jb = {c['body_b'] for st in F['steps'] for c in st.get('constraints', [])}

    def gres(x):
        si = sl._step_id; seen.clear(); sl.residual(x)                    # the solver's own residual routine: records the factor each pass receives
        r = dict(time=float(sl.t), si=si, dt=float(sl.dt_inc), analysis=sl.dyn is not None, tols=sl._tols(),
                 rigid_mode={k: dict(v) for k, v in sl.rmode.items()}, node_fix=sl.fixed.cpu().numpy().copy(),
                 fixed_val=(sl.fixed_val - sl.X0).cpu().numpy().copy() if sl.presc else None,
                 rigid_presc={k: dict(tra=(rb['c'] - rb['com0']).cpu().numpy().copy(), R=rb['R'].cpu().numpy().copy()) for k, rb in sl.rb.items()},
                 rigid_force={k: torch.cat(sl._rigid_targets(k)).cpu().numpy().copy() for k in sl.rb},
                 joint={k: (j['name'], j['lc'], j['scale']) for k, j in sl.joint.items()},
                 contact_scale=[(p.name, seen.get(id(p))) for p in sl.passes],
                 friction=[(p.name, float(p.mu)) for p in sl.passes if p.kind == 'sliding'],
                 tie=[(p.name, p.tie_off is not None) for p in sl.passes if p.kind == 'tied'],
                 pressure=sorted((P['lc'], P['scale']) for P in sl.pressure), prestrain=[])
        for g in sl.groups:
            if g.kind != 'gentps': continue
            r['prestrain'].append(dict(Fp=sl._Fp(g).cpu().numpy(), F0=g.prm['F0'].cpu().numpy(), lc=g.prm['ramp_lc'].cpu().numpy(), scale=g.prm['ramp_scale'].cpu().numpy()))
        if abs(sl.t - ends[si]) < 1e-9:                                 # last increment of the step: plant the 'reaction'
            for k, rb in sl.rb.items():
                rb['F'] = torch.tensor(PLANT_F, dtype=rb['F'].dtype, device=rb['F'].device); rb['M'] = torch.tensor(PLANT_M, dtype=rb['M'].dtype, device=rb['M'].device)
                for d, i in TRA.items():                                # planted motion: stands in for what a solve would have moved
                    if sl.rmode[k][d] not in ('fixed', 'presc'): rb['c'][i] = rb['com0'][i] + PLANT_C[i]
                if not any(sl.rmode[k][d] in ('fixed', 'presc') for d in ROT) and k not in jb:
                    rb['R'] = torch.tensor(rodrigues(PLANT_W), dtype=rb['R'].dtype, device=rb['R'].device)
        rec.append(r); raise Probe

    real = sl.relax; sl._gres = gres
    def relax(label=''):
        try: return real(label=label)
        except Probe: return dict(converged=True, iters=0, seconds=0.0, why='probe', conv_by='probe')
    sl.relax = relax; sl.run()
    return rec, sorted(sl.rb)


def close(a, b): return abs(a - b) <= 1e-9 * max(1.0, abs(a), abs(b))


def compare(D, rec, plant=None):
    exp = expect(D, [(r['si'], r['time'], r['dt']) for r in rec], plant); n = collections.Counter(); bad = collections.Counter(); first = {}
    def chk(cls, ok, what, r):
        n[cls] += 1
        if not ok:
            bad[cls] += 1; first.setdefault(cls, []).append(dict(t=round(r['time'], 6), what=str(what)[:200])) if len(first.get(cls, [])) < 5 else None
    grid = [st['t0'] + (st['t1'] - st['t0']) * k / st['n'] for st in D.steps for k in range(1, st['n'] + 1)]
    n['time'] += len(grid)
    if len(grid) != len(rec) or any(not close(a, r['time']) for a, r in zip(grid, rec)):
        bad['time'] += 1; first['time'] = [dict(what=f'{len(rec)} increments recorded, {len(grid)} expected')]
    for r, e in zip(rec, exp):
        chk('analysis', r['analysis'] == e['analysis'], (r['analysis'], e['analysis']), r)
        chk('tols', all(close(float(r['tols'][k]), e['tols'][k]) for k in e['tols']), (r['tols'], e['tols']), r)
        for k in D.rigid:
            for d in DOF6: chk('rigid_mode', r['rigid_mode'][k][d] == e['rigid_mode'][k][d], (k, d, r['rigid_mode'][k][d], e['rigid_mode'][k][d]), r)
            for d, v in e['rigid_presc'][k]['tra'].items(): chk('rigid_presc', close(float(r['rigid_presc'][k]['tra'][TRA[d]]), v), (k, d, float(r['rigid_presc'][k]['tra'][TRA[d]]), v), r)
            if e['rigid_presc'][k]['R'] is not None and k not in e['joint']:
                dR = float(np.abs(r['rigid_presc'][k]['R'] - e['rigid_presc'][k]['R']).max()); chk('rigid_presc', dR <= 1e-9, (k, 'R', dR), r)
            for i in range(6): chk('rigid_force', close(float(r['rigid_force'][k][i]), float(e['rigid_force'][k][i])), (k, DOF6[i], float(r['rigid_force'][k][i]), float(e['rigid_force'][k][i])), r)
        nd = int((r['node_fix'] != e['node_fix']).sum()); chk('node_fix', nd == 0, f"{nd} of {int(e['node_fix'].sum())} held degrees of freedom differ", r)
        for (ns, d, v) in e['node_presc']:
            got = r['fixed_val'][D.sets[ns], TRA[d]]; chk('node_presc', bool(np.all(np.abs(got - v) <= 1e-9 * max(1.0, abs(v)))), (ns, d, float(got[0]), v), r)
        chk('joint', {k: (a, b, float(c)) for k, (a, b, c) in r['joint'].items()} == e['joint'], (r['joint'], e['joint']), r)
        for cls in ('contact_scale', 'friction', 'tie'):
            if len(r[cls]) != len(e[cls]): chk(cls, False, f'{len(r[cls])} passes, {len(e[cls])} expected', r); continue
            for (na, va), (nb, vb) in zip(r[cls], e[cls]):
                same = na == nb and ((va is None) == (vb is None)) and (va is None or (va == vb if isinstance(vb, bool) else close(va, vb)))
                chk(cls, same, (na, va, nb, vb), r)
        chk('pressure', r['pressure'] == e['pressure'], (r['pressure'], e['pressure']), r) if (r['pressure'] or e['pressure']) else None
        for g in r['prestrain']:
            rr = g['scale'].copy()
            for v in np.unique(g['lc']):
                if v >= 0: rr = np.where(g['lc'] == v, rr * D.lc(int(v), r['time']), rr)
            want = np.eye(3)[None] * (1 - rr)[:, None, None] + g['F0'] * rr[:, None, None]
            chk('prestrain', float(np.abs(g['Fp'] - want).max()) <= 1e-12, float(np.abs(g['Fp'] - want).max()), r)
    both = sum(1 for r in rec if {nm for nm, on in r['tie'] if on} and any(v for nm, v in r['contact_scale'] if v and nm not in dict(r['tie'])))
    return dict(compared=dict(n), differences=dict(bad), first=first, both_on=both, joint_increments=sum(1 for e in exp if e['joint']))


def ramp_lc_sets(D, rec):
    """the prestrain ramp curves of the deck against those of the solver (ids only; the values are in class prestrain)."""
    xml = sorted({int(m.find('prestrain/ramp').get('lc')) for m in D.r.find('Material') if m.find('prestrain/ramp') is not None and m.find('prestrain/ramp').get('lc')})
    got = sorted({int(v) for g in rec[0]['prestrain'] for v in np.unique(g['lc']) if v >= 0}) if rec else []
    return dict(deck=xml, solver=got, ok=xml == got)


tag = sys.argv[1]; paths = []
for a in sys.argv[2:]:
    if a.startswith('@'): paths += [l.split('=')[0].strip() for l in open(a[1:]) if l.strip() and not l.startswith('#')]     # paths as seen from gpufe/verify
    else: paths.append(a)
cases = []; ok = True; any_both = False
for p in paths:
    t0 = time.time(); D = Deck(p); rec, rb = record_run(p); c = compare(D, rec); c['case'] = REL(p); c['increments'] = len(rec)
    c['steps'] = [dict(name=s['name'], t0=s['t0'], t1=s['t1'], dynamic=s['dynamic']) for s in D.steps]; c['ramp_curves'] = ramp_lc_sets(D, rec)
    c['controls'] = {}
    has = dict(penalty=any(v for r in rec for nm, v in r['contact_scale'] if nm not in dict(r['tie'])), friction_late=any(k.find('fric_coeff') is not None and k.find('fric_coeff').get('lc') for k in D.contacts),
               hold_late=any(b.tag == 'fix' for s in D.steps for b in (s['boundary'] if s['boundary'] is not None else [])), tie_late=any(k.get('type') == 'tied-elastic' for k in D.contacts),
               ramp_zero=any(q.get('type') == 'ramp' for s in D.steps for b in (s['boundary'] if s['boundary'] is not None else []) for q in b),
               mode=any(q.tag == 'force' for s in D.steps for b in (s['boundary'] if s['boundary'] is not None else []) for q in b),
               rel_abs=any(q.get('type') == 'relative' for s in D.steps for b in (s['boundary'] if s['boundary'] is not None else []) for q in b))
    for name, cls in CONTROLS.items():
        if not has[name]: c['controls'][name] = dict(applies=False); continue
        k = compare(D, rec, plant=name); d = k['differences']; own = d.get(cls, 0)
        extra = {a: b for a, b in d.items() if a != cls and not (name == 'tie_late' and a == 'contact_scale')}   # a late tie also means a late first call
        c['controls'][name] = dict(applies=True, own_class=cls, differences=d, fired=own > 0 and not extra)
    c['ok'] = not c['differences'] and c['ramp_curves']['ok'] and all(v.get('fired', True) for v in c['controls'].values())
    c['wall_s'] = round(time.time() - t0, 1); ok = ok and c['ok']; any_both = any_both or c['both_on'] > 0; cases.append(c)
    print(c['case'], 'increments', c['increments'], 'compared', sum(c['compared'].values()), 'differences', c['differences'], 'both_on', c['both_on'],
          'controls', {k: v.get('fired') for k, v in c['controls'].items()}, 'OK' if c['ok'] else 'DIFFERS', f"{c['wall_s']} s", flush=True)
    for cls, rows in c['first'].items(): print('   ', cls, rows[:2], flush=True)
tot = collections.Counter(); dif = collections.Counter()
for c in cases: tot.update(c['compared']); dif.update(c['differences'])
rep = dict(prov=provenance(paths), cases=cases, compared=dict(tot), differences=dict(dif), tied_and_sliding_both_on=any_both, n_cases=len(cases))
rep['joint_increments'] = sum(c['joint_increments'] for c in cases); rep['pass'] = ok and any_both
print(save('v01d_stage_switch_' + tag, rep)); print('compared', dict(tot), 'differences', dict(dif), 'both on', any_both); print('PASS' if rep['pass'] else 'FAILED')
