"""V2b read-out (the only judge): the registered rules applied to the reports of v02b_contact_resultant.py.

usage: v02b_read.py <prefix> <control tag> [units=<facts tag>] <design> [<design> ...]        -> v02b_<prefix>_readout.json
reads v02b_<prefix>_<design>_<window>.json (window: flexion, extension) and the control report v02b_<control tag>.json.
With units=<facts tag> (second registration) the units to judge are fixed before the run: the 'judgeable_units' of
v02b_facts_<facts tag>.json (made by v02b_febio_facts.py from FEBio's files only) that belong to the given designs. Then every
listed unit must be judged (the rule 'at least MIN_UNIT_FRAC of the units' is not used), and other units are reported only.

Rules (frozen in the registration):
  unit            one cage face of one window of one design (design, window, face)
  judged state    |F_f| >= F_MIN and reader check (sum of traction x area against FEBio's 'contact force') <= READER_TOL
  judged unit     at least MIN_STATES judged states
  per law         'pass' when every judged state of every judged unit has e_F <= TOL and e_M <= TOL; 'fail' when one is above;
                  'not computable' when a gate fails, the control fails, a report is missing, or fewer than MIN_UNIT_FRAC of the
                  units are judged
  gates           the slave nodes of the gpufe pass are the nodes of the FEBio face (every report)
  control         (sensitivity) in the control report the law 'nodes' must have a judged state with e_F > TOL: a law that is
                  known to differ must be seen to differ by this program
"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
from prov import provenance, save, OUT
TOL = 0.05; F_MIN = 5.0; READER_TOL = 0.01; MIN_STATES = 6; MIN_UNIT_FRAC = 0.8
LAWS = ('nodes', 'gauss_master', 'gauss_slave'); FACES = ('cage_top', 'cage_bot'); WINDOWS = ('flexion', 'extension')


def units_of(rep):
    """per face: list of judged states (key, e_F, e_M per law) and the count of states not judged."""
    out = {}
    for face in FACES:
        judged = []; skipped = 0
        for key, s in rep['states'].items():
            fe = s['febio'][face]; nF = sum(v * v for v in fe['F']) ** 0.5
            if nF < F_MIN or fe['reader_check'] is None or fe['reader_check'] > READER_TOL: skipped += 1; continue
            judged.append(dict(t=key, F=nF, **{law: dict(e_F=s[law][face]['e_F'], e_M=s[law][face]['e_M']) for law in LAWS}))
        out[face] = dict(judged=judged, skipped=skipped)
    return out


def main():
    pre, ctl = sys.argv[1], sys.argv[2]; designs = sys.argv[3:]; listed = None
    if designs and designs[0].startswith('units='):
        ftag = designs[0][6:]; designs = designs[1:]
        fp = os.path.join(OUT, 'v02b_facts_%s.json' % ftag); import hashlib
        facts_sha = hashlib.sha256(open(fp, 'rb').read()).hexdigest()
        listed = sorted(k for k in json.load(open(fp))['judgeable_units'] if k.split()[0] in designs)
    rep = dict(prov=provenance(), rules=dict(TOL=TOL, F_MIN=F_MIN, READER_TOL=READER_TOL, MIN_STATES=MIN_STATES, MIN_UNIT_FRAC=MIN_UNIT_FRAC),
               designs=designs, units={}, missing=[], gates_failed=[])
    for d in designs:
        for w in WINDOWS:
            p = os.path.join(OUT, 'v02b_%s_%s_%s.json' % (pre, d, w))
            if not os.path.exists(p): rep['missing'].append('%s %s' % (d, w)); continue
            r = json.load(open(p))
            if not all(r['gates'].get('slave_nodes_are_face_nodes', {}).values()) or len(r['gates'].get('slave_nodes_are_face_nodes', {})) != 6:
                rep['gates_failed'].append('%s %s' % (d, w))
            for face, u in units_of(r).items(): rep['units']['%s %s %s' % (d, w, face)] = u
    pc = os.path.join(OUT, 'v02b_%s.json' % ctl); control = dict(report='v02b_%s.json' % ctl, present=os.path.exists(pc))
    if control['present']:
        cu = units_of(json.load(open(pc))); ef = [s['nodes']['e_F'] for u in cu.values() for s in u['judged']]
        control.update(judged_states=len(ef), nodes_max_e_F=max(ef) if ef else None, detected=bool(ef) and max(ef) > TOL)
    rep['control'] = control
    n_units = len(designs) * len(WINDOWS) * len(FACES)
    judged_units = {k: u for k, u in rep['units'].items() if len(u['judged']) >= MIN_STATES}
    enough = len(judged_units) >= MIN_UNIT_FRAC * n_units
    if listed is not None:                                               # fixed list: exactly these units are judged
        rep['units_listed'] = listed; rep['facts_sha256'] = facts_sha; rep['listed_not_judged'] = sorted(k for k in listed if k not in judged_units)
        rep['judged_not_listed'] = sorted(k for k in judged_units if k not in listed)
        enough = bool(listed) and not rep['listed_not_judged']; n_units = len(listed)
        judged_units = {k: u for k, u in judged_units.items() if k in listed}
    rep['n_units'] = n_units; rep['n_units_judged'] = len(judged_units); rep['units_not_judged'] = sorted(k for k in rep['units'] if k not in judged_units)
    rep['laws'] = {}
    for law in LAWS:
        rows = [(s[law]['e_F'], s[law]['e_M'], k, s['t']) for k, u in judged_units.items() for s in u['judged']]
        worst_F = max(rows, key=lambda x: x[0]) if rows else None; worst_M = max(rows, key=lambda x: x[1]) if rows else None
        above = sorted({k for eF, eM, k, t in rows if eF > TOL or eM > TOL})
        res = dict(judged_states=len(rows), max_e_F=worst_F and dict(value=worst_F[0], unit=worst_F[2], t=worst_F[3]),
                   max_e_M=worst_M and dict(value=worst_M[1], unit=worst_M[2], t=worst_M[3]), units_above=above,
                   states_above=sum(1 for eF, eM, k, t in rows if eF > TOL or eM > TOL))
        if rep['missing'] or rep['gates_failed'] or not control.get('detected') or not enough:
            res['verdict'] = 'not computable'
        else: res['verdict'] = 'fail' if above else 'pass'
        rep['laws'][law] = res
        print('%-13s %-15s judged states %d | max e_F %s | max e_M %s | units above %d of %d' % (
            law, res['verdict'], len(rows), worst_F and '%.4f (%s t %s)' % (worst_F[0], worst_F[2], worst_F[3]),
            worst_M and '%.4f (%s t %s)' % (worst_M[1], worst_M[2], worst_M[3]), len(above), len(judged_units)))
    print('units judged %d of %d | missing %s | gates failed %s | control %s' % (len(judged_units), n_units, rep['missing'], rep['gates_failed'], control))
    print(save('v02b_%s_readout' % pre, rep))


if __name__ == '__main__':
    main()
