"""V1 reader audit (plan docs/GPUFE_VERIFICATION_PLAN.md). Every element and every attribute of a FEBio input, in every
section, is either USED by gpufe, IGNORED with a stated reason (some only for a stated value), or a DEFECT (dropped
though it changes the equations being solved). Anything the tables do not name is UNKNOWN. The audit passes with no
DEFECT and no UNKNOWN.
The tables were written from gpufe/feb.py, model.py, solver.py, newton.py at the commit in the provenance block; they
must be read again after any change of the reader. Version 2 (2026-12-13): the whole tree is walked (version 1 looked at
Contact, Control, Boundary only), values are checked where an entry is ignored only for one value, and a window that
FEBio runs by restart is compared with the deck (the restart step must equal the deck's last step; the earlier steps
must equal the deck that wrote the dump).
usage: python v01_reader_audit.py [--tag name] [case.feb ...]"""
import os, sys, json, collections, xml.etree.ElementTree as ET
from prov import AL, provenance, save

U = 'USED'
# path below febio_spec ('@a' = attribute a) -> USED, or ('IGNORED', reason, allowed values or None), or ('DEFECT', reason)
T = {
    '@version': U, 'Module': ('IGNORED', 'solid mechanics is the only module of gpufe', None), 'Module@type': ('IGNORED', 'must be solid', {'solid'}),
    'Globals': ('IGNORED', 'thermodynamic constants; no material of these decks uses them', None), 'Globals/Constants': ('IGNORED', 'see Globals', None),
    'Globals/Constants/T': ('IGNORED', 'see Globals', None), 'Globals/Constants/R': ('IGNORED', 'see Globals', None), 'Globals/Constants/Fc': ('IGNORED', 'see Globals', None),
    # materials (feb._material, model._material_setup; density: newton._mass_blocks, model.build rigid mass)
    'Material': U, 'Material/material': U, 'Material/material@id': U, 'Material/material@name': U, 'Material/material@type': U,
    'Material/material/density': U, 'Material/material/center_of_mass': U,
    **{f'Material/material/{k}': U for k in ('E', 'v', 'E1', 'E2', 'E3', 'G12', 'G23', 'G31', 'v12', 'v23', 'v31', 'mat_axis', 'mat_axis/a', 'mat_axis/d', 'elastic', 'prestrain',
                                             'elastic/G', 'elastic/Jm', 'elastic/k', 'prestrain/F0', 'prestrain/ramp', 'solid', 'solid/E', 'solid/v', 'solid/beta', 'solid/alpha',
                                             'solid/ksi', 'solid/fiber', 'solid/fiber/theta', 'solid/fiber/phi')},
    'Material/material/mat_axis@type': U, 'Material/material/elastic@type': U, 'Material/material/prestrain@type': U, 'Material/material/prestrain/ramp@lc': U,
    'Material/material/solid@type': U, 'Material/material/solid/fiber@type': U,
    'Material/material/elastic/density': ('IGNORED', 'FEBio takes the density of the top-level material (FESolidMaterial::m_density); the nested value does not enter', None),
    'Material/material/solid/density': ('IGNORED', 'as elastic/density: the mixture uses its own top-level density', None),
    # geometry (feb.read)
    'Geometry': U, **{f'Geometry/{k}': U for k in ('Nodes', 'Nodes/node', 'Nodes/node@id', 'Elements', 'Elements@type', 'Elements@mat', 'Elements@name', 'Elements/elem',
                                                    'Elements/elem@id', 'NodeSet', 'NodeSet@name', 'NodeSet/node', 'NodeSet/node@id', 'Surface', 'Surface@name', 'Surface/quad4',
                                                    'Surface/tri3', 'SurfacePair', 'SurfacePair@name', 'SurfacePair/master', 'SurfacePair/master@surface', 'SurfacePair/slave',
                                                    'SurfacePair/slave@surface', 'DiscreteSet', 'DiscreteSet@name', 'DiscreteSet/delem')},
    'Geometry/Nodes@name': ('IGNORED', 'label', None), 'Geometry/Surface/quad4@id': ('IGNORED', 'facet number, not referenced', None),
    'Geometry/Surface/tri3@id': ('IGNORED', 'facet number, not referenced', None),
    # boundary conditions (feb._bc_list, solver._step_setup, newton._prescribe_rigid)
    **{f'{p}Boundary{k}': U for p in ('', 'Step/') for k in ('', '/fix', '/fix@bc', '/fix@node_set', '/rigid_body', '/rigid_body@mat', '/rigid_body/fixed', '/rigid_body/fixed@bc',
                                                              '/rigid_body/prescribed', '/rigid_body/prescribed@bc', '/rigid_body/prescribed@lc', '/rigid_body/prescribed@type',
                                                              '/rigid_body/force', '/rigid_body/force@bc', '/rigid_body/force@lc', '/rigid_body/force@type',
                                                              '/prescribe', '/prescribe@bc', '/prescribe@node_set', '/prescribe/scale', '/prescribe/scale@lc')},
    'Boundary/prescribe/relative': ('IGNORED', 'node prescriptions are absolute in gpufe', {'0'}), 'Step/Boundary/prescribe/relative': ('IGNORED', 'node prescriptions are absolute in gpufe', {'0'}),
    # rigid joint that drives a load window (feb._constraints, solver._step_setup, newton._joint_geom / _joint_project); any
    # other constraint type, laugon value, parameter or prescribed component makes feb.read stop
    **{f'Step/Constraints{k}': U for k in ('', '/constraint', '/constraint@type', '/constraint@name', '/constraint/laugon', '/constraint/body_a', '/constraint/body_b',
                                           '/constraint/prescribe_Ry', '/constraint/prescribe_Ry@lc')},
    'Step/Constraints/constraint/joint': ('IGNORED', 'joint point: no translation of the joint is prescribed, so the joint is a pure couple and the point has no effect', None),
    # contact (feb._contact, solver passes, contact.py)
    'Contact': U, **{f'Contact/contact{k}': U for k in ('', '@type', '@name', '@surface_pair', '/laugon', '/tolerance', '/penalty', '/penalty@lc', '/auto_penalty', '/two_pass',
                                                        '/search_radius', '/minaug', '/maxaug', '/fric_coeff', '/fric_coeff@lc', '/init_time')},
    'Contact/contact/gaptol': ('IGNORED', 'gap tolerance of the augmentation, off', {'0'}),
    'Contact/contact/search_tol': ('IGNORED', 'projection tolerance of the FEBio search; gpufe searches the nearest facets (compared in V8 / V2)', None),
    'Contact/contact/seg_up': ('IGNORED', 'FEBio segment-update limit (0 = always); gpufe always updates', {'0'}),
    'Contact/contact/tension': ('IGNORED', 'compression-only contact is what gpufe has', {'0'}),
    'Contact/contact/knmult': ('IGNORED', 'multiplier of a tangent term only', None),
    'Contact/contact/symmetric_stiffness': ('IGNORED', 'storage of the tangent; the residual does not change', None),
    # springs
    'Discrete': U, **{f'Discrete/{k}': U for k in ('discrete', 'discrete@discrete_set', 'discrete@dmat', 'discrete_material', 'discrete_material@id', 'discrete_material@type',
                                                    'discrete_material/force', 'discrete_material/force@lc')},
    'Discrete/discrete_material@name': ('IGNORED', 'label', None),
    # load curves (feb.LoadCurve)
    'LoadData': U, **{f'LoadData/{k}': U for k in ('loadcurve', 'loadcurve@id', 'loadcurve@type', 'loadcurve@extend', 'loadcurve/point')}, 'LoadData/loadcurve@name': ('IGNORED', 'label', None),
    # steps and control (feb._control, newton.run, newton._dyn_params)
    'Step': U, 'Step@name': U, 'Step/Control': U, 'Step/Loads': U,
    **{f'Step/Control/{k}': U for k in ('time_steps', 'step_size', 'dtol', 'etol', 'rtol', 'lstol', 'analysis', 'analysis@type', 'rhoi')},
    'Step/Control/time_stepper': ('IGNORED', 'FEBio automatic time stepper is not reproduced: gpufe halves a failed increment and grows back to the nominal size. In a DYNAMIC step '
                                  'the increment size is part of the equations (mass / (beta dt^2)); the effect of the different increment sequence is owed to V6', None),
    **{f'Step/Control/time_stepper/{k}': ('IGNORED', 'see time_stepper', None) for k in ('dtmin', 'dtmax', 'max_retries', 'opt_iter')},
    'Step/Control/time_stepper/dtmax@lc': ('DEFECT', 'must-point curve is not read: the increments would not stop at the must-points'),
    'Step/Control/max_refs': ('IGNORED', 'limit of FEBio stiffness reformations; iteration strategy, not an equation', None),
    'Step/Control/max_ups': ('IGNORED', 'FEBio quasi-Newton update limit (0 = full Newton); gpufe has its own strategy (opts quasi / max_ups); the converged state must not '
                             'depend on it within the tolerances (V6)', None),
    'Step/Control/min_residual': ('IGNORED', 'FEBio accepts an iteration whose residual norm is below this floor; gpufe has its own absolute floor (opts res_abs, 0.05 N total). '
                                  'Convergence criteria are compared in V6', None),
    'Step/Control/ls_check_jacobians': ('IGNORED', 'line-search safeguard, numerical', None),
    'Step/Control/symmetric_stiffness': ('IGNORED', 'storage of the tangent; the residual does not change', None),
    'Step/Control/plot_level': ('IGNORED', 'output', None),
    'Output': ('IGNORED', 'output requests; gpufe read-outs are checked against the FEBio files in V19', None),
}
PREFIX_IGNORED = {'Output/': 'output requests (V19)', 'Output@': 'output requests (V19)'}


def classify(path, value=None):
    for p, why in PREFIX_IGNORED.items():
        if path.startswith(p): return 'IGNORED', why
    r = T.get(path)
    if r is None: return 'UNKNOWN', ''
    if r == U: return 'USED', ''
    if r[0] == 'DEFECT': return 'DEFECT', r[1]
    if r[2] is not None and value is not None and value not in r[2]: return 'DEFECT', f'{r[1]}; ignored only for {sorted(r[2])}, the file has {value!r}'
    return 'IGNORED', r[1]


def audit(path):
    root = ET.parse(path).getroot(); res = collections.defaultdict(collections.Counter)
    def note(p, value=None):
        c, why = classify(p, value); res[c][p + (f': {why}' if why else '')] += 1
    def walk(e, p):
        for a, v in e.attrib.items(): note(f'{p}@{a}', v)
        for k in e:
            q = f'{p}/{k.tag}' if p else k.tag
            note(q, (k.text or '').strip() if len(k) == 0 else None); walk(k, q)
    walk(root, '')
    # values that the reader or the solver cannot honour although the tag itself is read
    for st in root.findall('Step'):
        for cn in (st.find('Constraints') if st.find('Constraints') is not None else []):
            if cn.get('type') != 'generic rigid joint' or (cn.findtext('laugon') or '').strip() != '2':
                res['DEFECT'][f"Step {st.get('name')}: constraint type {cn.get('type')!r} with laugon {cn.findtext('laugon')!r} (only 'generic rigid joint' with laugon 2 is read, the reader stops)"] += 1
        c = st.find('Control')
        if c is None: continue
        an = c.find('analysis'); rh = c.find('rhoi')
        if an is not None and an.get('type') == 'dynamic' and rh is not None and float(rh.text) not in (0.0, -1.0, -2.0):
            res['DEFECT'][f"Step/Control/rhoi = {rh.text}: only alpha_f = 1 (rhoi 0, -1, -2) is implemented"] += 1
        for rb in (st.find('Boundary') if st.find('Boundary') is not None else []):
            if rb.tag != 'rigid_body': continue
            rot = [x for x in rb if x.tag in ('fixed', 'prescribed') and x.get('bc') in ('Rx', 'Ry', 'Rz')]
            if 0 < len(rot) < 3: res['DEFECT'][f"Step {st.get('name')}: rotation of rigid body {rb.get('mat')} constrained on {len(rot)} of 3 axes (not implemented, the solver stops)"] += 1
    return {k: dict(v) for k, v in res.items()}


def _canon(e, drop=('plot_level',)):
    """element as a nested tuple without white space, for the comparison of steps between files."""
    return (e.tag, tuple(sorted(e.attrib.items())), (e.text or '').strip() if len(e) == 0 else '', tuple(sorted(_canon(k) for k in e if k.tag not in drop)))


def restart_check(deck):
    """window run by restart: restart.feb next to the deck must carry the deck's last step; the steps before it must equal
    the steps of the deck that wrote the dump (one directory up); the launch record must show stick memory on (gpufe's
    friction law keeps the stick point, FEBio only with BIOCAGE_STICK_MEMORY=1)."""
    d = os.path.dirname(deck); rf = os.path.join(d, 'restart.feb'); out = {}
    if not os.path.exists(rf): return None
    steps = ET.parse(deck).getroot().findall('Step'); rs = ET.parse(rf).getroot().findall('Step')
    out['restart_step_equals_last_deck_step'] = len(rs) == 1 and _canon(rs[0]) == _canon(steps[-1])
    parent = os.path.join(os.path.dirname(d), 'case.feb')
    if os.path.exists(parent):
        ps = ET.parse(parent).getroot(); ds = ET.parse(deck).getroot()
        out['earlier_steps_equal_dump_deck'] = [_canon(s) for s in ps.findall('Step')] == [_canon(s) for s in steps[:-1]]
        out['model_sections_equal_dump_deck'] = all(_canon(ps.find(k)) == _canon(ds.find(k)) for k in ('Material', 'Contact', 'Discrete', 'LoadData', 'Boundary') if ps.find(k) is not None)
    lj = os.path.join(os.path.dirname(d), 'launch.json')
    fric = any(float(c.findtext('fric_coeff') or 0) != 0 for c in (ET.parse(deck).getroot().find('Contact') or []))
    if os.path.exists(lj) and fric: out['febio_stick_memory_on'] = json.load(open(lj)).get('env', {}).get('BIOCAGE_STICK_MEMORY') == '1'
    elif not fric: out['no_friction_so_no_stick_memory_needed'] = True       # the stick memory of a restart only exists for a contact with friction
    return out


if __name__ == '__main__':
    args = sys.argv[1:]; tag = 'v01_reader_audit'
    if args[:1] == ['--tag']: tag = 'v01_reader_audit_' + args[1]; args = args[2:]
    decks = args or [os.path.join(AL, f) for f in ('pilot_mu03rN/p014/w_extension/case.feb', 'physio_fix/p062_gpu2/case.feb')]
    rep = dict(prov=provenance(decks), decks={}, restart={})
    for d in decks:
        a = audit(d); rel = os.path.relpath(d, AL); rep['decks'][rel] = a; rc = restart_check(d)
        if rc is not None: rep['restart'][rel] = rc
        print('==', rel, {k: sum(v.values()) for k, v in a.items()}, 'restart', rc)
        for k in ('DEFECT', 'UNKNOWN'):
            for m, n in a.get(k, {}).items(): print(f'  {k} x{n}: {m}')
    rep['PASS'] = not any(a.get('DEFECT') or a.get('UNKNOWN') for a in rep['decks'].values()) and all(all(v.values()) for v in rep['restart'].values())
    print('saved', save(tag, rep), 'PASS', rep['PASS'])
