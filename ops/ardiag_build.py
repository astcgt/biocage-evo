"""ARDIAG (pre-registration results/method/fric/ARDIAG_PREREGISTRATION.md): decks of the bounded diagnosis "can the axial-rotation ramp window of a
pass-list design reach its hold when the facet-joint model is changed". One design (p094), three trials; each trial is the MURAMPG case of p094 plus
ONE registered change of the facet joint (TRIALS below; h14 options facet_contact and facet_E, which exist since 2026-10-23 / 2026-10-29).
Gate 1 of the pre-registration = the assertions here + h24:
  (a) class pilot_ardiag<T> = class pilot_murampG + the trial's keys, and class pilot_ardiag<T>r is the same class;
  (b) the deck is byte-identical to the stored MURAMPG insertion deck of p094 outside the two facet contact definitions (C34_L_FC, C34_R_FC) and the
      facet cartilage material (FC); inside them only the registered values differ;
  (c) h24 passes on the built case directory.
Existing build or run directories are left alone.
usage (any directory): python3 ops/ardiag_build.py          -> platform human_study/al_v2/pilot_ardiag<T>/p094, p094_params.json   (T = A, B, C)
       python3 ops/ardiag_build.py --test
"""
import json, os, re, subprocess, sys, glob
import xml.etree.ElementTree as ET
P = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../biocage_simulation_test_oct2026'))
A = 'human_study/al_v2/'; DESIGN = 'p094'
PEN = {'laugon': 0, 'two_pass': 0}                      # pure penalty, single pass = the defaults of FEBio's sliding-elastic contact. The two were tried one at a time on 2026-10-23 (al_v2/facet_test), never together; both logs still hold cartilage inversions (QA D-20261224-32)
TRIALS = {'A': dict(facet_contact=PEN), 'B': dict(facet_E=30.0), 'C': dict(facet_contact=PEN, facet_E=30.0)}
FCC = re.compile(r'<contact [^>]*name="C34_[LR]_FC"[^>]*>.*?</contact>', re.S)
FCM = re.compile(r'<material id="\d+" name="FC"[^>]*>.*?</material>', re.S)


def facet_parts(text):
    """(deck with the facet contact definitions and the facet cartilage material cut out, [values of each facet contact], cartilage E)"""
    con = [{e.tag: (e.text or '').strip() for e in ET.fromstring(m.group(0))} for m in FCC.finditer(text)]
    mat = FCM.search(text); E = float(re.search(r'<E>([^<]*)</E>', mat.group(0)).group(1)) if mat else None
    return FCM.sub('<FC/>', FCC.sub('<FCC/>', text)), con, E


def deck_gate(new_text, old_text, change):
    """[] when the new deck is the old deck with exactly the registered change of the facet joint; else the list of differences"""
    a, ca, ea = facet_parts(old_text); b, cb, eb = facet_parts(new_text); err = []
    if a != b: err.append('the deck differs outside the facet contact definitions and the facet cartilage material')
    if len(ca) != 2 or len(cb) != 2: err.append(f'facet contact definitions: {len(ca)} stored, {len(cb)} new (2 expected)')
    else:
        for i, (x, y) in enumerate(zip(ca, cb)):
            want = dict(x, **{k: str(v) for k, v in (change.get('facet_contact') or {}).items()})
            if y != want: err.append(f'facet contact {i}: {sorted(k for k in set(y) | set(want) if y.get(k) != want.get(k))} not as registered')
    if ea is None or eb is None or abs(eb - change.get('facet_E', ea)) > 1e-9: err.append(f'facet cartilage E {eb} (stored {ea}) not as registered')
    return err


def selftest():
    con = lambda la, tp: f'<contact type="sliding-elastic" name="C34_L_FC" surface_pair="C34_L_FC"> <laugon>{la}</laugon> <two_pass>{tp}</two_pass> <penalty>1</penalty> </contact>' \
                         f'<contact type="sliding-elastic" name="C34_R_FC" surface_pair="C34_R_FC"> <laugon>{la}</laugon> <two_pass>{tp}</two_pass> <penalty>1</penalty> </contact>'
    deck = lambda la, tp, E, tail='x': f'<m><material id="5" name="FC" type="neo-Hookean"><E>{E}</E><v>0.3</v></material>{con(la, tp)}<contact name="cage_C3"><laugon>0</laugon></contact>{tail}</m>'
    old = deck(1, 1, 10); ok = True
    ok &= deck_gate(deck(0, 0, 10), old, TRIALS['A']) == [] and deck_gate(deck(1, 1, 30), old, TRIALS['B']) == [] and deck_gate(deck(0, 0, 30), old, TRIALS['C']) == []
    ok &= bool(deck_gate(deck(1, 1, 10), old, TRIALS['A'])) and bool(deck_gate(deck(0, 1, 10), old, TRIALS['A'])) and bool(deck_gate(deck(0, 0, 30), old, TRIALS['A']))
    ok &= bool(deck_gate(deck(0, 0, 30), old, TRIALS['B'])) and bool(deck_gate(deck(1, 1, 10), old, TRIALS['B'])) and bool(deck_gate(deck(0, 0, 10, 'y'), old, TRIALS['A']))
    ok &= bool(deck_gate(deck(0, 0, 10).replace('<laugon>0</laugon></contact>x', '<laugon>1</laugon></contact>x'), old, TRIALS['A']))     # a change of the CAGE contact is outside the registered parts
    print('ardiag_build selftest', 'OK' if ok else 'FAIL'); return bool(ok)


if __name__ == '__main__':
    if sys.argv[1:] == ['--test']: sys.exit(0 if selftest() else 1)
    if sys.argv[1:]: sys.exit('ardiag_build.py: unknown argument(s) %s; allowed: no argument (build) or --test' % sys.argv[1:])
    os.chdir(P); sys.path.insert(0, 'scripts/5_compute'); import h24_preflight
    CL = json.load(open('human_study/current_settings.json'))['classes']; base = CL[A + 'pilot_murampG/']; bad = 0
    srcs = glob.glob(A + f'pilot_murampG/{DESIGN}_gpu*'); assert len(srcs) == 1 and os.path.exists(srcs[0] + '/case.dmp'), srcs
    src = json.load(open(A + f'pilot_murampG/{DESIGN}_params.json')); old_text = open(srcs[0] + '/case.feb').read()
    for T, change in TRIALS.items():
        ci, cw = CL[A + f'pilot_ardiag{T}/'], CL[A + f'pilot_ardiag{T}r/']
        assert ci == cw, f'trial {T}: insertion class and window class differ'
        assert ci == dict(base, **change), f'trial {T}: class is not pilot_murampG + the registered change'
        out = A + f'pilot_ardiag{T}/{DESIGN}'
        if os.path.exists(out) or glob.glob(out + '_gpu*'): print('exists', out); continue
        prm = dict(src); prm.update(change)
        os.makedirs(A + f'pilot_ardiag{T}', exist_ok=True); json.dump(prm, open(out + '_params.json', 'w'), indent=1)
        subprocess.run([sys.executable, 'scripts/3_cage_case/h14_build_case.py', out + '_params.json', out], check=True, stdout=subprocess.DEVNULL)
        err = deck_gate(open(out + '/case.feb').read(), old_text, change); r = h24_preflight.check(out); bad += bool(err) or not r['ok']
        print(T, 'from', srcs[0], '| deck gate', err or 'ok', '| h24', r['ok'], r['errors'][:2], flush=True)
    sys.exit(1 if bad else 0)
