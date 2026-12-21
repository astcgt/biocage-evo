"""V1, part 'auto penalty must report an error when the element of a facet cannot be found'.
FEBio takes the automatic penalty of a contact facet from the element that owns the facet. gpufe looks for a deformable element
that has all nodes of the facet; before this check it used penalty 0 for a facet without one, with no message.
Deterministic test of the error path on the two-block deck of gate 1c (written here, mu = 0):
  control   the deck as written builds a solver (no error)
  test 1    one slave facet gets a node of the other block in place of one of its own (no element holds these nodes)
            -> building the solver must raise ValueError that names the auto penalty
  test 2    the same broken surface with auto_penalty = 0 -> must NOT raise (a fixed penalty needs no owner; the error is specific)
  test 3    the master surface broken, one pass -> must not raise (only the slave side of a pass needs the penalty);
            with two_pass = 1 -> must raise
PASS: all five outcomes as stated.
usage: CUDA_VISIBLE_DEVICES=n python v01c_auto_penalty_error.py"""
# preflight-env: /opt/tljh/user/bin/python3
import os, sys, copy, numpy as np
from prov import provenance, save, OUT
if __name__ != '__main__': raise SystemExit(0)                        # imported (load check): no run
import feb, model as mdl, newton, gate1c_friction
d = os.path.join(OUT, 'runs', 'v01c_auto_penalty'); os.makedirs(d, exist_ok=True); path = os.path.join(d, 'case.feb'); gate1c_friction.write(path, 0.0)
F0 = feb.read(path); ms, ss = F0['pairs'][F0['contacts'][0]['pair']]


def build(F):
    try: newton.NewtonSolver(mdl.build(F), dict(verbose=False, compile_contact=False)); return dict(raised=False)
    except ValueError as ex: return dict(raised=True, message=str(ex)[:200], names_auto_penalty='auto penalty' in str(ex))


def broken(side, **contact):
    F = copy.deepcopy(F0); other = ms if side == ss else ss
    f = np.array(F['surfaces'][side][0]).copy(); f[-1] = [n for n in np.array(F['surfaces'][other][0]).tolist() if n not in f.tolist()][0]
    F['surfaces'][side][0] = f; F['contacts'][0].update(contact); return F


rows = dict(control=build(copy.deepcopy(F0)), slave_broken=build(broken(ss)), slave_broken_fixed_penalty=build(broken(ss, auto_penalty=0.0)),
            master_broken_one_pass=build(broken(ms)), master_broken_two_pass=build(broken(ms, two_pass=1.0)))
want = dict(control=False, slave_broken=True, slave_broken_fixed_penalty=False, master_broken_one_pass=False, master_broken_two_pass=True)
for k, r in rows.items(): r['expected_raise'] = want[k]; r['ok'] = r['raised'] == want[k] and (not r['raised'] or r['names_auto_penalty'])
rep = dict(prov=provenance([path]), rows=rows); rep['pass'] = all(r['ok'] for r in rows.values())
for k, r in rows.items(): print(k, r)
print(save('v01c_auto_penalty_error', rep)); print('PASS' if rep['pass'] else 'FAILED')
